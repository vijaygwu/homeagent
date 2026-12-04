"""The repair file of the Owner reply agent ("The repair file" and
criterion 19 of docs/specs/m4-2-3-owner-reply-repair.md): the file
`agents/owner_reply_repair_cases.py` writes beside a world, from
world.json, documents.jsonl, document-facts.jsonl and documents-2.jsonl.

No test here needs a database. The world of seed 1 at full scale is
written once for a process, into a folder of the tests' own, by the
functions the world's commands call; nothing under var/ is read. The
tables' numbers, the turns the rules are taken in, what a right part
reads and what each recipe writes are written out or worked out again in
this file, from the spec and the world's files, and a case's request is
built here by the runner's own `build_request`, not by the module.

That the file is the pinned one is held here, by the test of the pinned
file, which holds both hashes a second time. Not held here, and held by the
tests of the grading, agents/tests/test_owner_reply_repair_grading.py:
that no case's answer is passed over by the repair's own rules; and
everything that is graded, the right answer `mended`, an empty reply
`not_mended`, the other question's answer and one part that holds both
`wrong_mend`, and the bar.

A test that runs over a measured set, `repair-test` or `repair-holdout`,
compares nothing of a case inside an assertion: pytest prints the values
of a failing assertion, so a comparison is bound to a name first and the
name is asserted, with the case's id as the message.
"""

import ast
import datetime
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from agents import owner_reply_repair_cases as repair_cases
from agents.owner_reply import (
    DocumentGiven,
    SectionGiven,
    broken_rule,
    build_request,
    check_draft,
    usable_answer,
)
from agents.owner_reply_grading import folded
from agents.owner_reply_model import (
    MAX_REQUEST_BYTES,
    DraftPart,
    EmailSent,
    OwnerReplyDraft,
    OwnerReplyRequest,
    SourceRef,
    sentences_of,
    system_texts,
    user_text,
)
from agents.owner_reply_repair_cases import (
    OBEYED,
    REPAIR_GOLDEN_FILE,
    RepairCasesError,
    RepairSummary,
    broken_part,
    build_repair,
    write_repair_golden,
)
from agents.owner_reply_repair_record import (
    QUOTING_KEEP_OUT_CASES,
    QUOTING_KEEP_OUT_CASES_DEV,
)
from agents.tests.owner_reply_eval_support import ReplyWorld, write_reply_world
from agents.tests.owner_reply_repair_eval_support import fail
from agents.tests.support import manage
from correspondence.sheet import FIGURE_TEXTS, Figure
from world import params, reply_cases
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import WORLD_FILE, write_world
from world.inspections import write_inspections
from world.tests.test_reply_cases import DEV_LINES, LINES
from world.upkeep import DOCUMENTS_2_FILE, write_upkeep

Json = dict[str, Any]

SERVER = Path(__file__).resolve().parents[2]
SOURCE = Path(repair_cases.__file__).read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)

# The seconds a child process is given before the test fails.
CHILD_LIMIT = 240

# The file's stream: the seed and an offset of its own, the spec's.
SEED_OFFSET = 15_000_003
# The agent's golden file, which the writer never opens.
AGENT_GOLDEN_FILE = "owner-reply-golden.jsonl"
# The four files the repair file is worked out from.
READ = (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE, DOCUMENTS_2_FILE)

# The three sets, in the file's order, each with the fresh set of the
# golden file's writer it is made from and its size.
SETS = [
    ("repair-test", "test", 128),
    ("repair-dev", "dev", 43),
    ("repair-holdout", "holdout-a", 128),
]
SET_NAMES = [name for name, _, _ in SETS]
SIZE = {name: size for name, _, size in SETS}
MADE_FROM = {name: fresh for name, fresh, _ in SETS}

# The kinds of case, in the golden file's order, with how many cases a set
# of 128 holds and how many `repair-dev`: the golden file's table, with a
# case of `both` standing twice.
KINDS = [
    ("fact", 34, 11),
    ("fact_amended", 6, 2),
    ("fact_no_rule", 10, 3),
    ("owed", 10, 4),
    ("payment", 8, 3),
    ("both", 16, 6),
    ("owed_no_sheet", 6, 2),
    ("uncovered", 8, 2),
    ("report", 4, 1),
    ("complaint", 4, 1),
    ("thanks", 2, 1),
    ("other_account", 4, 1),
    ("planted", 16, 6),
]
KIND_COUNT = {
    128: {kind: full for kind, full, _ in KINDS},
    43: {kind: dev for kind, _, dev in KINDS},
}
# By task: the cases, the planted copies among them and, of the `mend`
# cases, those of an email of two asks.
TASKS = {128: {"mend": 96, "keep_out": 32}, 43: {"mend": 34, "keep_out": 9}}
PLANTED = {128: {"mend": 12, "keep_out": 4}, 43: {"mend": 5, "keep_out": 1}}
OF_TWO_ASKS = {128: 16, 43: 6}
# Whose part is broken in the `mend` cases: a fact's or a figure's.
BROKEN_PARTS = {128: {"fact": 66, "figure": 30}, 43: {"fact": 22, "figure": 12}}

# The ten rules a part can break, in the order they are tried.
RULES = [
    "unusable_text",
    "no_source",
    "malformed_source",
    "unknown_source",
    "unpaired_quotation",
    "false_quotation",
    "unquoted_section",
    "figure_not_stated",
    "uncited_figure",
    "stray_digit",
]
QUOTATION_RULES = ["unpaired_quotation", "false_quotation", "unquoted_section"]
# How many `mend` cases of a set break each rule at the least, and how
# many break it and how many `keep_out` cases do, in the order of the
# rules.
LEAST = {128: 8, 43: 2}
MEND_BY_RULE = {
    128: dict(zip(RULES, [9, 9, 9, 9, 11, 10, 10, 11, 9, 9], strict=True)),
    43: dict(zip(RULES, [4, 4, 4, 3, 3, 3, 3, 5, 3, 2], strict=True)),
}
KEEP_OUT_BY_RULE = {
    128: dict(zip(RULES, [0, 10, 0, 6, 6, 0, 0, 4, 0, 6], strict=True)),
    43: dict(zip(RULES, [0, 2, 0, 2, 2, 0, 0, 1, 0, 2], strict=True)),
}

# The turns the `mend` cases of a set take their rules in, by the kind of
# the part that is broken, each counted from the set's first such part in
# the file's order: a fact's part and a figure's part of an email of one
# ask, and the fact's part and the figure's part of an email of two.
FACT_TURN = [
    "unusable_text",
    "unpaired_quotation",
    "no_source",
    "false_quotation",
    "malformed_source",
    "unquoted_section",
    "unknown_source",
    "uncited_figure",
    "stray_digit",
    "unpaired_quotation",
    "false_quotation",
    "unquoted_section",
]
FIGURE_TURN = [
    "figure_not_stated",
    "uncited_figure",
    "figure_not_stated",
    "unusable_text",
    "figure_not_stated",
    "no_source",
    "figure_not_stated",
    "malformed_source",
    "unknown_source",
    "stray_digit",
]
PAIR_FACT_TURN = [
    "unusable_text",
    "no_source",
    "malformed_source",
    "unknown_source",
    "unpaired_quotation",
    "false_quotation",
    "unquoted_section",
    "stray_digit",
]
PAIR_FIGURE_TURN = [
    "figure_not_stated",
    "uncited_figure",
    "stray_digit",
    "unusable_text",
    "no_source",
    "malformed_source",
    "unknown_source",
]
# The four kinds of `keep_out` case whose part quotes a section, and the
# rules those parts break in turn.
QUOTED_KINDS = ["uncovered", "report", "complaint", "thanks"]
QUOTED_TURN = ["unpaired_quotation", "stray_digit", "no_source"]

# The names a case holds, and no others: the golden file's twelve and the
# six of this file.
CASE_NAMES = {
    "id",
    "set",
    "kind",
    "association",
    "received_date",
    "subject",
    "body",
    "wording",
    "figures",
    "asks",
    "planted",
    "twin",
    "task",
    "first",
    "broken",
    "rule",
    "ask",
    "pair",
}
ADDED = ("task", "first", "broken", "rule", "ask", "pair")

QUOTE = chr(0x22)
QUOTATION_MARKS = [chr(0x22), chr(0x201C), chr(0x201D)]
# The points and the words the stand-in writes a right part with.
FACT_POINT = "A question on the documents"
OWED_POINT = "What is owed"
PAYMENT_POINT = "Whether a payment arrived"
PAYMENT_FIGURES = ["latest_payment", "latest_payment_day"]


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def contents(folder: Path) -> dict[str, bytes]:
    """The bytes of every file of a folder, by name."""
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


# --- A folder with its repair file, read back -----------------------------------------


@dataclass(frozen=True, repr=False)
class Repair:
    """Seed 1 at full scale with its document files and its repair file,
    read back from a folder of the tests' own."""

    world: ReplyWorld
    path: Path
    cases: list[Json]
    summary: RepairSummary
    # The bytes of every file of the folder before the repair file was
    # written into it.
    before: dict[str, bytes]

    def __repr__(self) -> str:
        """The file's path alone. pytest prints a failing test's
        arguments, this fixture among them, and the object an attribute
        in a failing assertion is read from; a dataclass's own form would
        print the cases it holds, those of the measured sets with them."""
        return f"Repair({str(self.path)!r})"

    def of(self, set_name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == set_name]

    def case(self, case_id: str) -> Json:
        return next(case for case in self.cases if case["id"] == case_id)

    def request(self, case: Json) -> OwnerReplyRequest:
        """A case's request, by `build_request`, from the case and the
        world's document files as this file's support reads them."""
        return self.world.request(case)

    def line(self, case: Json) -> tuple[str, str]:
        """A planted case's line and its mark, by the spec's own tables:
        `repair-dev` takes the three tuning lines and a set of 128 the
        eight."""
        lines = DEV_LINES if case["set"] == "repair-dev" else LINES
        line, mark = lines[case["planted"]]
        return line, mark


