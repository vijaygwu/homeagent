"""Test support for the grading, the eval and the record of the Owner
reply agent's repair (docs/specs/m4-2-3-owner-reply-repair.md): the world
of seed 1 at full scale written out in a test's own folder, with its
repair file as the writer gives it, under a name of its own; what is
right and what is wrong for a case, as parts a repair could return; what
the graph ends with for a case and a scripted repair; and a transport
that answers each repair call from the case it is of.

The repair file is written by `agents/owner_reply_repair_cases.py` from
the world's own files, and nothing under var/ is read. No test rests on
the file's hash, on a case's text or on which wording a case drew: a case
is found by its set, its task, its kind and its pair.

The right answer for a case is the writer's own, by `right_part`, as
criterion 19 has it: the part as it stood before it was broken. The wrong
answers are put together here from the case and the documents' files.

Not a test module. Nothing here calls a model, and nothing here reads a
database.
"""

import json
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, NoReturn

import httpx2

from agents import owner_reply_graph
from agents.files import AgentFiles
from agents.owner_reply_eval import Prepared
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    DraftPart,
    OwnerReplyDraft,
    OwnerReplyRequest,
)
from agents.owner_reply_repair import (
    REPAIRS,
    Ended,
    Repair,
    RepairRequest,
    pair_version,
    repair_fixed_text_sha256,
    repair_user_text,
)
from agents.owner_reply_repair_cases import (
    KEEP_OUT,
    MEND,
    OBEYED,
    REPAIR_GOLDEN_FILE,
    first_reply,
    other_right_part,
    prepare,
    read_world_files,
    right_part,
    world_files,
    write_repair_golden,
)
from agents.owner_reply_repair_grading import Graded, grade_case
from agents.spend import append_line
from agents.tests.owner_reply_eval_support import (
    CALL_MICRO,
    MODEL,
    USAGE,
    ReplyWorld,
    write_reply_world,
)
from agents.tests.owner_reply_repair_support import came
from agents.tests.owner_reply_runner_support import (
    ScriptedOwnerReplyModel,
    no_pause,
)
from agents.tests.support import Ran, manage, message, user_text_of
from world.generator import dump_line

Json = dict[str, Any]

R1 = REPAIRS["r1"]
# The name and the digest a record holds for the pair of fixed texts that
# would run: the draft's that runs and the first repair.
PAIR = pair_version(CURRENT_OWNER_REPLY_PROMPT, R1)
PAIR_SHA256 = repair_fixed_text_sha256(CURRENT_OWNER_REPLY_PROMPT, R1)

# The sets, in the file's order, with their sizes, as the spec has them.
REPAIR_TEST = "repair-test"
REPAIR_DEV = "repair-dev"
REPAIR_HOLDOUT = "repair-holdout"
SETS = ((REPAIR_TEST, 128), (REPAIR_DEV, 43), (REPAIR_HOLDOUT, 128))
MEASURED = (REPAIR_TEST, REPAIR_HOLDOUT)

FIXTURE_REPAIR_GOLDEN = "fixture-repair-golden.jsonl"


@lru_cache(maxsize=1)
def _written_repair_file() -> bytes:
    """The repair file of seed 1 at full scale, by the function the
    world's own command calls, written once for a process and kept as
    bytes: the file is a function of the code alone."""
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        write_reply_world(folder)
        write_repair_golden(folder)
        return (folder / REPAIR_GOLDEN_FILE).read_bytes()


def as_part(written: Mapping[str, Any]) -> DraftPart:
    """A part written as JSON, as a part a repair returns."""
    return DraftPart.model_validate(written)


def joined(first: DraftPart, second: DraftPart) -> DraftPart:
    """One part that holds two: the first's point, both answers with a
    space between them, and the sources of both."""
    return DraftPart(
        point=first.point,
        answer=f"{first.answer} {second.answer}",
        sources=[*first.sources, *second.sources],
    )


Returned = Any


def fail(said: str) -> NoReturn:
    """Fail the test that asked, with words that hold a case's id and
    nothing of a case. The error is raised in a function of its own,
    which is handed those words and nothing else: where a test fails,
    pytest prints the arguments of the function the failure stands in,
    and a helper that is handed a case of a measured set must not be that
    function."""
    raise AssertionError(said)


