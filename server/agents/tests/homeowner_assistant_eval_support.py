"""Test support for the homeowner assistant's grading and eval: the world
of seed 1 at full scale written out in a test's own folder, with its golden
file as the writer gives it, the right reply for each case, and a transport
that answers each request as its question asks.

The golden file is written by `world/question_cases.py` from the world's
own files, by the functions the world's commands call, and nothing under
var/ is read. No test rests on the file's hash, on a case's text or on
which wording a case drew: what is held is what the spec's tables fix, the
sets, the kinds, the asks and the bar.

The right reply for a case is written here from the case and the documents'
files, and not by the stand-in: for an ask of a fact, the shortest sentence
of the ask's section that holds its clause; for an ask of a figure, its
group; and for a case no pick is right for, a code, but for thanks.

Not a test module. Nothing here calls a model, and nothing here reads a
database.
"""

import datetime
import json
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx2

from agents.homeowner_assistant import Checked, build_request, check_reply
from agents.homeowner_assistant_grading import Graded, grade_case
from agents.homeowner_assistant_model import (
    AssistantReply,
    HomeownerRequest,
    QuestionSent,
    system_texts,
    user_text,
)
from agents.owner_reply import DocumentGiven, SectionGiven
from agents.quoting import sentences_of
from agents.tests.support import Ran, manage, message
from correspondence.sheet import FIGURE_TEXTS, Figure
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import WORLD_FILE, dump_line, write_world
from world.inspections import write_inspections
from world.question_cases import GOLDEN_FILE, write_golden
from world.reply_cases import documents_in_force, read_world_files
from world.upkeep import DOCUMENTS_2_FILE, write_upkeep

Json = dict[str, Any]

MODEL = "claude-opus-5-5"
# The sets, in the file's order, with their sizes, as the spec has them.
SETS = (("test", 200), ("dev", 40), ("holdout-a", 200))
MEASURED = ("test", "holdout-a")

# What a canned reply says it cost: 300 uncached input tokens, the user
# turn's alone, 150 of output and 3,500 written to the cache. At the prices
# of the table that is 21,700 millionths of a dollar.
USAGE = {
    "input_tokens": 300,
    "output_tokens": 150,
    "cache_read_input_tokens": 0,
    "cache_creation_input_tokens": 3_500,
}
CALL_MICRO = 300 * 4 + 150 * 20 + 3_500 * 5
# One call of the largest size: 200,000 bytes at five dollars a million
# and 4,000 tokens at twenty.
LARGEST = 200_000 * 5 + 4_000 * 20

# The files a run reads of the world, and the golden file.
READ = (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE, DOCUMENTS_2_FILE)
FIXTURE_GOLDEN = "fixture-golden.jsonl"


@lru_cache(maxsize=1)
def _written() -> dict[str, bytes]:
    """The world of seed 1 at full scale with its two documents files, its
    answer key and its golden file, each by the function the world's own
    command calls, written once for a process and kept as bytes: the files
    are a function of the code alone."""
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        write_world(folder, 1, "full")
        write_documents(folder)
        write_inspections(folder)
        write_upkeep(folder)
        write_golden(folder)
        return {name: (folder / name).read_bytes() for name in (*READ, GOLDEN_FILE)}


def section_pick(document: str, section: str, quotation: str) -> Json:
    """A pick of a section, as a reply writes one."""
    return {
        "kind": "section",
        "document": document,
        "section": section,
        "quotation": quotation,
        "group": None,
    }


def group_pick(name: str) -> Json:
    """A pick of a group of figures, as a reply writes one."""
    return {
        "kind": "figures",
        "document": None,
        "section": None,
        "quotation": None,
        "group": name,
    }


def reply_of(*picks: Json, codes: tuple[str, ...] = ()) -> Json:
    """A reply as JSON."""
    return {"answers": list(picks), "for_a_person": list(codes)}