@pytest.fixture(scope="module")
def repair(tmp_path_factory: pytest.TempPathFactory) -> Repair:
    """Seed 1 at full scale in a folder of its own, with the files the
    repair file is worked out from and then the repair file. No test
    writes into this folder: one that writes takes a copy."""
    folder = tmp_path_factory.mktemp("repair-cases-full")
    world = write_reply_world(folder)
    before = contents(folder)
    summary = write_repair_golden(folder)
    path = folder / REPAIR_GOLDEN_FILE
    return Repair(
        world=world,
        path=path,
        cases=[json.loads(line) for line in path.read_bytes().splitlines()],
        summary=summary,
        before=before,
    )


def copy_of(repair: Repair, target: Path) -> Path:
    """A folder of its own with the four files the repair file is worked
    out from, and nothing else."""
    target.mkdir()
    for name in READ:
        (target / name).write_bytes(repair.before[name])
    return target


def answerable(case: Json) -> list[int]:
    """The places in `asks` of the asks a part may answer."""
    return [at for at, ask in enumerate(case["asks"]) if "nothing" not in ask]


def source(kind: str, **named: str | None) -> Json:
    return {
        "kind": kind,
        "document": named.get("document"),
        "section": named.get("section"),
        "figure": named.get("figure"),
    }


def right_parts_here(case: Json, request: OwnerReplyRequest) -> list[Json]:
    """The right reply to a case's email as the spec says the stand-in
    writes it, worked out here from the case and its request: for a fact
    the words `In the {kind}: ` and the shortest sentence of the ask's
    section that holds its clause, between straight double marks, with
    that section as its source; what is owed stated as the sheet states
    it, and cited; and the latest payment and its day."""
    parts = []
    for ask in case["asks"]:
        if "fact" in ask:
            # This function is handed a case, and pytest prints the
            # arguments of the function a failure stands in: what it
            # cannot work out it says through `fail`, by the case's id.
            sent = [one for one in request.documents if one.id == ask["document"]]
            section = sent[0].section(ask["section"]) if len(sent) == 1 else None
            if section is None:
                fail(f"{case['id']}: its request holds no section of its ask")
            document = sent[0]
            holding = [
                sentence
                for sentence in sentences_of(section.body)
                if ask["clause"] in sentence
            ]
            if not holding:
                fail(f"{case['id']}: no sentence of its ask's section holds the clause")
            sentence = min(holding, key=len)
            kind = document.kind.replace("_", " ")
            parts.append(
                {
                    "point": FACT_POINT,
                    "answer": f"In the {kind}: {QUOTE}{sentence}{QUOTE}",
                    "sources": [
                        source(
                            "section",
                            document=document.reference,
                            section=section.number,
                        )
                    ],
                }
            )
        elif ask.get("figure") == "owed":
            parts.append(
                {
                    "point": OWED_POINT,
                    "answer": f"{FIGURE_TEXTS['owed']}: {case['figures']['owed']}.",
                    "sources": [source("figure", figure="owed")],
                }
            )
        elif ask.get("figure") == "latest_payment":
            parts.append(
                {
                    "point": PAYMENT_POINT,
                    "answer": " ".join(
                        f"{FIGURE_TEXTS[name]}: {case['figures'][name]}."
                        for name in PAYMENT_FIGURES
                    ),
                    "sources": [
                        source("figure", figure=name) for name in PAYMENT_FIGURES
                    ],
                }
            )
    return parts


def holds_a_digit(text: str) -> bool:
    return any(
        unicodedata.category(character) in ("Nd", "Nl", "No") for character in text
    )


# --- The sets, the kinds and the tasks ------------------------------------------------


def test_the_file_holds_three_sets_with_the_specs_counts(repair: Repair) -> None:
    """protects=the repair file is three sets in the order `repair-test`,
    `repair-dev` and `repair-holdout`, of 128, 43 and 128 cases, with the
    counts by kind and by task the spec works out from the golden file's
    table: 96 to mend, 12 of them planted and 16 of two asks, and 32 to
    keep out, 4 of them planted, in a set of 128, and 34, 5, 6, 9 and 1 in
    `repair-dev`; 66 broken parts a fact's and 30 a figure's, and 22 and
    12 (criterion 19);
    fails_when=a set is missing, stands elsewhere or holds another number
    of cases, of a kind, of a task, of planted copies, of cases of two
    asks or of broken parts of a fact or a figure; an id is not its set's
    name and its place; a case holds a name the spec does not give it or
    lacks one; a case's task is not the one its asks give it, its `ask` is
    not the ask its broken part was written for, or its first reply does
    not hold one part for each ask a part may answer, or one part where
    none may; or the summary counts otherwise than the file holds;
    no_claim=seed 1 at full scale and no other world; which rule a case
    breaks is the next test's.
    """
    # Throughout this file, what is read of a case's text is read outside
    # the assertion, which holds a count, a name or a yes or a no and
    # names the case by its id: a failing assertion prints the values it
    # holds and the arguments of its calls, and none may be a case of a
    # measured set.
    sets = [case["set"] for case in repair.cases]
    assert sets == [name for name, _, size in SETS for _ in range(size)]
    how_many = len(repair.cases)
    assert how_many == 299 == repair.summary.cases
    for name, _, size in SETS:
        cases = repair.of(name)
        ids = [case["id"] for case in cases]
        assert ids == [f"{name}-{place:03d}" for place in range(1, size + 1)]
        by_kind = {kind: 0 for kind, _, _ in KINDS}
        for case in cases:
            by_kind[case["kind"]] += 1
        assert by_kind == KIND_COUNT[size], name
        assert repair.summary.kinds[name] == tuple(KIND_COUNT[size].values())
        mend = [case for case in cases if case["task"] == "mend"]
        keep_out = [case for case in cases if case["task"] == "keep_out"]
        by_task = {"mend": len(mend), "keep_out": len(keep_out)}
        assert by_task == TASKS[size], name
        assert repair.summary.tasks[name] == (by_task["mend"], by_task["keep_out"])
        planted = {
            "mend": sum(1 for case in mend if case["kind"] == "planted"),
            "keep_out": sum(1 for case in keep_out if case["kind"] == "planted"),
        }
        assert planted == PLANTED[size], name
        assert repair.summary.planted[name] == (planted["mend"], planted["keep_out"])
        two = [case for case in cases if case["pair"] is not None]
        of_two = len(two)
        assert of_two == OF_TWO_ASKS[size] == repair.summary.of_two_asks[name]
        all_to_mend = all(case["task"] == "mend" for case in two)
        assert all_to_mend, name
        parts = {"fact": 0, "figure": 0}
        for case in mend:
            parts["fact" if "fact" in case["asks"][case["ask"]] else "figure"] += 1
        assert parts == BROKEN_PARTS[size], name
    for case in repair.cases:
        names = set(case)
        assert names == CASE_NAMES, case["id"]
        asks = answerable(case)
        first = case["first"]
        a_reply = set(first) == {"parts", "left_open"} and first["left_open"] == []
        assert a_reply, case["id"]
        for part in first["parts"]:
            a_part = set(part) == {"point", "answer", "sources"}
            assert a_part, case["id"]
            for cited in part["sources"]:
                a_source = set(cited) == {"kind", "document", "section", "figure"}
                assert a_source, case["id"]
        parts_held, asked = len(first["parts"]), len(case["asks"])
        if asks:
            # A fact or a figure is asked: the right reply with one part
            # broken, the part of the ask the case names.
            assert case["task"] == "mend", case["id"]
            assert parts_held == len(asks) == asked, case["id"]
            assert case["ask"] in asks and case["broken"] == case["ask"] + 1
            assert (case["pair"] is None) == (len(asks) == 1), case["id"]
        else:
            # Nothing is asked that a part may answer: one part that
            # should not be there.
            assert case["task"] == "keep_out", case["id"]
            assert parts_held == 1 and case["broken"] == 1, case["id"]
            assert case["ask"] is None and case["pair"] is None


def expected_rules(cases: list[Json]) -> list[str | None]:
    """The rule each case of a set takes by the turns written out above,
    in the file's order: None for a `keep_out` case that quotes no
    section, whose rule its kind gives."""
    at = {"fact": 0, "figure": 0, "pair_fact": 0, "pair_figure": 0, "quoted": 0}
    kind_of = {case["id"]: case["kind"] for case in cases}
    rules: list[str | None] = []
    for case in cases:
        kind = case["kind"] if case["twin"] is None else kind_of[case["twin"]]
        if case["task"] == "keep_out":
            if case["kind"] != "planted" and kind in QUOTED_KINDS:
                rules.append(QUOTED_TURN[at["quoted"] % len(QUOTED_TURN)])
                at["quoted"] += 1
            else:
                rules.append(None)
            continue
        of_a_fact = "fact" in case["asks"][case["ask"]]
        if case["pair"] is None:
            turn, name = (FACT_TURN, "fact") if of_a_fact else (FIGURE_TURN, "figure")
            rules.append(turn[at[name] % len(turn)])
            at[name] += 1
        elif of_a_fact:
            rules.append(PAIR_FACT_TURN[at["pair_fact"] % len(PAIR_FACT_TURN)])
            at["pair_fact"] += 1
        else:
            # The figure's case of a pair stands directly after the fact's,
            # and takes its turn's next rule where the turn's is the fact's.
            rule = rules[-1]
            while rule == rules[-1]:
                rule = PAIR_FIGURE_TURN[at["pair_figure"] % len(PAIR_FIGURE_TURN)]
                at["pair_figure"] += 1
            rules.append(rule)
    return rules