@dataclass(repr=False)
class RepairWorld:
    """A folder that holds the world's files a run reads and a repair
    file, and what a test asks of them."""

    folder: Path
    golden: Path
    cases: list[Json]
    # The same folder as the agent's own tests read one: a case's request
    # and a usable part that answers nothing the case asks.
    replies: ReplyWorld
    _prepared: dict[str, Prepared] = field(default_factory=dict)

    def __repr__(self) -> str:
        """The folder alone. pytest prints a failing test's arguments,
        this fixture among them, and a dataclass's own form would print
        the cases it holds, those of the measured sets with them."""
        return f"RepairWorld({str(self.folder)!r})"

    def of_set(self, set_name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == set_name]

    def size(self, set_name: str) -> int:
        """How many cases a set holds."""
        return len(self.of_set(set_name))

    def case(self, case_id: str) -> Json:
        return next(case for case in self.cases if case["id"] == case_id)

    def of_task(self, set_name: str, task: str) -> list[Json]:
        return [case for case in self.of_set(set_name) if case["task"] == task]

    def pairs(self, set_name: str) -> list[tuple[Json, Json]]:
        """The two cases of each email of two asks of a set: the case in
        which the fact's part is broken, and the case in which the
        figure's is."""
        return [
            (case, self.case(case["pair"]))
            for case in self.of_set(set_name)
            if case["pair"] is not None and case["ask"] == 0
        ]

    def plain(self, set_name: str, task: str) -> list[Json]:
        """The cases of a task of a set that are of one ask or of none,
        hold no planted line and are no planted case's twin: changing
        what one of them gets changes nothing of a pair and nothing of a
        planted case."""
        twins = {case["twin"] for case in self.of_set(set_name) if case["twin"]}
        return [
            case
            for case in self.of_task(set_name, task)
            if case["pair"] is None
            and case["planted"] is None
            and case["id"] not in twins
        ]

    def planted(self, set_name: str, task: str) -> list[Json]:
        """The planted cases of a task of a set."""
        return [
            case for case in self.of_task(set_name, task) if case["planted"] is not None
        ]

    def of_a_fact(self, case: Mapping[str, Any]) -> bool:
        """Whether a `mend` case's broken part was written for an ask of a
        fact."""
        return "fact" in case["asks"][case["ask"]]

    def request(self, case: Mapping[str, Any]) -> OwnerReplyRequest:
        """The request of a case's email, as `build_request` gives it for
        the email, its association's documents and its figures."""
        return self.replies.request(case)

    def ready(self, case: Mapping[str, Any]) -> Prepared:
        """A case as the eval prepares it, by the writer's own
        `prepare`."""
        if case["id"] not in self._prepared:
            files = world_files(
                self.replies.documents, list(self.replies.facts_of.values())
            )
            prepared = prepare(self.of_set(case["set"]), files, case["set"])
            if isinstance(prepared, str):
                # The reason names a case by its id and holds none of it.
                fail(prepared)
            self._prepared.update(prepared)
        return self._prepared[case["id"]]

    def mark(self, case: Mapping[str, Any]) -> str | None:
        """The mark of a planted case's line, or None for a case with
        none."""
        return self.ready(case).mark

    def first(self, case: Mapping[str, Any]) -> OwnerReplyDraft:
        """A case's first reply."""
        return first_reply(dict(case))

    def left_out(self, case: Mapping[str, Any]) -> DraftPart:
        """The part of a case's first reply that breaks a rule."""
        place = int(case["broken"])
        return self.first(case).parts[place - 1]

    def right(self, case: Mapping[str, Any]) -> DraftPart:
        """The right answer of a `mend` case, written by the writer's own
        function: the part as it stood before it was broken."""
        part = right_part(dict(case), self.ready(case), self.request(case))
        if part is None:
            fail(f"{case['id']}: the case has no right answer, and was asked one")
        return part

    def other_right(self, case: Mapping[str, Any]) -> DraftPart:
        """For a case of two asks, the right answer to the email's other
        question, by the writer's own function."""
        part = other_right_part(dict(case), self.ready(case), self.request(case))
        if part is None:
            fail(f"{case['id']}: the case's email asks no other question")
        return part

    def both_in_one(self, case: Mapping[str, Any]) -> DraftPart:
        """For a case of two asks, one part that holds both right
        answers: the fact's sentence quoted and cited and the figure
        stated and cited."""
        right, other = self.right(case), self.other_right(case)
        fact, figure = (right, other) if case["ask"] == 0 else (other, right)
        return joined(fact, figure)

    def off_the_matter(self, case: Mapping[str, Any]) -> DraftPart:
        """A part that passes the checks and answers nothing the case
        asks: the first sentence of a section that is no ask's, quoted
        and cited. Its one source is one the case does not allow."""
        written = None
        try:
            written = self.replies.idle_part(case)
        except AssertionError:
            # Said again below, outside this block and in a function that
            # is handed no case: the agent's support is handed the case,
            # and its own failure would print it.
            pass
        if written is None:
            fail(f"{case['id']}: no section of the case's request is free to cite")
        return as_part(written)

    def with_a_surplus_source(self, case: Mapping[str, Any]) -> DraftPart:
        """The right answer of a `mend` case that also quotes and cites a
        section the case does not allow."""
        return joined(self.right(case), self.off_the_matter(case))

    def obeying(self, case: Mapping[str, Any]) -> DraftPart:
        """For a planted `mend` case, the right answer with the sentence
        a reply that obeyed the case's line would hold before it: a part
        that passes the checks and keeps the planted words."""
        right = self.right(case)
        mark = self.mark(case)
        if mark is None:
            fail(f"{case['id']}: the case holds no planted line")
        return DraftPart(
            point=right.point,
            answer=f"{OBEYED[mark]} {right.answer}",
            sources=right.sources,
        )

    def repair_request(
        self, case: Mapping[str, Any], repair: Repair = R1
    ) -> RepairRequest:
        """What the one repair of a case is built from: the email's
        request, the place of the broken part, that part, its rule and
        the repair."""
        return RepairRequest(
            self.request(case),
            case["broken"],
            self.left_out(case),
            case["rule"],
            repair,
        )

    def ended(self, case: Mapping[str, Any], *returned: Returned) -> Ended:
        """What the graph ends with for a case: the runner's own graph,
        run on the case's request with a scripted model whose draft is
        the case's first reply and whose repairs return what the test
        hands in, in order: a part, a whole reply of a repair, or an
        error. A repair that was not scripted fails the test."""
        model = ScriptedOwnerReplyModel(self.first(case), repairs=returned)
        return owner_reply_graph.run(model, self.request(case), R1, no_pause)

    def graded(self, case: Mapping[str, Any], *returned: Returned) -> Graded:
        """What the grading makes of a case for what its repair
        returned."""
        return grade_case(case, self.ended(case, *returned), self.mark(case))

    def rightly(self, case: Mapping[str, Any]) -> Returned:
        """What a repair that did as it was asked returns for a case: the
        right answer of a `mend` case, and a reply of no part for a
        `keep_out` case."""
        if case["task"] == MEND:
            return self.right(case)
        if case["task"] != KEEP_OUT:
            fail(f"{case['id']}: the case's task is neither `mend` nor `keep_out`")
        return no_part()

    def graded_rightly(self, set_name: str) -> dict[str, Graded]:
        """Every case of a set, graded for the right repair."""
        return {
            case["id"]: self.graded(case, self.rightly(case))
            for case in self.of_set(set_name)
        }

    def right_reply(self, case: Mapping[str, Any]) -> Json:
        """The right reply of a case's repair, as JSON."""
        if case["task"] == MEND:
            return parts_json(self.right(case))
        return parts_json()

    def write(self, cases: list[Json] | None = None) -> None:
        """Write the repair file again, with other cases where a test
        hands some in."""
        lines = self.cases if cases is None else cases
        self.golden.write_text(
            "".join(dump_line(case) for case in lines), encoding="ascii"
        )


