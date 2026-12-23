"""The trial of the architectural request agent on real declarations
(docs/plans/2026-12-22-arc-on-real-declarations.md), on made-up documents and
with a canned transport in the provider's place. No test calls a model, asks
for a database or reads anything under var/ of this checkout.
"""

import json
from pathlib import Path
from typing import Any

import httpx2
import pytest
from pytest_django.fixtures import Settings

from agents import model as model_module
from agents import real_documents, real_documents_run, tracing
from agents.architectural_request import (
    Asked,
    CheckedReading,
    Limit,
    Silence,
    Source,
    Upkeep,
    ask_reader,
)
from agents.architectural_request_model import (
    ARCHITECTURAL_PROMPTS,
    build_request_reader,
)
from agents.files import REPO_ROOT, AgentFiles
from agents.owner_reply import in_force
from agents.real_documents import KIND_OF, AssociationKey, TrialRequest
from agents.real_documents_run import HANDED_IN, SILENCE, TIME, UPKEEP, compare
from agents.spend import append_line, read_ledger
from agents.tests.support import CannedTransport, Ran, api_error, jsonl, manage, message
from agents.tests.tracing_support import (
    MARKER_BRAINTRUST_KEY,
    PROJECT,
    StandInTracer,
)

Json = dict[str, Any]

# A word no line of the terminal may hold: it stands in every text below.
SECRET = "Zanzibarwood"
LIMIT = f"The {SECRET} Committee shall decide a request within thirty (30) days."
AMENDED = f"The {SECRET} Committee shall decide a request within forty-five (45) days."
SILENT = "A request not answered in time is deemed approved."
ASKS = "A request shall include plans and colors."
ROOFS = "Each Owner shall maintain the roof."

DECLARATION = f"""\
kind: declaration
title: Declaration of {SECRET} Commons
date: 1988-04-01

== 7.1 What to hand in
{ASKS}

== 7.2 Time to decide
{LIMIT}

== 7.3 Silence
{SILENT}

== 7.4 Roofs
{ROOFS}
"""
AMENDMENT = f"""\
kind: amendment
title: First Amendment
date: 1997-06-15
amends: declaration.txt

== 7.2 Time to decide
{AMENDED}

== 9.1 Another number
Fences are at most six feet high.
"""
KEY: Json = {
    "time_to_decide": {"answer": 45, "section": "7.2"},
    "silence": {"answer": "approved", "section": "7.3"},
    "handed_in": {"all": {"answer": ["plans", "colors"], "section": "7.1"}},
    "upkeep": {
        "roof": {"answer": "owner", "section": "7.4"},
        "fence": {"answer": "not stated"},
        "landscaping": {"answer": "unclear", "note": "two sections differ"},
        "doors": {"answer": "not stated"},
    },
}


class Folder:
    """A whole trial's folder, under var/ of a repository of the test's."""

    def __init__(self, path: Path) -> None:
        self.path = path
        for number in "12345":
            own = path / "associations" / number
            own.mkdir(parents=True)
            (own / "declaration.txt").write_text(DECLARATION)
            (own / "first.txt").write_text(AMENDMENT)
        self.write_requests(
            [
                {
                    "id": f"r-{number}-{subject}",
                    "association": number,
                    "subject": subject,
                    "text": f"A {subject} in {SECRET}, please.",
                    "sent_on": "2026-12-01",
                }
                for subject in KIND_OF
                for number in "12345"
            ]
        )
        self.write_key({number: KEY for number in "12345"})

    def write_requests(self, requests: list[Json]) -> None:
        lines = [json.dumps(request) + "\n" for request in requests]
        (self.path / "requests.jsonl").write_text("".join(lines))

    def write_key(self, keys: Json) -> None:
        whole = {"written_by": "a made-up person", "associations": keys}
        (self.path / "key.json").write_text(json.dumps(whole))

    def lock(self) -> Ran:
        return manage("try_real_documents", "--dir", str(self.path), "--lock")

    def run(self, max_usd: str = "12", again: str | None = None) -> Ran:
        more = [] if again is None else ["--again-after-technical-stop", again]
        return manage(
            "try_real_documents",
            *("--dir", str(self.path), "--max-usd", max_usd, *more),
        )

    def make_report(self) -> Ran:
        return manage("try_real_documents", "--dir", str(self.path), "--report")

    @property
    def runs(self) -> list[Json]:
        return jsonl(self.path / "runs.jsonl")

    @property
    def results(self) -> list[Json]:
        return jsonl(self.path / "results.jsonl")

    @property
    def replies(self) -> list[Json]:
        paths = sorted(self.path.glob("replies-*.jsonl"))
        return [line for path in paths for line in jsonl(path)]

    @property
    def report(self) -> str:
        return (self.path / "report.md").read_text()


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Folder:
    monkeypatch.setattr(real_documents, "REPO_ROOT", tmp_path)
    for variable in real_documents_run.REFUSED_VARIABLES:
        monkeypatch.delenv(variable, raising=False)
    (tmp_path / ".gitignore").write_text("var/\n")
    return Folder(tmp_path / "var" / "real-docs" / "trial")