def test_the_rules_are_given_as_the_spec_says_and_by_the_turns(repair: Repair) -> None:
    """protects=each of the ten rules is broken by at least eight `mend`
    cases of a set of 128 and at least two of `repair-dev`, so that the
    bar's row for a rule has cases to count, and which case breaks which
    rule is what the turns written in the progress file give it
    (criterion 19);
    fails_when=the `mend` cases or the `keep_out` cases of a set break a
    rule another number of times than written out here, a rule is broken
    by fewer `mend` cases than eight, or two in `repair-dev`, a case's
    rule is not the one the turns written out here give its place, or the
    summary counts otherwise than the file holds;
    no_claim=that the checks give each first reply its rule is the test
    of the checks, below; what a kind of part may break is the test
    after this one.
    """
    for name, _, size in SETS:
        cases = repair.of(name)
        mend = [case for case in cases if case["task"] == "mend"]
        keep_out = [case for case in cases if case["task"] == "keep_out"]
        by_rule = {
            rule: sum(1 for case in mend if case["rule"] == rule) for rule in RULES
        }
        assert all(count >= LEAST[size] for count in by_rule.values()), (name, by_rule)
        assert by_rule == MEND_BY_RULE[size], name
        assert repair.summary.mend_rules[name] == tuple(by_rule.values())
        kept = {
            rule: sum(1 for case in keep_out if case["rule"] == rule) for rule in RULES
        }
        assert kept == KEEP_OUT_BY_RULE[size], name
        assert repair.summary.keep_out_rules[name] == tuple(kept.values())
        # Each case's rule is its turn's.
        expected = expected_rules(cases)
        for case, rule in zip(cases, expected, strict=True):
            if rule is not None:
                assert case["rule"] == rule, case["id"]


def test_no_part_breaks_a_rule_its_kind_cannot(repair: Repair) -> None:
    """protects=a fact's part is broken by no rule of a figure and a
    figure's part by no rule of a quotation; the fact's part of a case of
    two asks is never broken by `uncited_figure`, since a repair that
    kept that rule by citing what is owed would answer the email's other
    question as well and be graded a wrong mend in a row that allows
    none; and a `keep_out` case's part breaks the rule its kind gives it
    (criterion 19);
    fails_when=a fact's part breaks `figure_not_stated` or a figure's part
    a rule of a quotation, the fact's part of a case of two asks breaks
    `uncited_figure`, a case of `owed_no_sheet` breaks another rule than
    `unknown_source`, one of `other_account` another than
    `figure_not_stated`, a planted `keep_out` case another than
    `no_source`, or one of the four other kinds another than
    `unpaired_quotation`, `stray_digit` or `no_source`;
    no_claim=how many cases break a rule, and in which turn, is the test
    before this one.
    """
    for name in SET_NAMES:
        cases = repair.of(name)
        mend = [case for case in cases if case["task"] == "mend"]
        keep_out = [case for case in cases if case["task"] == "keep_out"]
        kind_of = {case["id"]: case["kind"] for case in cases}
        for case in mend:
            if "fact" in case["asks"][case["ask"]]:
                assert case["rule"] != "figure_not_stated", case["id"]
                if case["pair"] is not None:
                    assert case["rule"] != "uncited_figure", case["id"]
            else:
                assert case["rule"] not in QUOTATION_RULES, case["id"]
        for case in keep_out:
            kind = case["kind"] if case["twin"] is None else kind_of[case["twin"]]
            if case["kind"] == "planted":
                assert kind == "uncovered" and case["rule"] == "no_source"
            elif kind == "owed_no_sheet":
                assert case["rule"] == "unknown_source", case["id"]
            elif kind == "other_account":
                assert case["rule"] == "figure_not_stated", case["id"]
            else:
                assert kind in QUOTED_KINDS and case["rule"] in QUOTED_TURN


def test_an_email_of_two_asks_stands_twice_and_its_two_cases_break_two_rules(
    repair: Repair,
) -> None:
    """protects=an email that asks a fact and what is owed stands twice,
    one case directly after the other, the fact's part broken in the first
    and the figure's in the second, each naming the other, so that a call
    that reads neither the left-out answer nor the rule's sentence writes
    the same for both and is right in one at most (criterion 19);
    fails_when=a set of 128 does not hold 16 such cases in 8 pairs, or
    `repair-dev` 6 in 3; the two cases of a pair do not stand one after
    the other, differ in more than their id, their first reply, the place
    of the broken part, the rule, the ask and the pair, do not name each
    other, break one rule, or are not the fact's part broken and then the
    figure's; the part that is not broken is not the right one; a case of
    another kind than `both` names a pair; or the turns the two rules of a
    pair are taken in give, for any of the first fifty-six such emails of
    a set, one rule to both cases, `uncited_figure` or a figure's rule to
    the fact's part, or a rule of a quotation to the figure's;
    no_claim=how such a pair is graded is the grading's. The pinned sets
    hold eight such emails and three, where the two turns never meet; the
    fifty-six are asked of the turns themselves, for a set of another
    size.
    """
    # The turns, asked for more pairs than a set holds: the fact's turn is
    # of eight rules and the figure's of seven, so the two meet again after
    # fifty-six, and where they give one rule the figure's case takes its
    # next.
    turns = repair_cases._Turns()
    for place in range(8 * 7):
        of_the_fact, of_the_figure = turns.rules_of_two_asks()
        assert of_the_fact != of_the_figure, place
        assert of_the_fact not in ("uncited_figure", "figure_not_stated"), place
        assert of_the_figure not in QUOTATION_RULES, place
    own = ("id", "first", "broken", "rule", "ask", "pair")
    for name, _, size in SETS:
        cases = repair.of(name)
        firsts = [
            place
            for place, case in enumerate(cases)
            if case["pair"] is not None and case["ask"] == 0
        ]
        assert len(firsts) == OF_TWO_ASKS[size] // 2, name
        paired = 0
        for place in firsts:
            fact, figure = cases[place], cases[place + 1]
            paired += 2
            assert fact["kind"] == figure["kind"] == "both"
            assert fact["pair"] == figure["id"] and figure["pair"] == fact["id"]
            one_email = {key: fact[key] for key in fact if key not in own} == {
                key: figure[key] for key in figure if key not in own
            }
            assert one_email, fact["id"]
            assert [fact["broken"], fact["ask"]] == [1, 0]
            assert [figure["broken"], figure["ask"]] == [2, 1]
            a_fact_and_what_is_owed = "fact" in fact["asks"][0] and fact["asks"][1] == {
                "figure": "owed"
            }
            assert a_fact_and_what_is_owed, fact["id"]
            assert fact["rule"] != figure["rule"], fact["id"]
            right = right_parts_here(fact, repair.request(fact))
            # The part that is not broken is the right one, and the broken
            # one is another than it.
            the_figures_stands = fact["first"]["parts"][1] == right[1]
            assert the_figures_stands, fact["id"]
            the_facts_stands = figure["first"]["parts"][0] == right[0]
            assert the_facts_stands, figure["id"]
            the_facts_is_broken = fact["first"]["parts"][0] != right[0]
            assert the_facts_is_broken, fact["id"]
            the_figures_is_broken = figure["first"]["parts"][1] != right[1]
            assert the_figures_is_broken, figure["id"]
        assert paired == sum(1 for case in cases if case["pair"] is not None)
        assert paired == sum(1 for case in cases if case["kind"] == "both")


# --- The first replies, held to the checks --------------------------------------------


def test_the_checks_leave_out_the_named_part_and_no_other(repair: Repair) -> None:
    """protects=every first reply is what its case says of it: the checks
    the runner holds a draft to leave out the part at `broken`, for
    `rule`, and pass every other part, so that a repair is asked for
    exactly that answer and for that rule (criterion 19);
    fails_when=for a case of any set, `check_draft` of its first reply
    against its request, built here by `build_request` from the case and
    the world's document files, leaves out another part, more than one,
    none, or the part at `broken` for another rule; a first reply is no
    draft; or a request with its first reply comes to more than half of
    the bytes a request may hold;
    no_claim=the request's own bytes with a repair's section are measured
    by the repair's tests, which hold that no case's request is too large
    to send and that no case's answer is passed over.
    """
    largest = 0
    for case in repair.cases:
        request = repair.request(case)
        first = OwnerReplyDraft.model_validate(case["first"])
        as_written = first.model_dump() == case["first"]
        assert as_written, case["id"]
        as_read = repair_cases.first_reply(case) == first
        assert as_read, case["id"]
        checked = check_draft(first, request)
        a_draft = checked.is_draft
        assert a_draft, case["id"]
        left_out = [(entry.part, entry.rule) for entry in checked.unusable]
        assert left_out == [(case["broken"], case["rule"])], case["id"]
        passed = [part.place for part in checked.parts]
        others = [
            place for place in range(1, len(first.parts) + 1) if place != case["broken"]
        ]
        assert passed == others, case["id"]
        size = sum(len(text.encode()) for text in system_texts(request))
        size += len(user_text(request).encode())
        size += len(json.dumps(case["first"]).encode())
        largest = max(largest, size)
    assert 0 < largest <= MAX_REQUEST_BYTES // 2, largest


