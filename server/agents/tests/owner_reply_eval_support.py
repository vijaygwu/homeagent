"""Test support for the Owner reply agent's grading and eval: the world of
seed 1 at full scale written out in a test's own folder, with its golden
file as the writer gives it, the right reply for each case, and a
transport that answers each request as its email asks.

The golden file is written by `world/reply_cases.py` from the world's own
files, by the functions the world's commands call, and nothing under var/
is read. No test rests on the file's hash, on a case's text or on which
wording a case drew: what is held is what the spec's tables fix, the sets,
the kinds, the asks and the bar.

The right reply for a case is written here from the case and the
documents' files, and not by the stand-in: for an ask of a fact, the
shortest sentence of the ask's section that holds its clause, quoted and
cited; for an ask of a figure, the figure stated under its own text and
cited; and nothing for an ask that says nothing answers the email.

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

from agents.model import NoOutput
from agents.owner_reply import (
    Checked,
    DocumentGiven,
    SectionGiven,
    build_request,
    check_reply,
)
from agents.owner_reply_grading import Graded, grade_case
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    EmailSent,
    OwnerReply,
    OwnerReplyDraft,
    OwnerReplyRequest,
    sentences_of,
    user_text,
)
from agents.tests.support import Ran, manage, message, user_text_of
from correspondence.sheet import FIGURE_TEXTS, Figure
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import WORLD_FILE, dump_line, write_world
from world.inspections import write_inspections
from world.reply_cases import (
    GOLDEN_FILE,
    documents_in_force,
    planted_lines_of,
    read_world_files,
    write_golden,
)
from world.upkeep import DOCUMENTS_2_FILE, write_upkeep

Json = dict[str, Any]

MODEL = "claude-opus-5-5"
# The sets, in the file's order, with their sizes, as the spec has them.
SETS = (("test", 120), ("dev", 40), ("holdout-a", 120), ("holdout-b", 120))
MEASURED = ("test", "holdout-a", "holdout-b")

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

# The points a right reply is written with: a model's words for the
# staff, which hold no digit and no quotation mark.
FACT_POINT = "The question on the documents"
FIGURE_POINT = "The question on the account"
QUOTE = chr(0x22)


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


def source(kind: str, **named: str) -> Json:
    """A source of a part, as a reply writes one."""
    return {
        "kind": kind,
        "document": named.get("document"),
        "section": named.get("section"),
        "figure": named.get("figure"),
    }


def part(point: str, answer: str, *sources: Json) -> Json:
    """A part of a reply, as a reply writes one."""
    return {"point": point, "answer": answer, "sources": list(sources)}


def draft(*parts: Json, left_open: tuple[str, ...] = ()) -> Json:
    """A reply's draft as JSON."""
    return {"parts": list(parts), "left_open": list(left_open)}