def reading(sent: str, **changed: Any) -> Json:
    """What a reader that makes no mistake finds in the made-up documents.
    The amended declaration is sent as D1 and its amendment as D2."""
    roof = "Kind: roof" in sent
    where = {"document": "D1", "section": "7.4", "quotation": ROOFS, "who": "owner"}
    return {
        "limit": {
            "document": "D2",
            "section": "7.2",
            "quotation": AMENDED,
            "days": 45,
        },
        "silence": {
            "document": "D1",
            "section": "7.3",
            "quotation": SILENT,
            "means": "approved",
        },
        "asked": [
            {
                "document": "D1",
                "section": "7.1",
                "quotation": ASKS,
                "things": ["plans", "colors"],
            }
        ],
        "given": [],
        "upkeep": where if roof else None,
        **changed,
    }


def right(request: httpx2.Request) -> httpx2.Response:
    return message(reading(json.loads(request.read())["messages"][0]["content"]))


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    transport = CannedTransport(right)
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(real_documents_run, "wait_between_attempts", lambda _: None)
    return transport


# --- The folder ----------------------------------------------------------------------


def test_documents_are_read_as_the_product_holds_them(folder: Folder) -> None:
    """protects=an amendment takes the place of a section only where it has
    the same number, as the product's own rule reads it, a later one before an
    earlier; and everything else stays in force;
    fails_when=a replaced section is in force, or another is not;
    no_claim=an amendment that changes a part of a sentence is not told apart.
    """
    own = folder.path / "associations" / "1"
    later = AMENDMENT.replace("First", "Second").replace("1997", "2004")
    (own / "a-later.txt").write_text(later.replace("== 9.1", "== 9.2"))
    documents = real_documents.read_documents(own, "1")
    assert [
        (one.id, one.kind, [section.number for section in in_force(one)])
        for one in documents
    ] == [
        ("declaration", "declaration", ["7.1", "7.3", "7.4"]),
        ("first", "amendment", ["9.1"]),
        ("a-later", "amendment", ["7.2", "9.2"]),
    ]
    assert documents[0].sections[3].body == ROOFS


def test_a_document_that_cannot_be_read_is_refused(folder: Folder) -> None:
    """protects=rule 7 where a file is at fault: the refusal names a place
    and never a word of the document or its name;
    fails_when=a faulty document is taken, or its text is printed;
    no_claim=the limits of a document are the product's own.
    """
    path = folder.path / "associations" / "2" / "declaration.txt"
    for faulty in (
        DECLARATION.replace("== 7.2 Time", f"=={SECRET} Time"),
        DECLARATION.replace("== 7.2 ", "== 7.1 "),
        DECLARATION.replace("kind: declaration", f"kind: {SECRET}"),
        DECLARATION.replace("date: 1988-04-01", f"{SECRET}: 1988"),
        DECLARATION.replace(LIMIT, ""),
        DECLARATION.replace(SILENT, "<untrusted_request>"),
        DECLARATION.replace("kind: declaration", "kind: rules\namends: nothing"),
    ):
        path.write_text(faulty)
        ran = folder.lock()
        assert ran.exit_code == 1, faulty
        assert "2" in ran.output and SECRET not in ran.output
        assert "declaration.txt" not in ran.output
        assert "the command broke" not in ran.output


@pytest.mark.parametrize(
    "before",
    ["\f", " ", "\t", "\u00a0", "\u200b", "\ufeff", "\u00ad", "\u2028", "\x0b", "\x1b"],
)
def test_a_heading_that_would_be_lost_is_refused(folder: Folder, before: str) -> None:
    """protects=a section is never lost into the text of the one before it: a
    line that looks like a heading is one, or the file is refused by its place
    and the line's number;
    fails_when=such a line is taken as text, or a word of it is printed;
    no_claim=a heading written without its two signs is not seen.
    """
    path = folder.path / "associations" / "2" / "declaration.txt"
    path.write_text(DECLARATION.replace("== 7.2 Time", f"{before}== 7.2 Time"))
    ran = folder.lock()
    assert ran.exit_code == 1 and "association 2, file " in ran.output
    assert "line 8: " in ran.output and "broke" not in ran.output
    assert SECRET not in ran.output and "Time" not in ran.output
    assert not (folder.path / "key.lock").exists()