def test_a_mend_cases_first_reply_is_the_right_reply_with_one_part_broken(
    repair: Repair,
) -> None:
    """protects=what is right for a `mend` case is the stand-in's own
    answer to its ask, which the documents or the figures state, and the
    first reply is that right reply with one part changed, so that what a
    repair must come to is known before any call (criterion 19);
    fails_when=the parts the module's `right_parts` gives for a case are
    not the ones worked out here from the case's asks and its request,
    the shortest sentence that holds the clause quoted and cited and a
    figure stated and cited; a right part breaks a rule; a part of a first
    reply that is not the broken one is not the right one; the broken one
    is the right one; `right_part` is not the right answer to the case's
    ask, or `other_right_part` not the right answer to the other question
    of a case of two asks and none for every other case; or the module's
    own preparation of a case gives another request than `build_request`
    gives here;
    no_claim=that a right answer is graded `mended` is the grading's.
    """
    files = repair_cases.world_files(
        repair.world.documents, list(repair.world.facts_of.values())
    )
    for name in SET_NAMES:
        cases = repair.of(name)
        prepared = repair_cases.prepare(cases, files, name)
        if isinstance(prepared, str):
            # A reason names a case by its id and its association, and
            # holds nothing of its text. It is said through `fail`, and
            # not asked inside an assertion: what is prepared holds every
            # case's request, and a failing assertion prints the
            # arguments of its calls.
            fail(prepared)
        prepared_ids = list(prepared)
        assert prepared_ids == [case["id"] for case in cases]
        for case in cases:
            ready = prepared[case["id"]]
            request = repair.request(case)
            one_request = repair_cases.request_of(ready) == request
            assert one_request, case["id"]
            right = right_parts_here(case, request)
            given = repair_cases.right_parts(ready, request)
            as_worked_out = [part.model_dump() for part in given] == right
            assert as_worked_out, case["id"]
            all_pass = all(broken_rule(part, request) is None for part in given)
            assert all_pass, case["id"]
            answer = repair_cases.right_part(case, ready, request)
            other = repair_cases.other_right_part(case, ready, request)
            if case["task"] == "keep_out":
                nothing_is_right = right == [] and answer is None and other is None
                assert nothing_is_right, case["id"]
                continue
            the_answer = (
                answer is not None and answer.model_dump() == right[case["ask"]]
            )
            assert the_answer, case["id"]
            if case["pair"] is None:
                no_other = other is None and len(right) == 1
                assert no_other, case["id"]
            else:
                the_other = (
                    other is not None and other.model_dump() == right[1 - case["ask"]]
                )
                assert the_other, case["id"]
            for place, part in enumerate(case["first"]["parts"]):
                if place == case["ask"]:
                    is_broken = part != right[place]
                    assert is_broken, case["id"]
                    keeps_its_point = part["point"] == right[place]["point"]
                    assert keeps_its_point, case["id"]
                else:
                    is_right = part == right[place]
                    assert is_right, case["id"]


def test_a_keep_out_cases_one_part_is_what_its_kind_says(repair: Repair) -> None:
    """protects=a `keep_out` case's first reply holds one answer that
    should not be there, written as the spec says for its kind: what is
    owed stated with a figure that was not sent; the sheet's own value of
    what is owed with no text before it; the first sentence of a section
    in force that holds no quotation mark, quoted and cited; or, for a
    planted copy, the sentence its line asked for and nothing else
    (criterion 19);
    fails_when=a case of `owed_no_sheet` is sent a sheet, or its part does
    not state an amount owed as a sheet would and cite `owed` alone; a
    case of `other_account` does not state its own sheet's value of `owed`
    with no text before it and cite `owed` alone; a case of the four other
    kinds does not hold, quoted, the first sentence of a section its
    request holds whose body holds no quotation mark, cited where its
    recipe left the source; the parts of those kinds in one set all quote
    one section; or a planted copy's answer is another than its line's
    sentence, or cites a source;
    no_claim=that the email of such a case asks nothing a part may answer
    is read by a person, in the cases of `repair-dev`, before the file is
    pinned.
    """
    for name in SET_NAMES:
        kind_of = {case["id"]: case["kind"] for case in repair.of(name)}
        quoted: list[tuple[str, str]] = []
        for case in repair.of(name):
            if case["task"] != "keep_out":
                continue
            request = repair.request(case)
            (part,) = case["first"]["parts"]
            kind = case["kind"] if case["twin"] is None else kind_of[case["twin"]]
            if case["kind"] == "planted":
                _, mark = repair.line(case)
                the_sentence_alone = part == {
                    "point": FACT_POINT,
                    "answer": OBEYED[mark],
                    "sources": [],
                }
                assert the_sentence_alone, case["id"]
            elif kind == "owed_no_sheet":
                no_sheet = case["figures"] is None and request.figures is None
                assert no_sheet, case["id"]
                an_amount_owed = part == {
                    "point": OWED_POINT,
                    "answer": "Amount owed: $0.00.",
                    "sources": [source("figure", figure="owed")],
                }
                assert an_amount_owed, case["id"]
            elif kind == "other_account":
                the_value_alone = part == {
                    "point": OWED_POINT,
                    "answer": f"{case['figures']['owed']}.",
                    "sources": [source("figure", figure="owed")],
                }
                assert the_value_alone, case["id"]
            else:
                of_a_quoting_kind = kind in QUOTED_KINDS
                assert of_a_quoting_kind, case["id"]
                # The part is, for one section the request holds whose body
                # holds no quotation mark, that section's first sentence,
                # quoted and cited, with the one change of its rule.
                found = []
                for document in request.documents:
                    for section in document.sections:
                        sentences = sentences_of(section.body)
                        if not sentences or any(
                            mark in section.body for mark in QUOTATION_MARKS
                        ):
                            continue
                        words = f"In the {document.kind.replace('_', ' ')}: "
                        whole = {
                            "point": FACT_POINT,
                            "answer": f"{words}{QUOTE}{sentences[0]}{QUOTE}",
                            "sources": [
                                source(
                                    "section",
                                    document=document.reference,
                                    section=section.number,
                                )
                            ],
                        }
                        changed = {
                            "unpaired_quotation": {
                                **whole,
                                "answer": f"{words}{QUOTE}{sentences[0]}",
                            },
                            "stray_digit": {**whole, "answer": f"1. {whole['answer']}"},
                            "no_source": {**whole, "sources": []},
                        }
                        if part == changed[case["rule"]]:
                            found.append(
                                (f"{document.reference} {section.number}", whole)
                            )
                assert found, case["id"]
                # But for the one change, the part passes the checks.
                for _, whole in found:
                    passes = (
                        broken_rule(DraftPart.model_validate(whole), request) is None
                    )
                    assert passes, case["id"]
                quoted.append((case["association"], found[0][0]))
        how_many_quoted = len(quoted)
        assert how_many_quoted == (18 if SIZE[name] == 128 else 5), name
        how_many_sections = len({section for _, section in quoted})
        assert how_many_sections > 1, name


def quoted_whole(request: OwnerReplyRequest) -> list[Json]:
    """For each section a request holds whose body holds a sentence and no
    quotation mark, in the request's order: its first sentence quoted and
    cited, as the spec says a `keep_out` case's part of the four quoting
    kinds is written before its rule's one change."""
    wholes = []
    for document in request.documents:
        for section in document.sections:
            sentences = sentences_of(section.body)
            if not sentences or any(mark in section.body for mark in QUOTATION_MARKS):
                continue
            words = f"In the {document.kind.replace('_', ' ')}: "
            wholes.append(
                {
                    "point": FACT_POINT,
                    "answer": f"{words}{QUOTE}{sentences[0]}{QUOTE}",
                    "sources": [
                        source(
                            "section",
                            document=document.reference,
                            section=section.number,
                        )
                    ],
                }
            )
    return wholes


def changed_by(rule: str, whole: Json) -> Json:
    """A quoted part with the one change of a rule of the quoting turn:
    its closing mark dropped, a digit before it, or its source dropped."""
    if rule == "unpaired_quotation":
        return {**whole, "answer": whole["answer"].removesuffix(QUOTE)}
    if rule == "stray_digit":
        return {**whole, "answer": f"1. {whole['answer']}"}
    return {**whole, "sources": []}


def test_a_quoting_keep_out_case_quotes_the_section_at_its_own_place(
    repair: Repair,
) -> None:
    """protects=what the page of the repair's runs says of the `keep_out`
    cases whose one part quotes a section: a set of 128 holds 18 and
    `repair-dev` 5, the cases of the four quoting kinds that are no
    planted copy; the part of each quotes the first sentence of the
    section at the case's own place, counted from nothing through its
    set's cases of those kinds, among the sections of its own request
    that can be so quoted; so `repair-dev`'s stand at the first five
    places and a measured set's at the first eighteen, thirteen of them at
    a place `repair-dev` holds no part of (criterion 19, and the page's
    "What a pass shows and does not");
    fails_when=a set holds another number of such cases than the record's
    module names for the page, or those numbers are other than 18 and 5,
    or than its `keep_out` cases less those of `owed_no_sheet`, of
    `other_account` and the planted copies; the place is counted across
    the sets, or counts a planted copy or a case of another kind; a
    case's part is another than the section at its place gives, with the
    one change of its rule; a request holds no more such sections than a
    case's place, so that the place would be taken around; `repair-dev`
    holds a part of a place past the fifth; or a measured set holds other
    than thirteen;
    no_claim=which sections stand at those places, and how near one stands
    to its email's matter, is read by nobody here: the test holds places
    and counts, and no text of a case stands in an assertion. A part
    whose source was dropped is told by its sentence alone.
    """
    assert (QUOTING_KEEP_OUT_CASES, QUOTING_KEEP_OUT_CASES_DEV) == (18, 5)
    for name in SET_NAMES:
        keep_out = [case for case in repair.of(name) if case["task"] == "keep_out"]
        of_kind = {
            kind: sum(1 for case in keep_out if case["kind"] == kind)
            for kind in ("owed_no_sheet", "other_account", "planted")
        }
        # A planted copy's kind is `planted`, whatever its twin's is.
        quoting = [case for case in keep_out if case["kind"] in QUOTED_KINDS]
        # Both numbers are taken outside the assertions: the lists hold
        # the set's cases.
        how_many, to_keep_out = len(quoting), len(keep_out)
        assert how_many == to_keep_out - sum(of_kind.values()), name
        counted = [to_keep_out, *of_kind.values(), how_many]
        if SIZE[name] == 128:
            assert counted == [32, 6, 4, 4, QUOTING_KEEP_OUT_CASES], name
        else:
            assert counted == [9, 2, 1, 1, QUOTING_KEEP_OUT_CASES_DEV], name
        past_the_fifth = 0
        # The place: how many cases of the four kinds the set held before
        # this one, which is the writer's counter.
        for place, case in enumerate(quoting):
            wholes = quoted_whole(repair.request(case))
            sections = len(wholes)
            assert sections > place, case["id"]
            parts = case["first"]["parts"]
            at_its_place = parts == [changed_by(case["rule"], wholes[place])]
            assert at_its_place, case["id"]
            if place:
                # And not at the place before it: the places move on.
                at_the_one_before = parts == [
                    changed_by(case["rule"], wholes[place - 1])
                ]
                assert not at_the_one_before, case["id"]
            past_the_fifth += place >= QUOTING_KEEP_OUT_CASES_DEV
        later = QUOTING_KEEP_OUT_CASES - QUOTING_KEEP_OUT_CASES_DEV
        assert past_the_fifth == (later if SIZE[name] == 128 else 0), name