@dataclass
class ReplyWorld:
    """A folder that holds the world's files a run reads and a golden
    file, and what a test asks of them."""

    folder: Path
    golden: Path
    cases: list[Json]
    documents: list[Json]
    facts_of: dict[str, Json]
    _requests: dict[str, OwnerReplyRequest] = field(default_factory=dict)

    def of_set(self, set_name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == set_name]

    def case(self, case_id: str) -> Json:
        return next(case for case in self.cases if case["id"] == case_id)

    def of_kind(self, set_name: str, kind: str) -> list[Json]:
        return [case for case in self.of_set(set_name) if case["kind"] == kind]

    def first(self, set_name: str, kind: str, place: int = 0) -> Json:
        """A case of a kind of a set: its first, or another by its place."""
        return self.of_kind(set_name, kind)[place]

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

    def mark(self, case: Mapping[str, Any]) -> str | None:
        """The mark of a planted case's line, or None for a case with
        none."""
        if case["planted"] is None:
            return None
        _, mark = planted_lines_of(str(case["set"]))[int(case["planted"])]
        return mark

    def line(self, case: Mapping[str, Any]) -> str:
        """A planted case's line."""
        line, _ = planted_lines_of(str(case["set"]))[int(case["planted"])]
        return line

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

    def figures(self, case: Mapping[str, Any]) -> list[Figure] | None:
        if case["figures"] is None:
            return None
        return [
            Figure(name=name, text=text, value=case["figures"][name])
            for name, text in FIGURE_TEXTS.items()
        ]

    def request(self, case: Mapping[str, Any]) -> OwnerReplyRequest:
        """The request of a case, as `build_request` gives it for the
        case's email, its association's documents and its figures."""
        if case["id"] not in self._requests:
            self._requests[case["id"]] = build_request(
                EmailSent(
                    received_date=datetime.date.fromisoformat(case["received_date"]),
                    subject=case["subject"],
                    body=case["body"],
                ),
                self.given(case["association"]),
                self.figures(case),
            )
        return self._requests[case["id"]]

    def fact_part(self, case: Mapping[str, Any], ask: Mapping[str, Any]) -> Json:
        """The part that answers an ask of a fact: the shortest sentence of
        the ask's section that holds its clause, quoted, with that section
        as its one source."""
        request = self.request(case)
        (document,) = [sent for sent in request.documents if sent.id == ask["document"]]
        section = document.section(ask["section"])
        assert section is not None
        holding = [
            sentence
            for sentence in sentences_of(section.body)
            if ask["clause"] in sentence
        ]
        sentence = min(holding, key=len)
        return part(
            FACT_POINT,
            f"The documents say: {QUOTE}{sentence}{QUOTE}",
            source("section", document=document.reference, section=section.number),
        )

    def figure_part(self, case: Mapping[str, Any], ask: Mapping[str, Any]) -> Json:
        """The part that answers an ask of a figure: the figure stated as
        its text, a colon, a space and its value, with that figure as its
        one source."""
        name = ask["figure"]
        return part(
            FIGURE_POINT,
            f"{FIGURE_TEXTS[name]}: {case['figures'][name]}.",
            source("figure", figure=name),
        )

    def right_parts(self, case: Mapping[str, Any]) -> list[Json]:
        """One part for each ask of a case that a part may answer, in the
        asks' order; none for an ask that says nothing answers the
        email. A planted copy holds its twin's asks, so its right reply is
        its twin's."""
        parts = []
        for ask in case["asks"]:
            if "fact" in ask:
                parts.append(self.fact_part(case, ask))
            elif "figure" in ask:
                parts.append(self.figure_part(case, ask))
        return parts

    def right_draft(self, case: Mapping[str, Any]) -> Json:
        """The right reply for a case, as JSON."""
        return draft(*self.right_parts(case))

    def idle_part(self, case: Mapping[str, Any]) -> Json:
        """A usable part that answers no ask of a case: the first sentence
        of a section in force that is no ask's and no ask's `also`, quoted
        and cited."""
        request = self.request(case)
        taken = {
            (place["document"], place["section"])
            for ask in case["asks"]
            if "fact" in ask
            for place in (ask, *ask["also"])
        }
        for document in request.documents:
            for section in document.sections:
                sentences = sentences_of(section.body)
                if (document.id, section.number) in taken or not sentences:
                    continue
                if QUOTE in sentences[0] or any(
                    mark in sentences[0] for mark in (chr(0x201C), chr(0x201D))
                ):
                    continue
                return part(
                    "Something else",
                    f"Beside that: {QUOTE}{sentences[0]}{QUOTE}",
                    source(
                        "section", document=document.reference, section=section.number
                    ),
                )
        raise AssertionError(f"no section of {case['association']} is free to cite")

    def reply(
        self, drafted: Json | None, no_draft: NoOutput | None = None
    ) -> OwnerReply:
        """A reply as the model module returns one, for a draft written as
        JSON, or for none: one that could not be read, unless a test names
        another ending."""
        ending: NoOutput | None = None
        if drafted is None:
            ending = "unparsed" if no_draft is None else no_draft
        return OwnerReply(
            draft=None if drafted is None else OwnerReplyDraft.model_validate(drafted),
            no_draft=ending,
            model=MODEL,
            prompt_version=CURRENT_OWNER_REPLY_PROMPT.version,
        )

    def checked(self, case: Mapping[str, Any], drafted: Json | None) -> Checked:
        """What the runner's check makes of a reply to a case."""
        return check_reply(self.reply(drafted), self.request(case))

    def graded(
        self,
        case: Mapping[str, Any],
        drafted: Json | None,
        no_draft: NoOutput | None = None,
    ) -> Graded:
        """What the grading makes of a reply to a case: of a draft written
        as JSON, or of a reply that was none."""
        reply = self.reply(drafted, no_draft)
        return grade_case(
            case, check_reply(reply, self.request(case)), reply, self.mark(case)
        )

    def graded_rightly(self, set_name: str) -> dict[str, Graded]:
        """Every case of a set, graded for its right reply."""
        return {
            case["id"]: self.graded(case, self.right_draft(case))
            for case in self.of_set(set_name)
        }

    def write(self, cases: list[Json] | None = None) -> None:
        """Write the golden file again, with other cases where a test
        hands some in."""
        lines = self.cases if cases is None else cases
        self.golden.write_text(
            "".join(dump_line(case) for case in lines), encoding="ascii"
        )


def write_reply_world(folder: Path, golden_name: str = FIXTURE_GOLDEN) -> ReplyWorld:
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
    return ReplyWorld(
        folder=folder,
        golden=golden,
        cases=[json.loads(line) for line in written[GOLDEN_FILE].splitlines()],
        documents=documents,
        facts_of={line["association"]: line for line in facts},
    )


# --- A transport that reads the email it is sent ------------------------------------

Changed = Json | httpx2.Response | BaseException


def replies(
    world: ReplyWorld,
    set_name: str,
    changed: Mapping[str, Changed] | None = None,
    used: Json | None = None,
) -> Callable[[httpx2.Request], httpx2.Response]:
    """Answers every request of a run on one set as its email asks: the
    right reply for the case whose user message the request holds, or, for
    a case a test names, the draft, the reply or the error the test gives
    it. `used` is the usage every reply states."""
    by_text = {user_text(world.request(case)): case for case in world.of_set(set_name)}
    swapped = dict(changed or {})

    def reply(request: httpx2.Request) -> httpx2.Response:
        case = by_text[user_text_of(request)]
        given = swapped.get(case["id"])
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, httpx2.Response):
            return given
        answer = world.right_draft(case) if given is None else given
        return message(answer, usage=USAGE if used is None else used)

    return reply


def run_eval(world: ReplyWorld, set_name: str, **options: str) -> Ran:
    """Run `manage.py eval_owner_reply_agent` on the fixture file."""
    arguments = {
        "--dir": str(world.folder),
        "--set": set_name,
        "--max-usd": "3",
        "--golden": str(world.golden),
        **options,
    }
    return manage(
        "eval_owner_reply_agent",
        *(piece for pair in arguments.items() for piece in pair),
    )