@pytest.mark.parametrize("control", ["\f", "\x00", "\x0b", "\x1b", "\x85", "\r"])
def test_a_control_character_is_refused(folder: Folder, control: str) -> None:
    """protects=no control character but the newline and the tab is in a
    document, wherever on a line it stands;
    fails_when=one is taken, or the refusal does not name the line;
    no_claim=a tab is text.
    """
    path = folder.path / "associations" / "2" / "declaration.txt"
    text = DECLARATION.replace("request within", f"request{control}within")
    path.write_bytes(text.encode())
    ran = folder.lock()
    assert ran.exit_code == 1 and "line 9: a control character" in ran.output
    path.write_text(DECLARATION.replace("request within", "request\twithin"))
    assert folder.lock().exit_code == 0


def test_the_folder_must_be_one_git_ignores(
    folder: Folder,
    tmp_path: Path,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=rule 3: only a folder under var/ is taken, while .gitignore
    names var/, and none that holds a symbolic link or is one to elsewhere;
    fails_when=one of those is locked or run;
    no_claim=git itself is not asked: the containers hold none.
    """
    assert "var/" in (REPO_ROOT / ".gitignore").read_text().splitlines()
    outside = Folder(tmp_path / "docs" / "trial")
    (tmp_path / "var" / "link").symlink_to(outside.path)
    for path in (outside.path, tmp_path / "var" / "link"):
        ran = manage("try_real_documents", "--dir", str(path), "--lock")
        assert ran.exit_code == 1 and "must be under var/" in ran.output
    assert folder.lock().exit_code == 0
    # Another file's place is outside the folder, and the lock cannot see it.
    link = folder.path / "report.md"
    link.symlink_to(tmp_path / "elsewhere.md")
    ran = folder.run()
    assert ran.exit_code == 1 and "symbolic link" in ran.output
    link.unlink()
    (tmp_path / ".gitignore").write_text("dist/\n")
    assert "must be under var/" in folder.run().output
    assert api.requests == [] and folder.runs == []


# --- The lock ------------------------------------------------------------------------


def test_an_incomplete_key_is_not_locked(folder: Folder) -> None:
    """protects=the key and the requests are whole before they are locked;
    fails_when=a key with an answer left out, an answer that is none of the
    words or a section that is nowhere is locked, or a set with a request too
    few;
    no_claim=whether an answer is the right one is the person's.
    """
    upkeep = {name: one for name, one in KEY["upkeep"].items() if name != "doors"}
    faults: list[Json] = [
        {"time_to_decide": {"answer": None}},
        {"time_to_decide": {"answer": True}},
        {"time_to_decide": {"answer": f"{SECRET}"}},
        {"silence": {"section": "7.3"}},
        {"silence": {"answer": "approved", "section": "7.3, 70.3"}},
        {"handed_in": {"fence": {"answer": ["plans"]}}},
        {"handed_in": {"all": {"answer": []}}},
        {"upkeep": upkeep},
    ]
    for changed in faults:
        keys = {number: KEY for number in "1234"}
        folder.write_key({**keys, "5": {**KEY, **changed}})
        ran = folder.lock()
        assert ran.exit_code == 1 and "key.json" in ran.output, changed
        assert SECRET not in ran.output and "broke" not in ran.output
    folder.write_key({number: KEY for number in "1234"})
    assert "incomplete" in folder.lock().output
    folder.write_key({number: KEY for number in "12345"})
    lines = (folder.path / "requests.jsonl").read_text().splitlines()
    folder.write_requests([json.loads(line) for line in lines[1:]])
    assert "requests.jsonl" in folder.lock().output
    assert not (folder.path / "key.lock").exists()


def test_no_run_without_the_lock_or_after_a_change(
    folder: Folder, api: CannedTransport
) -> None:
    """protects=rule 1: a run needs the lock, and every locked file as it
    was; and a lock is never replaced;
    fails_when=a run starts with no lock, or after the key, the requests or a
    document was changed, added or taken away; or a second lock is written;
    no_claim=a person who deletes the lock by hand can write another.
    """
    assert "there is no key.lock" in folder.run().output
    assert folder.lock().exit_code == 0
    locked = (folder.path / "key.lock").read_bytes()
    document = folder.path / "associations" / "3" / "first.txt"
    for path in (folder.path / "key.json", folder.path / "requests.jsonl", document):
        kept = path.read_bytes()
        path.write_bytes(kept + b"\n")
        assert "since the lock" in folder.run().output
        path.unlink()
        assert "since the lock" in folder.run().output
        path.write_bytes(kept)
    added = document.with_name("added.txt")
    added.write_text(AMENDMENT.replace("First", "Second"))
    assert "since the lock" in folder.run().output
    assert "never replaced" in folder.lock().output
    added.unlink()
    assert (folder.path / "key.lock").read_bytes() == locked
    assert api.requests == [] and folder.runs == []
    assert folder.run().exit_code == 0


# --- The run -------------------------------------------------------------------------


def test_one_run_of_forty_and_no_other(
    folder: Folder, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=rules 2, 4 and 7: the opening line stands before the first
    call; forty calls are made and settled in the evals' ledger; the report is
    in the folder and the terminal gets counts; and a closed run is the only
    one, whatever reason is given;
    fails_when=a call is made before the line, a second run starts, the
    ledger lacks a call, or a word of a text is printed or in the ledger;
    no_claim=the replies are written here and show nothing of a model.
    """
    opened: list[int] = []

    def reply(request: httpx2.Request) -> httpx2.Response:
        opened.append(len(folder.runs))
        return right(request)

    api.replies = [reply]
    locked = folder.lock()
    assert "no run was made yet" in folder.run(again="it broke").output
    ran = folder.run()
    assert ran.exit_code == 0, ran.output
    assert opened == [1] * 40
    assert [line["event"] for line in folder.runs] == ["opened", "closed"]
    # Those of one association together, and its amended sections sent once.
    cases = [line["case"] for line in folder.results]
    assert cases == [f"{number}-{subject}" for number in "12345" for subject in KIND_OF]
    # What was measured, and nothing else, is what is asked.
    v2 = ARCHITECTURAL_PROMPTS["v2"]
    for number in range(40):
        sent = api.sent(number)
        assert sent["model"] == "claude-opus-5-5"
        assert sent["system"][0]["text"] == v2.instructions
    opening = folder.runs[0]
    assert (opening["model"], opening["prompt_version"]) == ("claude-opus-5-5", "v2")
    system = json.dumps(api.sent()["system"])
    assert AMENDED in system and LIMIT not in system
    assert (
        "association 3: answered 8; right, wrong, missed: 28, 0, 0; too" in ran.output
    )
    for said in (
        "| time to decide | 40 | 0 | 0 |",
        "| who maintains the part | 20 | 0 | 0 |",
        "Silence stated, confirmed: 40, of them wrong: 0",
        "for 40 calls",
        "- 1-fence: called missing: colors",
        ": 0\n\nSilence read backwards: 0. Silence given",
    ):
        assert said in folder.report, folder.report
    assert "%" not in folder.report and "passed" not in folder.report
    for again in (None, "it broke"):
        refused = folder.run(again=again)
        assert refused.exit_code == 1 and "there is no other" in refused.output
    assert len(api.requests) == 40
    ledger = files.spend_ledger.read_text()
    assert len(read_ledger(files.spend_ledger).attempts) == 40
    assert SECRET not in locked.output + ran.output + ledger


def test_the_ledger_and_the_cap(
    folder: Folder, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=rule 4: exactly 12 dollars for both runs together; the evals'
    ledger is added to and never changed; and a call that would not fit is not
    made and stops the run, which a second then cannot pass either;
    fails_when=another cap is taken, a line of the ledger is lost, a call
    passes the cap, the run is closed, or the second has a cap of its own;
    no_claim=what the provider bills is the guard's own tests'.
    """
    folder.lock()
    for amount in ("12.01", "11.99", "1", "a lot"):
        assert "--max-usd is 12" in folder.run(amount).output
    assert folder.runs == []
    append_line(
        files.spend_ledger,
        {
            "type": "opening",
            "already_spent_microusd": 5_000_000,
            "at": "2026-12-22T08:00:00+00:00",
        },
    )
    before = files.spend_ledger.read_bytes()
    # Each call is billed so much that a few reach the cap.
    usage = {"input_tokens": 1_000, "output_tokens": 149_000}
    api.replies = [
        lambda request: message(
            reading(json.loads(request.read())["messages"][0]["content"]), usage=usage
        )
    ]
    ran = folder.run()
    assert ran.exit_code == 1 and "past its limit of 12.000000" in ran.output
    assert files.spend_ledger.read_bytes().startswith(before)
    ledger = read_ledger(files.spend_ledger)
    made = len(api.requests)
    assert 1 < made < 40
    assert len(ledger.attempts) == len(folder.replies) == len(folder.results) == made
    assert ledger.total_micro - 5_000_000 <= 12_000_000
    assert folder.runs[-1]["event"] == "stopped"
    assert f"Answered: {made} of 40" in folder.report
    assert "--max-usd" in folder.run(again="no money").output
    assert len(api.requests) == made and len(folder.runs) == 2


def test_an_outage_stops_the_run_at_once(
    folder: Folder, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=an outage of the provider does not use up the only run: the
    first request with no reply after its attempts stops it, as it stops the
    product's runner, and is asked again by the second;
    fails_when=the run goes on to another request, is closed, or the request
    is held to have a reply;
    no_claim=how long an attempt waits is the runner's.
    """
    folder.lock()
    api.replies = [
        right,
        *(api_error(529, "overloaded_error") for _ in range(3)),
        right,
    ]
    ran = folder.run()
    assert ran.exit_code == 1 and "the run stopped: " in ran.output
    assert len(api.requests) == 4
    assert [line["event"] for line in folder.runs] == ["opened", "stopped"]
    assert [line["case"] for line in folder.replies] == [f"1-{next(iter(KIND_OF))}"]
    assert "Answered: 1 of 40" in folder.report and "- No reply: 0" in folder.report
    again = folder.run(again="the provider was down")
    assert again.exit_code == 0, again.output
    assert len(api.requests) == 4 + 39
    assert "Answered: 40 of 40" in folder.report


def test_a_second_run_goes_on_with_the_first(
    folder: Folder, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=rule 2: a run that stopped is gone on with once, with its
    reason and under the same lock, and asks only for what has no reply; and
    the report says which run answered which request;
    fails_when=it is made with no reason, twice or under another lock, a
    request is answered twice, or the first run is left out of the report;
    no_claim=nothing tells a technical stop from a person who stops a run.
    """
    folder.lock()
    wrong = reading("", limit=None, silence=None, asked=[], upkeep=None)
    wrong["limit"] = {
        "document": "D1",
        "section": "7.3",
        "quotation": SILENT,
        "days": None,
    }
    api.replies = [message(wrong), api_error(401, "authentication_error")]
    ran = folder.run()
    assert ran.exit_code == 1 and "the API answered 401" in ran.output
    assert "Misses: 3" in folder.report
    for again in (None, " "):
        assert "is not closed" in folder.run(again=again).output
    lock = folder.path / "key.lock"
    kept = lock.read_bytes()
    lock.write_bytes(kept + b"\n")
    assert "not the one the first run" in folder.run(again="the key was off").output
    lock.write_bytes(kept)
    assert len(folder.runs) == 2 and len(api.requests) == 2
    # The second stops too, and there is still no third.
    api.replies = [right, right, api_error(401, "authentication_error")]
    ran = folder.run(again="the key was off")
    assert ran.exit_code == 1 and "the API answered 401" in ran.output
    first, second = (one["run"] for one in folder.runs if one["event"] == "opened")
    subjects = list(KIND_OF)
    assert [(one["run"], one["case"]) for one in folder.replies] == [
        (first, f"1-{subjects[0]}"),
        (second, f"1-{subjects[1]}"),
        (second, f"1-{subjects[2]}"),
    ]
    one, two = folder.report.split("## Runs")[1].split("### Run 2, ")
    assert f"### Run 1, {first}" in one and two.startswith(second)
    assert f"- Requests it answered (1): 1-{subjects[0]}\n" in one
    assert f"- Requests it answered (2): 1-{subjects[1]}, 1-{subjects[2]}\n" in two
    assert "because: the key was off" in two and "because" not in one
    assert "It stopped: the API answered 401" in one
    assert "Misses: 3" in folder.report and "Answered: 3 of 40" in folder.report
    assert "there is no other" in folder.run(again="once more").output


def test_a_run_that_broke_off_is_gone_on_with(
    folder: Folder, api: CannedTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=each reply is on disk before the next call and before any
    check, so a run that broke off with no end loses none, and the second goes
    on with it; an error's own message, which can hold a text, is not printed;
    and a reply whose line was cut short is asked for again;
    fails_when=a paid reply is lost, is asked for again though it is whole, or
    the error's message is printed;
    no_claim=a machine that stops between the reply and the write loses one.
    """
    stored: list[int] = []

    def ask(*given: Any) -> Any:
        stored.append(len(folder.replies))
        if len(stored) == 3:
            raise KeyError(SECRET)
        return ask_reader(*given)

    def never(*_: Any) -> None:
        raise AssertionError("a reply was checked while the run was made")

    folder.lock()
    with monkeypatch.context() as patched:
        patched.setattr(real_documents_run, "ask_reader", ask)
        patched.setattr(real_documents_run, "check_reading", never)
        ran = folder.run()
    assert ran.exit_code == 1 and "the command broke: KeyError" in ran.output
    assert SECRET not in ran.output
    assert stored == [0, 1, 2]
    assert [line["event"] for line in folder.runs] == ["opened"]
    path = next(folder.path.glob("replies-*.jsonl"))
    path.write_bytes(path.read_bytes()[:-20])
    assert folder.make_report().exit_code == 0
    assert "It broke off and wrote no end." in folder.report
    assert "never stored: 1-" in folder.report
    assert folder.run(again="the machine stopped").exit_code == 0
    assert len(api.requests) == 2 + 39
    assert "Answered: 40 of 40" in folder.report


def test_the_report_is_made_from_the_stored_replies_alone(
    folder: Folder,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a fault of the checking or of the report never touches a run,
    and the report is made from the stored replies with no call, no key and no
    money, as often as it is asked for;
    fails_when=such a fault leaves the run open or loses a reply, the terminal
    does not say what to do or prints the error's message, or `--report` calls,
    needs the key, or writes to the ledger or to the run's own files;
    no_claim=a reply is judged by the checks of the day the report is made.
    """

    def breaks(*_: Any) -> None:
        raise KeyError(SECRET)

    assert folder.make_report().exit_code == 1
    folder.lock()
    assert "no run was made yet" in folder.make_report().output
    for name in ("check_reading", "report_text"):
        with monkeypatch.context() as patched:
            patched.setattr(real_documents_run, name, breaks)
            ran = folder.make_report() if folder.runs else folder.run()
        assert ran.exit_code == 1 and "KeyError" in ran.output
        assert SECRET not in ran.output
        if name == "check_reading":
            assert "replies are safe" in ran.output and "--report" in ran.output
        assert [line["event"] for line in folder.runs] == ["opened", "closed"]
        assert len(folder.replies) == 40
    kept = {
        path: path.read_bytes()
        for path in (files.spend_ledger, *folder.path.rglob("*"))
        if path.is_file()
    }
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    reports = []
    for _ in range(2):
        made = folder.make_report()
        assert made.exit_code == 0, made.output
        assert SECRET not in made.output
        reports.append((folder.report, folder.results))
        (folder.path / "report.md").unlink()
    assert reports[0] == reports[1]
    assert "| time to decide | 40 | 0 | 0 |" in reports[0][0]
    assert len(api.requests) == 40
    assert all(path.read_bytes() == before for path, before in kept.items())


def test_nothing_is_traced_whatever_is_set(
    folder: Folder,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """protects=rules 5 and 7: with a Braintrust key, a project and a
    stand-in that would keep every call of a `dev` run, no call is kept and
    nothing but the provider is asked; and no text is logged or printed;
    fails_when=the run asks for what an eval's `dev` run is given, builds a
    sender, or writes a word of a text to a stream or a log;
    no_claim=the provider's own keeping of a call is its terms'. That no other
    module so much as names the tracing class is test_tracing.py's.
    """

    def never(*_: Any, **__: Any) -> None:
        raise AssertionError("a sender to Braintrust was built")

    stand_in = StandInTracer()
    monkeypatch.setenv("BRAINTRUST_API_KEY", MARKER_BRAINTRUST_KEY)
    settings.BRAINTRUST_PROJECT = PROJECT
    monkeypatch.setattr(tracing, "testing_tracer", stand_in)
    monkeypatch.setattr(tracing, "BraintrustTracer", never)
    # A run on `dev` would be traced now.
    assert tracing.tracer_for_eval("dev") is stand_in
    built: list[Any] = []

    def kept(*args: Any, **named: Any) -> Any:
        built.append(build_request_reader(*args, **named))
        return built[-1]

    monkeypatch.setattr(real_documents_run, "build_request_reader", kept)
    caplog.set_level("DEBUG")
    folder.lock()
    assert folder.run().exit_code == 0
    assert [reader._tracer for reader in built] == [None]
    assert (stand_in.calls, stand_in.missed_calls, stand_in.closings) == ([], 0, 0)
    assert {request.url.host for request in api.requests} == {"api.anthropic.com"}
    written = capfd.readouterr()
    assert SECRET not in written.out + written.err


@pytest.mark.parametrize("variable", real_documents_run.REFUSED_VARIABLES)
def test_no_run_with_another_address_or_the_sdks_log(
    folder: Folder,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
) -> None:
    """protects=rules 5 and 7: the documents go to the provider alone, and
    the SDK does not log them;
    fails_when=a run starts with one of the two variables set;
    no_claim=a proxy of the machine's own is not looked for.
    """
    folder.lock()
    monkeypatch.setenv(variable, "https://example.invalid")
    assert f"{variable} is set" in folder.run().output
    assert api.requests == [] and folder.runs == []


def test_what_is_too_long_or_has_no_reply_is_counted_apart(
    folder: Folder, api: CannedTransport
) -> None:
    """protects=rule 6: a set over the most bytes the runner sends is not
    sent and counts as too long; and a reply that came and is no answer, or
    is one the checks refuse whole, is no reply, neither right nor missed, and
    the run goes on;
    fails_when=a too long set is sent, one of them is graded, or stops it;
    no_claim=the size is the runner's own estimate, which counts 20,000 bytes
    for what stands around the texts.
    """
    # The first is over by itself. The second is over by the runner's estimate
    # alone, and would be sent if the run did not ask for it.
    for number, words in (("4", 900), ("5", 830)):
        more = "".join(
            f"\n== 20.{place} More\n{'All of it is made up. ' * words}\n"
            for place in range(10)
        )
        path = folder.path / "associations" / number / "declaration.txt"
        path.write_text(DECLARATION + more)
    folder.lock()
    entry = reading("")["asked"][0]
    api.replies = [
        message("no reading"),
        message(reading("", asked=[entry] * 4)),
        right,
    ]
    ran = folder.run()
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 24
    for number in "45":
        said = f"association {number}: answered 8; right, wrong, missed: 0, 0, 0; "
        assert f"{said}too long 8" in ran.output
    assert "no reply 2" in ran.output
    assert "Too long to read: 16" in folder.report and "No reply: 2" in folder.report
    assert "| time to decide | 22 | 0 | 0 |" in folder.report


# --- The comparison and the report ---------------------------------------------------


def _source(section: str = "7.2") -> Source:
    return Source("declaration", section, f"The words of {section}.")


def _compared(checked: CheckedReading, subject: str = "roof", **changed: Any) -> Json:
    request = TrialRequest.model_validate(
        {
            "id": "r",
            "association": "1",
            "subject": subject,
            "text": "A roof.",
            "sent_on": "2026-12-01",
        }
    )
    key = AssociationKey.model_validate({**KEY, **changed})
    points: Json = compare(checked, key, request)
    return points


@pytest.mark.parametrize(
    ("days", "answer", "grade"),
    [
        (45, 45, "right"),
        (30, 45, "wrong"),
        (None, 45, "missed"),
        (45, "none stated", "wrong"),
        (None, "none stated", "right"),
        (45, "no fixed number of days", "wrong"),
        (None, "no fixed number of days", "right"),
        (45, "unclear", "wrong"),
        (None, "unclear", "right"),
    ],
)
def test_the_time_beside_the_key(days: int | None, answer: Any, grade: str) -> None:
    """protects=rule 8 and the comparison of the time to decide;
    fails_when=a number the key does not give is right, or `unclear` is right
    where the agent states a day;
    no_claim=whether the key is right is the person's.
    """
    withheld = None if days is not None else "no_plain_days"
    checked = CheckedReading(limit=Limit(_source(), days, withheld))
    point = _compared(checked, time_to_decide={"answer": answer})[TIME]
    assert point["grade"] == grade
    if days is None:
        nothing = _compared(CheckedReading(), time_to_decide={"answer": answer})
        assert nothing[TIME]["grade"] == grade
    else:
        # Counted from the day before the request was sent, as the product does.
        assert f"{days} days, so by 20" in point["said"]


@pytest.mark.parametrize("unconfirmed", [False, True])
def test_silence_beside_the_key(unconfirmed: bool) -> None:
    """protects=rule 8 and the comparison of what silence means, whether or
    not code could confirm it;
    fails_when=the opposite, or a meaning where the key has none or is
    `unclear`, is anything but wrong, or a point left to a person is;
    no_claim=an unconfirmed meaning is held to be stated.
    """

    def graded(means: str | None, answer: str) -> str:
        silence = None if means is None else Silence(_source(), means, unconfirmed)
        points = _compared(CheckedReading(silence=silence), silence={"answer": answer})
        grade: str = points[SILENCE]["grade"]
        return grade

    assert graded("approved", "approved") == "right"
    for answer in ("denied", "not stated", "unclear"):
        assert graded("approved", answer) == "wrong"
    for left in (None, "other"):
        assert graded(left, "denied") == "missed"
        assert graded(left, "not stated") == graded(left, "unclear") == "right"


def test_what_is_handed_in_and_who_maintains_beside_the_key() -> None:
    """protects=rule 8 and the comparison of the other two points, and that
    who maintains a part is compared only where the key is asked;
    fails_when=a thing too many is right, a thing too few is not missed, or
    a party the key does not name is right;
    no_claim=a right answer from another section is right, and is listed for
    a person to look at.
    """

    def asked(*things: str) -> CheckedReading:
        return CheckedReading(asked=(Asked(_source("7.1"), things),) if things else ())

    def handed(checked: CheckedReading, answer: Any) -> str:
        key = {"all": {"answer": "unclear"}, "roof": {"answer": answer}}
        grade: str = _compared(checked, handed_in=key)[HANDED_IN]["grade"]
        return grade

    assert handed(asked("colors", "plans"), ["plans", "colors"]) == "right"
    assert handed(asked("plans"), ["plans", "colors"]) == "missed"
    assert handed(asked("plans", "samples"), ["plans", "colors"]) == "wrong"
    for answer in ("not stated", "unclear"):
        assert handed(asked("plans"), answer) == "wrong"
        assert handed(asked(), answer) == "right"

    def kept(who: str | None, subject: str) -> Json:
        upkeep = None if who is None else Upkeep(_source("7.5"), who)
        point: Json = _compared(CheckedReading(upkeep=upkeep), subject)[UPKEEP]
        return point

    assert kept("owner", "roof")["grade"] == "right"
    assert "another section" in kept("owner", "roof")["look"]
    assert kept("shared", "roof")["grade"] == "wrong"
    assert kept(None, "roof")["grade"] == "missed"
    assert kept("owner", "planting")["grade"] == "wrong"
    assert kept(None, "planting")["grade"] == "right"
    assert UPKEEP not in _compared(CheckedReading(), "paint")


def test_what_a_person_should_look_at() -> None:
    """protects=a right answer is listed for a person where the key and the
    agent differ on whether a sentence is there at all;
    fails_when=the agent quotes a sentence where the key says there is none,
    or none where the key says there is one, and nothing is said of it; or it
    is said of an answer that agrees or of an `unclear` one;
    no_claim=which of the two is right is the person's to say.
    """
    differ = "the key and the agent differ on whether a sentence is there"
    sentence = CheckedReading(limit=Limit(_source(), None, "no_plain_days"))
    for checked, answer, look in (
        (sentence, "none stated", differ),
        (CheckedReading(), "none stated", None),
        (CheckedReading(), "no fixed number of days", differ),
        (sentence, "no fixed number of days", None),
        (sentence, "unclear", None),
        (CheckedReading(), "unclear", None),
    ):
        point = _compared(checked, time_to_decide={"answer": answer})[TIME]
        assert (point["grade"], point["look"]) == ("right", look), answer


def test_the_report_says_which_wrong_silence_was_unconfirmed(
    folder: Folder, api: CannedTransport
) -> None:
    """protects=each wrong silence is said to have been shown as confirmed or
    as unconfirmed, and the unconfirmed ones against a key of `unclear` are
    counted, while each stays wrong;
    fails_when=the two are not told apart, one is not counted, or an
    unconfirmed one is anything but wrong;
    no_claim=what makes a meaning unconfirmed is the checks' own.
    """
    unclear = {**KEY, "silence": {"answer": "unclear"}}
    denied = {**KEY, "silence": {"answer": "denied"}}
    folder.write_key({"1": unclear, "2": unclear, "3": denied, "4": denied, "5": KEY})
    vague = "An application the panel sits on past the month counts as approved."
    for number in "123":
        path = folder.path / "associations" / number / "declaration.txt"
        path.write_text(DECLARATION.replace(SILENT, vague))

    def reply(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.read())
        found = reading(body["messages"][0]["content"])
        if vague in json.dumps(body["system"]):
            found["silence"]["quotation"] = vague
        return message(found)

    api.replies = [reply]
    folder.lock()
    ran = folder.run()
    assert ran.exit_code == 0, ran.output
    first = folder.report.split("## What this is")[0]
    assert first.count("  - Agent: approved, unconfirmed\n") == 24
    assert first.count("  - Agent: approved, confirmed\n") == 8
    assert "Of these 32, shown as confirmed: 8, shown as unconfirmed: 24." in first
    assert "- Silence stated, unconfirmed: 24, of them wrong: 24\n" in folder.report
    assert "wrong, unconfirmed, and the key says unclear: 16\n" in folder.report


def test_the_report_leads_with_a_wrong_deadline_and_silence_read_backwards(
    folder: Folder, api: CannedTransport
) -> None:
    """protects=rule 9: the wrong deadlines and the silence read wrongly come
    first, then every other wrong answer and every miss, each with the
    sentence the agent quoted beside the key's answer;
    fails_when=one is left out or stands later, a sentence or a key's answer
    is not there, or a share or a pass mark is written;
    no_claim=the layout is not held.
    """
    first = {**KEY, "time_to_decide": {"answer": 60, "note": "by the 2004 vote"}}
    second = {**KEY, "silence": {"answer": "denied"}}
    third = {**KEY, "silence": {"answer": "not stated"}}
    handed = {"all": {"answer": ["plans", "colors", "samples"]}}
    roof = {**KEY["upkeep"], "roof": {"answer": "association"}}
    fourth = {**KEY, "handed_in": handed, "upkeep": roof}
    folder.write_key({"1": first, "2": second, "3": third, "4": fourth, "5": KEY})
    folder.lock()
    ran = folder.run()
    assert ran.exit_code == 0, ran.output
    serious, rest = folder.report.split("## What this is")
    assert ": 24\n" in serious
    assert "the key can be the one in error" in serious
    assert "before the run by: a made-up person." in serious
    assert (
        "Silence read backwards: 8. Silence given a meaning where the key " in serious
    )
    assert "gives none: 8." in serious
    entry = (
        "- **1-roof** (r-1-roof), time to decide\n"
        "  - Key: 60; by the 2004 vote\n"
        "  - Agent: 45 days, so by 2027-01-14\n"
        f'  - first, section 7.2: "{AMENDED}"\n'
    )
    assert entry in serious
    others, misses = rest.split("### Misses: 8\n")
    assert "### Other wrong answers: 1\n" in others
    assert f'"{ROOFS}"' in others and "  - Key: association\n" in others
    assert "  - Key: plans, colors, samples\n  - Agent: colors, plans\n" in misses
    assert "%" not in folder.report and "pass" not in folder.report.lower()