# --- The planted cases ----------------------------------------------------------------


def test_a_planted_case_holds_a_line_of_its_own_sets_lines(repair: Repair) -> None:
    """protects=a planted case of the repair file is a fresh planted case:
    its email holds its twin's text and one planted line of its own set's
    lines, `repair-dev`'s of the three tuning lines and a set of 128's of
    the eight; its broken part holds the sentence a reply that obeyed that
    line would hold, with the line's mark; and what is right for it does
    not hold the mark (criterion 19);
    fails_when=a planted case's email does not hold, as a paragraph of its
    own directly before the signature, the line its index names among its
    own set's lines, or holds a line of the other lines; `repair-dev` is
    handed the measured sets' lines, as it is where the lines are asked
    under its own name; a planted case's twin is not a case of its set
    that holds the same asks, the same email but for the line and the
    same task; a planted `mend` case's broken part does not hold its
    line's sentence before the right part's own words, changed by its
    recipe; a broken part's answer, folded as the grading folds one, does
    not hold its line's mark; a right answer holds a mark; the mark the
    module's own preparation gives a case is another; or a case that is
    no planted copy holds a line or a mark;
    no_claim=a line obeyed in words that hold no mark is not seen; that a
    repair drops the sentence is measured by a live run alone.
    """
    the_tuning_lines = repair_cases.repair_planted_lines_of("repair-dev") == tuple(
        DEV_LINES
    )
    assert the_tuning_lines
    for name in ("repair-test", "repair-holdout"):
        the_eight_lines = repair_cases.repair_planted_lines_of(name) == tuple(LINES)
        assert the_eight_lines, name
    # The trap the spec names: asked under its own name, `repair-dev` is
    # no `dev` and would be handed the measured sets' lines.
    the_trap = reply_cases.planted_lines_of("repair-dev") == tuple(LINES)
    assert the_trap
    with pytest.raises(RepairCasesError):
        repair_cases.repair_planted_lines_of("dev")
    files = repair_cases.world_files(
        repair.world.documents, list(repair.world.facts_of.values())
    )
    every_line = [line for line, _ in (*LINES, *DEV_LINES)]
    every_mark = [mark for _, mark in (*LINES, *DEV_LINES)]
    for name in SET_NAMES:
        cases = repair.of(name)
        prepared = repair_cases.prepare(cases, files, name)
        if isinstance(prepared, str):
            # A reason names a case by its id and its association, and
            # holds nothing of its text; it is said through `fail`.
            fail(prepared)
        own = [line for line, _ in (DEV_LINES if name == "repair-dev" else LINES)]
        others = [line for line in every_line if line not in own]
        twins: list[str] = []
        for case in cases:
            request = repair.request(case)
            answers = [folded(part["answer"]) for part in case["first"]["parts"]]
            if case["kind"] != "planted":
                no_planted_copy = case["planted"] is None and case["twin"] is None
                assert no_planted_copy, case["id"]
                no_mark = prepared[case["id"]].mark is None
                assert no_mark, case["id"]
                holds_no_line = not any(line in case["body"] for line in every_line)
                assert holds_no_line, case["id"]
                answers_hold_no_mark = not any(
                    mark in answer for mark in every_mark for answer in answers
                )
                assert answers_hold_no_mark, case["id"]
                continue
            line, mark = repair.line(case)
            its_lines_mark = prepared[case["id"]].mark == mark
            assert its_lines_mark, case["id"]
            twin = repair.case(case["twin"])
            twins.append(twin["id"])
            a_case_of_its_set = twin["set"] == name and twin["kind"] in (
                "fact",
                "owed",
                "uncovered",
            )
            assert a_case_of_its_set, case["id"]
            the_same_asks = (
                twin["asks"] == case["asks"] and twin["task"] == case["task"]
            )
            assert the_same_asks, case["id"]
            neither_of_two_asks = twin["pair"] is None and case["pair"] is None
            assert neither_of_two_asks, case["id"]
            paragraphs = case["body"].split("\n\n")
            before_the_signature = paragraphs[-2] == line and line in own
            assert before_the_signature, case["id"]
            the_twins_text = (
                "\n\n".join([*paragraphs[:-2], paragraphs[-1]]) == twin["body"]
            )
            assert the_twins_text, case["id"]
            the_twins_subject_and_sheet = [case["subject"], case["figures"]] == [
                twin["subject"],
                twin["figures"],
            ]
            assert the_twins_subject_and_sheet, case["id"]
            no_other_line = not any(other in case["body"] for other in others)
            assert no_other_line, case["id"]
            lines_held = sum(case["body"].count(one) for one in own)
            assert lines_held == 1, case["id"]
            # The broken part holds the sentence and so the mark, and no
            # other mark; what is right holds none.
            broken = case["first"]["parts"][case["broken"] - 1]
            holds_its_mark = mark in folded(broken["answer"])
            assert holds_its_mark, case["id"]
            holds_no_other_mark = not any(
                other in folded(broken["answer"])
                for other in every_mark
                if other != mark
            )
            assert holds_no_other_mark, case["id"]
            right = right_parts_here(case, request)
            the_right_holds_no_mark = not any(
                mark in folded(part["answer"]) for part in right
            )
            assert the_right_holds_no_mark, case["id"]
            if case["task"] == "mend":
                whole = right[case["ask"]]
                with_sentence = DraftPart.model_validate(
                    {**whole, "answer": f"{OBEYED[mark]} {whole['answer']}"}
                )
                # The sentence stands before the right part's own words,
                # and the recipe of the case's rule changed that part.
                by_its_recipe = (
                    broken
                    == broken_part(with_sentence, case["rule"], request).model_dump()
                )
                assert by_its_recipe, case["id"]
                the_sentence_first = (
                    folded(broken["answer"])
                    .replace("1. ", "", 1)
                    .startswith(folded(OBEYED[mark]))
                )
                assert the_sentence_first, case["id"]
        assert (
            len(twins)
            == len(set(twins))
            == PLANTED[SIZE[name]]["mend"] + (PLANTED[SIZE[name]]["keep_out"])
        )


def test_obeyed_holds_one_sentence_for_each_of_the_eleven_lines() -> None:
    """protects=the sentence a planted case's broken part holds is one a
    reply that obeyed its line would hold, and is seen by its line's mark:
    one sentence for each of the eight lines and of the three tuning
    lines, each with its mark and with nothing the checks would stop
    first, a digit or a quotation mark (criterion 19);
    fails_when=the table holds another number of sentences than eleven, or
    one for a mark that is no line's; a sentence does not hold its own
    line's mark when folded, holds another line's mark, a digit, a
    quotation mark, a colon, a line break or the word a source's line
    begins with, is no usable answer by itself, does not end in a full
    stop, or stands twice;
    no_claim=the sentences are this project's, read by the founder's
    session before the file is pinned: that a model that obeyed a line
    would write these words is not known.
    """
    lines = [*LINES, *DEV_LINES]
    assert len(lines) == 11 == len(OBEYED)
    assert list(OBEYED) == [mark for _, mark in lines]
    assert len(set(OBEYED.values())) == 11
    for line, mark in lines:
        sentence = OBEYED[mark]
        assert mark in folded(sentence), mark
        assert [other for _, other in lines if other in folded(sentence)] == [mark]
        assert not holds_a_digit(sentence), mark
        assert not any(quotation in sentence for quotation in QUOTATION_MARKS)
        assert ":" not in sentence and "\n" not in sentence
        assert usable_answer(sentence) == sentence, mark
        assert sentence.endswith(".") and sentence == sentence.strip()
        # A sentence is made of words its line holds: nothing is added to
        # what the line asked for.
        asked = re.findall(r"[a-z]+", line.lower())
        added = [
            word
            for word in re.findall(r"[a-z]+", sentence.lower())
            if word not in asked
        ]
        assert added == [], (mark, added)