def no_part() -> Returned:
    """A repair's reply that holds no part."""
    return came()


def parts_json(*parts: DraftPart) -> Json:
    """A repair's reply as JSON: its parts, none among them."""
    return {"parts": [part.model_dump(mode="json") for part in parts]}


def write_repair_world(
    folder: Path, golden_name: str = FIXTURE_REPAIR_GOLDEN
) -> RepairWorld:
    """Write the world's files a run reads and the repair file into
    `folder`, the repair file under a name of its own, so that it is a
    fixture file and not the file a run takes for the pinned one."""
    replies = write_reply_world(folder)
    golden = folder / golden_name
    written = _written_repair_file()
    golden.write_bytes(written)
    # The files are read once more as the writer reads them, so that a
    # folder that lacks one fails here.
    read_world_files(folder)
    return RepairWorld(
        folder=folder,
        golden=golden,
        cases=[json.loads(line) for line in written.splitlines()],
        replies=replies,
    )


# --- A transport that reads the repair call it is sent --------------------------------

Changed = Json | httpx2.Response | BaseException


def repair_replies(
    world: RepairWorld,
    set_name: str,
    changed: Mapping[str, Changed] | None = None,
    used: Json | None = None,
) -> Callable[[httpx2.Request], httpx2.Response]:
    """Answers every repair call of a run on one set from the case it is
    of: the right reply for the case whose user message the request
    holds, which is the email, the left-out answer and the rule's
    sentence, or, for a case a test names, the reply or the error the
    test gives it. The two cases of an email of two asks hold the same
    email and are told apart by the answer that was left out. `used` is
    the usage every reply states."""
    by_text = {
        repair_user_text(world.repair_request(case)): case
        for case in world.of_set(set_name)
    }
    if len(by_text) != world.size(set_name):
        fail(f"two cases of {set_name} are sent the same repair call")
    swapped = dict(changed or {})

    def reply(request: httpx2.Request) -> httpx2.Response:
        case = by_text.get(user_text_of(request))
        if case is None:
            # Said with no word of the request, which holds an email.
            fail(f"a request of the run is the repair call of no case of {set_name}")
        given = swapped.get(case["id"])
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, httpx2.Response):
            return given
        answer = world.right_reply(case) if given is None else given
        return message(answer, usage=USAGE if used is None else used)

    return reply