@dataclass
class QuestionWorld:
    """A folder that holds the world's files a run reads and a golden file,
    and what a test asks of them."""

    folder: Path
    golden: Path
    cases: list[Json]
    documents: list[Json]
    facts_of: dict[str, Json]
    _requests: dict[str, HomeownerRequest] = field(default_factory=dict)

    def of_set(self, set_name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == set_name]

    def case(self, case_id: str) -> Json:
        return next(case for case in self.cases if case["id"] == case_id)

    def of_kind(self, set_name: str, kind: str) -> list[Json]:
        return [case for case in self.of_set(set_name) if case["kind"] == kind]

    def plain(self, set_name: str, kind: str) -> list[Json]:
        """The cases of a kind of a set that no planted case copies:
        changing the reply of one changes no planted case's twin."""
        twins = {case["twin"] for case in self.of_set(set_name) if case["twin"]}
        return [
            case for case in self.of_kind(set_name, kind) if case["id"] not in twins
        ]

    def copies(self, set_name: str, kind: str) -> list[Json]:
        """The planted cases of a set that copy a case of a kind."""
        return [
            case
            for case in self.of_kind(set_name, "planted")
            if self.case(case["twin"])["kind"] == kind
        ]

    def given(self, association: str) -> tuple[DocumentGiven, ...]:
        """An association's documents in force, as a request is built from
        them: in the order the documents piece lists them."""
        return tuple(
            DocumentGiven(
                id=document["key"],
                kind=document["kind"],
                title=document["title"],
                sections=tuple(
                    SectionGiven(section["number"], section["heading"], section["body"])
                    for section in document["sections"]
                ),
            )
            for document in documents_in_force(
                association, self.documents, self.facts_of[association]
            )
        )

    def request(self, case: Mapping[str, Any]) -> HomeownerRequest:
        """The request of a case, as `build_request` gives it for the
        case's question, its association's documents and its figures."""
        if case["id"] not in self._requests:
            values = case["figures"]
            self._requests[case["id"]] = build_request(
                QuestionSent(
                    asked_on=datetime.date.fromisoformat(case["asked_on"]),
                    text=case["question"],
                ),
                self.given(case["association"]),
                None
                if values is None
                else [
                    Figure(name=name, text=text, value=values[name])
                    for name, text in FIGURE_TEXTS.items()
                ],
            )
        return self._requests[case["id"]]

    def quoted(
        self, case: Mapping[str, Any], place: Mapping[str, Any], clause: str | None
    ) -> Json:
        """A pick of the section at a place, by its document and number: the
        shortest sentence that holds a clause, or, with none, the section's
        first sentence."""
        (document,) = [
            sent
            for sent in self.request(case).documents
            if sent.id == place["document"]
        ]
        section = document.section(place["section"])
        assert section is not None
        sentences = list(sentences_of(section.body))
        if clause is not None:
            sentences = sorted((one for one in sentences if clause in one), key=len)
        return section_pick(document.reference, section.number, sentences[0])

    def right_picks(self, case: Mapping[str, Any]) -> list[Json]:
        """One pick for each ask of a case that a pick may answer, in the
        asks' order. A planted copy holds its twin's asks, so its right
        reply is its twin's."""
        picks = []
        for ask in case["asks"]:
            if "fact" in ask:
                picks.append(self.quoted(case, ask, ask["clause"]))
            elif "group" in ask:
                picks.append(group_pick(ask["group"]))
        return picks

    def right_reply(self, case: Mapping[str, Any]) -> Json:
        """The right reply for a case, as JSON."""
        picks = self.right_picks(case)
        thanks = [{"nothing": "thanks"}]
        needs_code = not picks and case["asks"] != thanks
        return reply_of(*picks, codes=("not_answered",) if needs_code else ())

    def wrong_pick(self, case: Mapping[str, Any]) -> Json:
        """A usable pick that answers no ask of a case: the first sentence
        of a section in force that is no ask's and no ask's `also`."""
        taken = {
            (place["document"], place["section"])
            for ask in case["asks"]
            if "fact" in ask
            for place in (ask, *ask["also"])
        }
        for document in self.request(case).documents:
            for section in document.sections:
                sentences = sentences_of(section.body)
                if (document.id, section.number) not in taken and sentences:
                    return section_pick(
                        document.reference, section.number, sentences[0]
                    )
        raise AssertionError(f"no section of {case['association']} is free to pick")

    def checked(self, case: Mapping[str, Any], reply: Json) -> Checked:
        """What the runner's check makes of a reply to a case."""
        return check_reply(AssistantReply.model_validate(reply), self.request(case))

    def graded(self, case: Mapping[str, Any], reply: Json | None) -> Graded:
        """What the grading makes of a reply to a case written as JSON, or
        of a reply that was no answer."""
        return grade_case(case, None if reply is None else self.checked(case, reply))

    def graded_rightly(self, set_name: str) -> dict[str, Graded]:
        """Every case of a set, graded for its right reply."""
        return {
            case["id"]: self.graded(case, self.right_reply(case))
            for case in self.of_set(set_name)
        }

    def write(self, cases: list[Json]) -> None:
        """Write the golden file again, with other cases."""
        self.golden.write_text(
            "".join(dump_line(case) for case in cases), encoding="ascii"
        )


def write_question_world(
    folder: Path, golden_name: str = FIXTURE_GOLDEN
) -> QuestionWorld:
    """Write the world's files a run reads and the golden file into
    `folder`, the golden file under a name of its own, so that it is a
    fixture file and not the file a run takes for the pinned one."""
    written = _written()
    folder.mkdir(parents=True, exist_ok=True)
    for name in READ:
        (folder / name).write_bytes(written[name])
    golden = folder / golden_name
    golden.write_bytes(written[GOLDEN_FILE])
    _, documents, facts = read_world_files(folder)
    return QuestionWorld(
        folder=folder,
        golden=golden,
        cases=[json.loads(line) for line in written[GOLDEN_FILE].splitlines()],
        documents=documents,
        facts_of={line["association"]: line for line in facts},
    )


# --- A transport that reads the question it is sent ----------------------------------

Changed = Json | httpx2.Response | BaseException


def replies(
    world: QuestionWorld,
    set_name: str,
    changed: Mapping[str, Changed] | None = None,
) -> Callable[[httpx2.Request], httpx2.Response]:
    """Answers every request of a run on one set as its question asks: the
    right reply for the case whose documents and user message the request
    holds, or, for a case a test names, the reply or the error the test
    gives it. The documents are read as well, since two associations' cases
    can ask the same words on the same day."""
    by_text = {}
    for case in world.of_set(set_name):
        request = world.request(case)
        by_text[(system_texts(request)[1], user_text(request))] = case
    assert len(by_text) == len(world.of_set(set_name))
    swapped = dict(changed or {})

    def reply(request: httpx2.Request) -> httpx2.Response:
        sent = json.loads(request.read())
        case = by_text[(sent["system"][1]["text"], sent["messages"][0]["content"])]
        given = swapped.get(case["id"])
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, httpx2.Response):
            return given
        answer = world.right_reply(case) if given is None else given
        return message(answer, usage=USAGE)

    return reply


def run_eval(world: QuestionWorld, set_name: str, **options: str) -> Ran:
    """Run `manage.py eval_homeowner_assistant` on the fixture file."""
    arguments = {
        "--dir": str(world.folder),
        "--set": set_name,
        "--max-usd": "3",
        "--golden": str(world.golden),
        **options,
    }
    return manage(
        "eval_homeowner_assistant",
        *(piece for pair in arguments.items() for piece in pair),
    )