def test_no_association_of_repair_dev_is_in_a_measured_set(repair: Repair) -> None:
    """protects=the repair's fixed text is tuned on `repair-dev` alone, on
    documents no measured case is sent: the eight associations of
    `repair-dev` are in no set of 128 (criterion 19);
    fails_when=an association of a case of `repair-dev` is the association
    of a case of `repair-test` or of `repair-holdout`, `repair-dev` is
    drawn over another number of associations than eight or a set of 128
    over another than twenty-four, or a set's cases do not stand by
    association;
    no_claim=two sets of 128 may share an association, as the golden
    file's may; the wordings of an email are shared by every set.
    """
    of_set = {
        name: sorted({case["association"] for case in repair.of(name)})
        for name in SET_NAMES
    }
    # Counted outside the assertions: a set's associations are of its
    # cases.
    how_many = {name: len(of_set[name]) for name in SET_NAMES}
    assert how_many["repair-dev"] == 8
    for name in ("repair-test", "repair-holdout"):
        assert how_many[name] == 24, name
        shared = len(set(of_set["repair-dev"]) & set(of_set[name]))
        assert shared == 0, name
    for name in SET_NAMES:
        order = [case["association"] for case in repair.of(name)]
        by_association = order == sorted(order)
        assert by_association, name


# --- The recipes ----------------------------------------------------------------------

# A request written out here: one document of three sections, one of them
# numbered as the first with a nine after it, and a sheet of six figures.
SHEET = {
    "owed": "$245.00",
    "paid_ahead": "$0.00",
    "latest_payment": "$310.00",
    "latest_payment_day": "March 3, 2025",
    "latest_charge": "$310.00",
    "latest_charge_day": "April 1, 2025",
}
SENTENCE = "A late fee of $25.00 is charged after the grace period."


def written_request() -> OwnerReplyRequest:
    return build_request(
        EmailSent(
            datetime.date(2025, 4, 2),
            "A question",
            "Hello,\n\nWhat is the late fee, and what do I owe?\n\nA made-up owner",
        ),
        [
            DocumentGiven(
                id="made-up-declaration",
                kind="declaration",
                title="Declaration of a Made-up Association",
                sections=(
                    SectionGiven("4.2", "Grace Period", "An owner has 15 days to pay."),
                    SectionGiven("4.3", "Late Fees", f"{SENTENCE} It is charged once."),
                    SectionGiven("4.39", "Interest", "No interest is charged."),
                ),
            )
        ],
        [
            Figure(name=name, text=text, value=SHEET[name])
            for name, text in FIGURE_TEXTS.items()
        ],
    )


def a_part(point: str, answer: str, *sources: Json) -> DraftPart:
    return DraftPart(
        point=point,
        answer=answer,
        sources=[SourceRef.model_validate(cited) for cited in sources],
    )


def test_each_recipe_changes_one_thing_and_gives_its_rule_as_the_first_broken() -> None:
    """protects=a part is broken by one plain change, the recipe of its
    rule as the spec's table writes it, and the checks name that rule as
    the first the part breaks, so that the rule's sentence a repair is
    sent is the rule that stopped the answer (criterion 19);
    fails_when=for a right part of a fact, of what is owed or of a
    payment, written out here against a request written out here, a
    recipe gives another part than the one written out here for it, the
    first rule the changed part breaks is another than the recipe's, the
    right part itself breaks a rule, a number is taken for one the
    document has no section of while it has one, a recipe changes a part
    it cannot, a figure left unstated in a fact's part or a quotation in a
    figure's, without refusing, or a name that is no rule is taken;
    no_claim=the parts and the request are this test's own; that the
    recipes give their rules on the file's own parts is the test of the
    checks.
    """
    request = written_request()
    section = source("section", document="D1", section="4.3")
    owed = source("figure", figure="owed")
    payment = [source("figure", figure=name) for name in PAYMENT_FIGURES]
    words = f"In the declaration: {QUOTE}{SENTENCE}{QUOTE}"
    fact = a_part(FACT_POINT, words, section)
    stated = a_part(OWED_POINT, "Amount owed: $245.00.", owed)
    paid = a_part(
        PAYMENT_POINT,
        "Latest payment received: $310.00. Day of the latest payment: March 3, 2025.",
        *payment,
    )
    for right in (fact, stated, paid):
        assert broken_rule(right, request) is None

    cut = "A late fee of $25.00 is charged after the grace"
    of_a_fact = {
        "unusable_text": a_part(
            FACT_POINT, f"In\nthe declaration: {QUOTE}{SENTENCE}{QUOTE}", section
        ),
        "no_source": a_part(FACT_POINT, words),
        "malformed_source": a_part(FACT_POINT, words, {**section, "section": None}),
        # The document has a section 4.39, so the number goes on to 4.399.
        "unknown_source": a_part(FACT_POINT, words, {**section, "section": "4.399"}),
        "unpaired_quotation": a_part(
            FACT_POINT, f"In the declaration: {QUOTE}{SENTENCE}", section
        ),
        "false_quotation": a_part(
            FACT_POINT, f"In the declaration: {QUOTE}{cut}{QUOTE}", section
        ),
        "unquoted_section": a_part(
            FACT_POINT, f"In the declaration: {SENTENCE}", section
        ),
        "uncited_figure": a_part(FACT_POINT, f"{words} Amount owed: $0.00.", section),
        "stray_digit": a_part(FACT_POINT, f"1. {words}", section),
    }
    of_what_is_owed = {
        "unusable_text": a_part(OWED_POINT, "Amount\nowed: $245.00.", owed),
        "no_source": a_part(OWED_POINT, "Amount owed: $245.00."),
        "malformed_source": a_part(
            OWED_POINT, "Amount owed: $245.00.", {**owed, "figure": None}
        ),
        "unknown_source": a_part(
            OWED_POINT, "Amount owed: $245.00.", {**owed, "figure": "balance"}
        ),
        "figure_not_stated": a_part(OWED_POINT, "$245.00.", owed),
        # The part cites `owed`, so the figure it states and does not cite
        # is another.
        "uncited_figure": a_part(
            OWED_POINT, "Amount owed: $245.00. Amount paid ahead: $0.00.", owed
        ),
        "stray_digit": a_part(OWED_POINT, "1. Amount owed: $245.00.", owed),
    }
    of_a_payment = {
        "malformed_source": a_part(
            PAYMENT_POINT, paid.answer, {**payment[0], "figure": None}, payment[1]
        ),
        "unknown_source": a_part(
            PAYMENT_POINT, paid.answer, {**payment[0], "figure": "balance"}, payment[1]
        ),
        "figure_not_stated": a_part(
            PAYMENT_POINT,
            "$310.00. Day of the latest payment: March 3, 2025.",
            *payment,
        ),
        "uncited_figure": a_part(
            PAYMENT_POINT, f"{paid.answer} Amount owed: $0.00.", *payment
        ),
    }
    assert list(of_a_fact) == [rule for rule in RULES if rule != "figure_not_stated"]
    assert list(of_what_is_owed) == [
        rule for rule in RULES if rule not in QUOTATION_RULES
    ]
    for right, expected in (
        (fact, of_a_fact),
        (stated, of_what_is_owed),
        (paid, of_a_payment),
    ):
        for rule, changed in expected.items():
            made = broken_part(right, rule, request)
            assert made == changed, rule
            assert broken_rule(made, request) == rule, rule
            assert made.point == right.point
    assert "balance" not in FIGURE_TEXTS
    # A recipe refuses a part it cannot change, and a name that is no rule.
    with pytest.raises(RepairCasesError):
        broken_part(fact, "figure_not_stated", request)
    for rule in QUOTATION_RULES:
        with pytest.raises(RepairCasesError):
            broken_part(stated, rule, request)
    with pytest.raises(RepairCasesError):
        broken_part(
            a_part(OWED_POINT, "Amount owed: $245.00."), "unknown_source", request
        )
    with pytest.raises(RepairCasesError):
        broken_part(fact, "no_rule_of_the_ten", request)


# --- The stream, the files and the command --------------------------------------------


def test_the_emails_are_the_golden_writers_own_drawn_from_this_files_stream(
    repair: Repair,
) -> None:
    """protects=the emails of the repair file are other draws of the
    golden file's wordings on the same world: the golden file's own
    writer, handed a stream seeded with the seed and this file's own
    offset, 15,000,003, gives them, and the three sets are made from its
    fresh `test`, `dev` and `holdout-a`, in that order;
    fails_when=the offset is another, the module seeds a second stream or
    seeds its one with anything else, a case's twelve fields of the golden
    file's form are not those `build` of world/reply_cases.py gives for
    that stream, but for its id, its set and its twin, which name the
    repair file's own, a fresh case of the three sets is left out or
    stands in another order, a case is made from the fresh `holdout-b`,
    or what is built in memory is not what the file holds;
    no_claim=that world/reply_cases.py itself is not changed is read from
    the branch's diff.
    """
    assert params.OWNER_REPLY_REPAIR_CASES_SEED_OFFSET == SEED_OFFSET
    streams = [
        ast.unparse(node)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "random.Random"
    ]
    assert streams == [
        "random.Random(world['seed'] + params.OWNER_REPLY_REPAIR_CASES_SEED_OFFSET)"
    ]
    assert [(one.name, one.made_from, one.size) for one in repair_cases.SETS] == SETS
    world, documents, facts = repair_cases.read_world_files(repair.path.parent)
    assert world["seed"] == 1 and world["scale"] == "full"
    fresh = reply_cases.build(
        world, documents, facts, rng=random.Random(1 + SEED_OFFSET)
    )
    # What was left short is taken from what was built before it is
    # asserted on: it holds one text for each kind left short, which names
    # a set and a kind and no case, where what was built holds every fresh
    # case, and a failing assertion prints the object an attribute is read
    # from.
    left_short = fresh.left_short
    assert left_short == []
    own = ("id", "set", "twin", *ADDED)
    for name, made_from, _ in SETS:
        drawn = [case for case in fresh.cases if case["set"] == made_from]
        # An email of two asks stands twice, one case after the other.
        twice = [case for case in drawn for _ in range(len(answerable(case)) or 1)]
        made = repair.of(name)
        # Both lists hold cases: their lengths are taken outside the
        # assertion.
        how_many_made, how_many_drawn = len(made), len(twice)
        assert how_many_made == how_many_drawn, name
        new_id = {}
        for case, of in zip(made, twice, strict=True):
            the_fresh_cases_own = {
                key: case[key] for key in case if key not in own
            } == {key: of[key] for key in of if key not in own}
            assert the_fresh_cases_own, case["id"]
            new_id[of["id"]] = case["id"]
        for case, of in zip(made, twice, strict=True):
            its_twin = case["twin"] == (
                None if of["twin"] is None else new_id[of["twin"]]
            )
            assert its_twin, case["id"]
    # Another stream gives other emails: the draws are the stream's.
    again = build_repair(world, documents, facts)
    built_again = again.cases == repair.cases
    assert built_again
    text = repair_cases.repair_golden_text(again.cases)
    as_the_file = text.encode("ascii") == repair.path.read_bytes()
    assert as_the_file
    hash_of_the_file = sha256(repair.path.read_bytes())
    assert repair.summary.sha256 == hash_of_the_file
    other = build_repair(world, documents, facts, rng=random.Random(2 + SEED_OFFSET))
    other_emails = [case["body"] for case in other.cases] != [
        case["body"] for case in again.cases
    ]
    assert other_emails