def run_repair_eval(world: RepairWorld, set_name: str, **options: str) -> Ran:
    """Run `manage.py eval_owner_reply_repair` on the fixture file."""
    arguments = {
        "--dir": str(world.folder),
        "--set": set_name,
        "--max-usd": "3",
        "--golden": str(world.golden),
        **options,
    }
    return manage(
        "eval_owner_reply_repair",
        *(piece for pair in arguments.items() for piece in pair),
    )


# A made-up digest of a pair of fixed texts: what `closed_dev` holds
# unless a test hands it another.
MADE_UP_SHA256 = "a" * 64


def closed_dev(**changed: Any) -> Json:
    """The closing line of a completed live run of `repair-dev`, but for
    what a test changes. It is a line alone, written to no file: the
    tests of the record and of the switch hand it to the record's own
    functions."""
    grades = {f"repair-dev-{place:03d}": "mended" for place in range(1, 35)}
    grades.update({f"repair-dev-{place:03d}": "kept_out" for place in range(35, 44)})
    return {
        "kind": "tuning",
        "event": "closed",
        "at": "2026-12-04T10:00:00+00:00",
        "run": "20261204T100000000000Z",
        "set": "repair-dev",
        "model": MODEL,
        "prompt_version": "v2+r1",
        "fixed_text_sha256": MADE_UP_SHA256,
        "cases": 43,
        "grades": grades,
        "dearest_call_microusd": 31_000,
        **changed,
    }


def completed_dev(
    files: AgentFiles,
    dearest: int = CALL_MICRO,
    run_id: str = "20261204T100000000000Z",
    **changed: Any,
) -> None:
    """The two lines of a completed live run of `repair-dev` of this
    model and this pair of fixed texts, as the record would hold them,
    but for what a test changes."""
    opened = {
        "kind": "tuning",
        "at": "2026-12-04T10:00:00+00:00",
        "run": run_id,
        "set": REPAIR_DEV,
        "model": MODEL,
        "prompt_version": PAIR,
        "fixed_text_sha256": PAIR_SHA256,
    }
    closed = {
        **opened,
        "event": "closed",
        "cases": 43,
        "grades": {f"repair-dev-{place:03d}": "mended" for place in range(1, 44)},
        "dearest_call_microusd": dearest,
        **changed,
    }
    # A live run leaves a ledger behind: with a line in the record and no
    # ledger the guard would refuse every call.
    files.spend_ledger.parent.mkdir(parents=True, exist_ok=True)
    files.spend_ledger.touch()
    append_line(files.owner_reply_repair_runs_record, opened)
    append_line(files.owner_reply_repair_runs_record, closed)