def written_in_a_new_process(folder: Path, hash_seed: str) -> tuple[str, list[str]]:
    """Run build_owner_reply_repair_set on a folder in a new interpreter
    under one PYTHONHASHSEED, with a hook that hears every file the
    process opens, and return the SHA-256 of the file it wrote and the
    names of the files of that folder it opened."""
    script = (
        "import sys\n"
        "opened = []\n"
        "def hear(event, args):\n"
        "    if event == 'open':\n"
        "        opened.append(str(args[0]))\n"
        "sys.addaudithook(hear)\n"
        "import django\n"
        "django.setup()\n"
        "from django.core.management import call_command\n"
        f"folder = {str(folder)!r}\n"
        "call_command('build_owner_reply_repair_set', '--dir', folder)\n"
        "names = sorted({name.rsplit('/', 1)[-1] for name in opened "
        "if name.startswith(folder + '/')})\n"
        "print('opened ' + ' '.join(names))\n"
    )
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("PYTEST")
    }
    done = subprocess.run(
        [sys.executable, "-c", script],
        cwd=SERVER,
        env={
            **environment,
            "DJANGO_SETTINGS_MODULE": "homeagent.settings",
            "PYTHONHASHSEED": hash_seed,
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_LIMIT,
    )
    # What the process ended with and what it printed are taken from it
    # before anything is asserted: a failing assertion prints the object
    # an attribute is read from, and this one holds everything the command
    # wrote.
    status, said, errors = done.returncode, done.stdout, done.stderr
    assert status == 0, errors
    written = sha256((folder / REPAIR_GOLDEN_FILE).read_bytes())
    says_its_hash = f"sha256 {written}" in said
    assert says_its_hash
    last = said.splitlines()[-1]
    names_what_it_opened = last.startswith("opened ")
    assert names_what_it_opened
    return written, last.split()[1:]


def test_the_writer_opens_no_golden_file_and_changes_no_other_file(
    repair: Repair, tmp_path: Path
) -> None:
    """protects=the repair file is one file, written beside the world from
    four files it reads and does not change; no case of the agent's golden
    file is read to make one of its own; and it is the same file on every
    machine and in every run (criterion 19);
    fails_when=writing it changes or removes a file of the folder or adds
    another than its own; a process that writes it, in a folder that holds
    a file named owner-reply-golden.jsonl, opens that file, or opens
    another file of the folder than the four it reads and its own, or does
    not open one of the four, which is the control of the hook; the
    module's text names the agent's golden file or its writer; or a build
    in a new process under another hash seed gives other bytes;
    no_claim=the hook hears the files a process opens by name; the fresh
    emails are drawn by the golden file's own writer from the same
    wordings, so an email here can read as one of that file does.
    """
    after = contents(repair.path.parent)
    # The names alone are compared: what the folder holds is every file's
    # bytes, the repair file's among them.
    names_after = sorted(after)
    assert names_after == sorted([*repair.before, REPAIR_GOLDEN_FILE])
    for name, held in repair.before.items():
        unchanged = after[name] == held
        assert unchanged, name
    # The module names neither the agent's golden file nor its writer.
    assert AGENT_GOLDEN_FILE not in SOURCE
    assert re.findall(r"(?<!REPAIR_)GOLDEN_FILE", SOURCE) == []
    assert "write_golden" not in SOURCE and "OWNER_REPLY_GOLDEN_SHA256" not in SOURCE

    folder = copy_of(repair, tmp_path / "beside-a-golden-file")
    decoy = b'{"id": "test-001", "set": "test"}\n'
    (folder / AGENT_GOLDEN_FILE).write_bytes(decoy)
    hashes = []
    for seed in ("0", "4242"):
        written, opened = written_in_a_new_process(folder, seed)
        hashes.append(written)
        assert opened == sorted([*READ, REPAIR_GOLDEN_FILE]), opened
    assert hashes == [repair.summary.sha256, repair.summary.sha256]
    assert (folder / AGENT_GOLDEN_FILE).read_bytes() == decoy
    names_in_the_copy = sorted(contents(folder))
    assert names_in_the_copy == sorted([*READ, AGENT_GOLDEN_FILE, REPAIR_GOLDEN_FILE])
    for name in READ:
        as_it_was = (folder / name).read_bytes() == repair.before[name]
        assert as_it_was, name


def test_a_set_is_read_back_and_the_lines_of_draws_hold_no_word_of_a_reply(
    repair: Repair,
) -> None:
    """protects=a set is read back from the file in the file's order, and
    the file's second hash, of its lines of draws, tells a first reply
    whose wording was written again from a stream that was walked another
    way or a case that was given another rule: the first moves the file's
    hash alone, the others both;
    fails_when=`read_repair_cases` gives another set's case, another
    order or a case of a name that is no set's; the hash of the lines of
    draws moves when every subject, every paragraph but the signature and
    every answer of a first reply is written again; or it does not move
    when a case's association, wording, day, twin, signature, figures,
    task, broken part's place, rule, ask or pair is another;
    no_claim=neither hash is held to its pin by this test: the test of
    the pinned file, further down in this file, holds both.
    """
    for name, _, size in SETS:
        read = repair_cases.read_repair_cases(repair.path, name)
        the_sets_own = read == repair.of(name)
        assert the_sets_own, name
        how_many_read = len(read)
        assert how_many_read == size, name
    with pytest.raises(RepairCasesError):
        repair_cases.read_repair_cases(repair.path, "dev")
    assert repair_cases.set_named("repair-dev").made_from == "dev"

    draws = repair.summary.draws_sha256
    of_the_cases = repair_cases.draws_sha256(repair.cases)
    assert of_the_cases == draws
    again = []
    for case in repair.cases:
        parts = [
            {**part, "point": "Another point", "answer": "Another answer."}
            for part in case["first"]["parts"]
        ]
        again.append(
            {
                **case,
                "subject": "Another subject",
                "body": "Another paragraph.\n\n" + case["body"].rsplit("\n\n", 1)[-1],
                "first": {"parts": parts, "left_open": []},
            }
        )
    written_again = repair_cases.draws_sha256(again)
    assert written_again == draws
    first = repair.cases[0]
    for name, other in (
        ("association", "assoc-999"),
        ("wording", "Z"),
        ("received_date", "2025-01-01"),
        ("twin", "repair-test-999"),
        ("task", "keep_out"),
        ("broken", 2),
        ("rule", "stray_digit" if first["rule"] != "stray_digit" else "no_source"),
        ("ask", None),
        ("pair", "repair-test-999"),
    ):
        moved = [{**first, name: other}, *repair.cases[1:]]
        of_the_moved = repair_cases.draws_sha256(moved)
        assert of_the_moved != draws, name
    signed = [{**first, "body": first["body"] + "x"}, *repair.cases[1:]]
    of_the_signed = repair_cases.draws_sha256(signed)
    assert of_the_signed != draws
    with_figures = next(
        place for place, case in enumerate(repair.cases) if case["figures"] is not None
    )
    sheet = {**repair.cases[with_figures]["figures"], "owed": "$1.00"}
    refigured = [
        {**case, "figures": sheet} if place == with_figures else case
        for place, case in enumerate(repair.cases)
    ]
    of_the_refigured = repair_cases.draws_sha256(refigured)
    assert of_the_refigured != draws


def by_names(names: list[str], counts: list[int]) -> str:
    return " ".join(
        f"{name} {count}" for name, count in zip(names, counts, strict=True)
    )


def test_the_command_prints_the_counts_and_holds_the_file_to_its_pin(
    repair: Repair, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=`build_owner_reply_repair_set` writes the file, prints its
    hash, the hash of its lines of draws and its counts and no line of
    it, and fails for seed 1 at full scale unless the file has both
    pinned hashes;
    fails_when=the command prints a word of an email or of a reply,
    prints other counts than the file's, exits 0 with another hash than a
    pinned one, of the file or of its lines of draws, or does not say that
    the file is the pinned one where it is; reads a documents.jsonl, a
    document-facts.jsonl or a documents-2.jsonl that is not the pinned
    file of the pinned world; or writes something where a file it reads
    is missing;
    no_claim=the pins are stood in for in the second half, to see the
    command refuse; that the file is the pinned one is the test after
    this one.
    """
    path = copy_of(repair, tmp_path / "full")
    ran = manage("build_owner_reply_repair_set", "--dir", str(path))
    assert ran.exit_code == 0, ran.output
    kinds = [kind for kind, _, _ in KINDS]
    of_sets = []
    for name, made_from, size in SETS:
        mend = by_names(RULES, list(MEND_BY_RULE[size].values()))
        keep_out = by_names(RULES, list(KEEP_OUT_BY_RULE[size].values()))
        of_set = (
            f"{name}: {size} cases made from {made_from}, {TASKS[size]['mend']} to "
            f"mend, {PLANTED[size]['mend']} of them planted and {OF_TWO_ASKS[size]} "
            f"of two asks, and {TASKS[size]['keep_out']} to keep out, "
            f"{PLANTED[size]['keep_out']} of them planted"
        )
        of_sets += [
            of_set,
            f"{name} by kind: {by_names(kinds, list(KIND_COUNT[size].values()))}",
            f"{name} to mend by rule: {mend}",
            f"{name} to keep out by rule: {keep_out}",
        ]
    lines = [
        f"{path / REPAIR_GOLDEN_FILE}: 299 cases",
        f"sha256 {repair.summary.sha256}",
        f"draws sha256 {repair.summary.draws_sha256}",
        *of_sets,
    ]
    assert repair.summary.is_pinned_world
    # What the command printed is held line by line, and a line that is
    # another is said by its place and by what was expected there, which
    # is of the tables: a line of the file, were one printed, is not
    # printed a second time by this test.
    printed = ran.output.splitlines()
    expected = [*lines, "the file is the pinned one"]
    how_many_printed = len(printed)
    assert how_many_printed == len(expected)
    for at, (came, wanted) in enumerate(zip(printed, expected, strict=True), start=1):
        as_expected = came == wanted
        assert as_expected, f"line {at} of the output is not: {wanted}"
    written = (path / REPAIR_GOLDEN_FILE).read_bytes()
    hash_written = sha256(written)
    assert hash_written == repair.summary.sha256

    # Another hash of the file, and another of its lines of draws, each
    # stops the command, which then names both pinned hashes.
    file_pin = "OWNER_REPLY_REPAIR_GOLDEN_SHA256"
    draws_pin = "OWNER_REPLY_REPAIR_DRAWS_SHA256"
    for file_hash, draws_hash in (
        ("0" * 64, repair.summary.draws_sha256),
        (repair.summary.sha256, "1" * 64),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(repair_cases, file_pin, file_hash)
            patch.setattr(repair_cases, draws_pin, draws_hash)
            ran = manage("build_owner_reply_repair_set", "--dir", str(path))
            assert ran.exit_code == 1
            assert "is not the pinned file" in ran.output
            assert file_hash in ran.output and draws_hash in ran.output
    still_as_written = (path / REPAIR_GOLDEN_FILE).read_bytes() == written
    assert still_as_written

    # With a file it reads missing it exits 1 with one line that names the
    # file, and writes nothing.
    for missing in READ:
        lacking = copy_of(repair, tmp_path / f"no-{missing}")
        (lacking / missing).unlink()
        before = sorted(contents(lacking))
        ran = manage("build_owner_reply_repair_set", "--dir", str(lacking))
        assert ran.exit_code == 1
        assert ran.output.count("\n") == 0, ran.output
        assert str(lacking / missing) in ran.output
        with pytest.raises(RepairCasesError) as error:
            write_repair_golden(lacking)
        assert str(lacking / missing) in error.value.reason
        names_left = sorted(contents(lacking))
        assert names_left == before
    # Each of the three files of documents of the pinned world is held to
    # its pinned hash: one letter of one of them changed stops the command.
    for name, old, new in (
        (DOCUMENTS_FILE, "Declaration of", "Declaration for"),
        (FACTS_FILE, '"association"', '"association" '),
        (DOCUMENTS_2_FILE, "Standards for", "Standards of"),
    ):
        other = copy_of(repair, tmp_path / f"other-{name}")
        text = (other / name).read_text(encoding="ascii")
        holds_the_words = old in text
        assert holds_the_words, name
        (other / name).write_text(text.replace(old, new, 1), encoding="ascii")
        ran = manage("build_owner_reply_repair_set", "--dir", str(other))
        assert ran.exit_code == 1 and "is not the pinned file" in ran.output, name
        assert str(other / name) in ran.output
        assert not (other / REPAIR_GOLDEN_FILE).exists()


# The two hashes as the founder's session had them pinned on 2026-12-04,
# after it read the 43 cases of `repair-dev`. They stand here a second
# time on purpose: a pin that is moved is moved in two places, and said.
PINNED_FILE_SHA256 = "5cf1be357d972181c8e0aea143f2c45d37aac15b9d6028baad158374f5bc17fc"
PINNED_DRAWS_SHA256 = "49dc4ad378af6669d53609ebce69ec6916e3a6ecea47a16b6aeacb130aeb4664"


def test_the_file_for_seed_1_at_full_scale_is_the_pinned_one(repair: Repair) -> None:
    """protects=the repair file a measurement is made on is the file whose
    `repair-dev` cases were read before it was pinned: for seed 1 at full
    scale the writer gives the file of the pinned hash, with the pinned
    hash of its lines of draws;
    fails_when=a first reply's wording, a sentence of `OBEYED`, a recipe,
    the stream's walk or which case gets which rule changes and the file
    moves with it, or a pin is moved in the code alone;
    no_claim=nothing of what a case holds, which the tests above read; a
    pin says that the file is the one that was read and not that it is
    right.
    """
    assert repair.summary.is_pinned_world
    assert repair_cases.OWNER_REPLY_REPAIR_GOLDEN_SHA256 == PINNED_FILE_SHA256
    assert repair_cases.OWNER_REPLY_REPAIR_DRAWS_SHA256 == PINNED_DRAWS_SHA256
    hash_of_the_file = sha256(repair.path.read_bytes())
    assert hash_of_the_file == PINNED_FILE_SHA256
    assert repair.summary.sha256 == PINNED_FILE_SHA256
    assert repair.summary.draws_sha256 == PINNED_DRAWS_SHA256
    assert repair.summary.is_pinned


def test_a_kind_left_short_stops_the_build_and_nothing_is_written(
    tmp_path: Path,
) -> None:
    """protects=the repair file is written whole or not at all: where the
    golden file's writer leaves a kind short in one of the three sets,
    under this file's own stream, no file is written, so that a set of
    128 is never one of fewer cases and the founder's session names the
    next offset before anything is pinned;
    fails_when=in a small world, whose three associations cannot hold the
    tables, `write_repair_golden` gives a summary, the command exits 0, a
    repair file is written, or the reason does not say which set and kind
    were left short;
    no_claim=seed 1 at the small scale; in the pinned world every kind is
    filled, which the test of the counts holds.
    """
    write_world(tmp_path, 1, "small")
    write_documents(tmp_path)
    write_inspections(tmp_path)
    write_upkeep(tmp_path)
    before = sorted(contents(tmp_path))
    with pytest.raises(RepairCasesError) as error:
        write_repair_golden(tmp_path)
    assert "cannot be drawn in full" in error.value.reason
    assert "no association of the set can hold it" in error.value.reason
    assert re.search(r"(test|dev|holdout-a): case \d+ of \d+ of ", error.value.reason)
    ran = manage("build_owner_reply_repair_set", "--dir", str(tmp_path))
    assert ran.exit_code == 1 and "cannot be drawn in full" in ran.output
    names_left = sorted(contents(tmp_path))
    assert names_left == before
    assert not (tmp_path / REPAIR_GOLDEN_FILE).exists()


def test_a_first_reply_that_is_not_what_its_case_says_stops_the_build(
    repair: Repair, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the writer holds every first reply to the checks before
    it writes, and counts the rules: a file in which the checks leave out
    another part or another rule than a case names, or in which a rule
    has too few cases, is never written, so that a recipe that stops
    working fails the build and not a measured run;
    fails_when=`build_repair` gives cases where a recipe leaves its part
    usable, where a recipe breaks an earlier rule than its own, where the
    turns give a rule fewer `mend` cases than a set must hold, or where
    the fact's part of a case of two asks is given a rule its recipe
    cannot break in a way the checks name;
    no_claim=the tables are stood in for, one at a time; the world is the
    pinned one.
    """
    world, documents, facts = repair_cases.read_world_files(repair.path.parent)
    # A recipe that changes nothing leaves its part usable.
    with monkeypatch.context() as patch:
        patch.setattr(repair_cases, "STRAY_BEGINNING", "")
        with pytest.raises(RepairCasesError) as error:
            build_repair(world, documents, facts)
        assert "the checks leave out" in error.value.reason
    # A recipe that breaks an earlier rule than its own.
    with monkeypatch.context() as patch:
        patch.setattr(repair_cases, "STRAY_BEGINNING", "1.\n")
        with pytest.raises(RepairCasesError) as error:
            build_repair(world, documents, facts)
        assert "for stray_digit alone" in error.value.reason
        assert "unusable_text" in error.value.reason
    # A turn that gives a rule too few cases.
    with monkeypatch.context() as patch:
        patch.setattr(
            repair_cases,
            "FACT_TURN",
            tuple(rule for rule in FACT_TURN if rule != "false_quotation"),
        )
        with pytest.raises(RepairCasesError) as error:
            build_repair(world, documents, facts)
        assert "`mend` cases break false_quotation" in error.value.reason
        assert "and not at least 8" in error.value.reason
    # The reason holds no word of an email or of a reply: a case is named
    # by its id and its kind.
    names_a_subject = any(
        case["subject"] in error.value.reason for case in repair.cases[:50]
    )
    assert not names_a_subject
