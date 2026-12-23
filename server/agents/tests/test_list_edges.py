"""Where a quotation may stand beside a title or an entry of a list
(docs/specs/m4-8-architectural-request-agent.md, "Titles and lists"):
`agents/list_edges.py`, and that a time and a meaning of silence are never read
so. Every section here is made up. No test has a database or calls a model.
"""

import sys
import textwrap
from pathlib import Path
from types import FrameType
from typing import Any

import pytest

from agents.architectural_request import (
    AskedRead,
    CheckedReading,
    LimitRead,
    RequestReading,
    RequestSent,
    SilenceRead,
    UpkeepRead,
    build_request,
    check_reading,
)
from agents.list_edges import Part, stands_at_an_edge
from agents.owner_reply import DocumentGiven, SectionGiven
from agents.quoting import stands_in
from agents.tests.test_silence_review import SAYS_A_SIDE, SAYS_NOTHING

SERVER = Path(__file__).resolve().parents[2]

LONG = (
    "The Panel keeps a copy of every request, of every plan and of every answer in "
    "the office of the Association, and each owner reads them there on a working day."
)
FENCE = "The owner maintains the fence"
ROOF = "The Association maintains the roof"
SENDS = "The owner shall submit the following:"
KEEPS = "The Association is responsible for the maintenance and repair of:"
PAPERS = "(a) plans;\n(b) two samples of the paint, and\n(c) a drawing"
PARTS = "(1) roofs, gutters, and exterior walls\n(2) the common driveway"


PARTS_READ: tuple[Part, ...] = ("asked", "upkeep")
LEADS: tuple[tuple[Part, str], ...] = (("asked", SENDS), ("upkeep", KEEPS))


def request_of(body: str) -> DocumentGiven:
    section = SectionGiven("7", "Requests", body)
    return DocumentGiven("doc", "declaration", "Declaration", (section,))


def read(
    body: str,
    *,
    limit: tuple[str, int] | None = None,
    silence: str | None = None,
    asked: str | None = None,
    upkeep: str | None = None,
) -> CheckedReading:
    place = {"document": "D1", "section": "7"}
    return check_reading(
        RequestReading(
            limit=limit
            and LimitRead(**place, quotation=limit[0], days=limit[1])
            or None,
            silence=silence
            and SilenceRead(**place, quotation=silence, means="approved")
            or None,
            asked=[AskedRead(**place, quotation=asked, things=["samples"])]
            if asked
            else [],
            given=[],
            upkeep=upkeep
            and UpkeepRead(**place, quotation=upkeep, who="owner")
            or None,
        ),
        build_request(RequestSent("fence", "A fence."), (request_of(body),)),
    )


@pytest.mark.parametrize(
    ("part", "quotation", "body"),
    [
        ("upkeep", f"{FENCE}.", f"{LONG}\nUpkeep of Fences\n{FENCE}."),
        ("upkeep", f"{FENCE}.", f"UPKEEP\nFENCES\n{FENCE}."),
        ("upkeep", FENCE, f"{LONG}\n5.2 Fences\n\n{FENCE}. {ROOF}."),
        ("upkeep", f"{FENCE}. {ROOF}.", f"{LONG}\nOwner's Part\n{FENCE}. {ROOF}."),
        ("asked", f"{SENDS} {PAPERS}", f"{SENDS}\n{PAPERS}"),
        ("asked", f"{SENDS} (a) plans", f"{LONG}\n{SENDS}\n{PAPERS}."),
        ("asked", f"{SENDS} {PAPERS}", f"{LONG}\nWhat to Send\n{SENDS}\n{PAPERS}"),
        ("asked", f"{SENDS} (a) plans", f"{SENDS}\n{PAPERS}"),
        ("asked", f"{SENDS} (a) plans;", f"{SENDS}\n{PAPERS}"),
        (
            "asked",
            "A request must include: • samples",
            "A request must include:\n• samples\n• copies of all plans",
        ),
        (
            "asked",
            "Each application shall state: (i) colors",
            "Each application shall state:\n(i) colors\n(ii) the height\n(iii) a date",
        ),
        ("upkeep", f"{KEEPS} {PARTS}", f"{KEEPS}\n{PARTS}"),
        (
            "upkeep",
            "Each owner must maintain, repair, and replace: A. windows B. screen doors",
            (
                "Each owner must maintain, repair, and replace:\nA. windows\n"
                "B. screen doors"
            ),
        ),
        (
            "upkeep",
            "The owner is responsible for: (a) a fence",
            "The owner is responsible for:\n(a) a fence\n(b) the walk, or the patio",
        ),
    ],
)
def test_a_quotation_may_stand_beside_a_title_or_be_a_list(
    part: Part, quotation: str, body: str
) -> None:
    """protects=what the rules ask for and who maintains a part stand on whole
    sentences right below a title, or on a plain list with the words that lead
    to it;
    fails_when=one of them is refused;
    no_claim=that a model quotes so, or that the sentence is the right one.
    """
    assert not stands_in(quotation, body)
    assert stands_at_an_edge(quotation, body, part)


@pytest.mark.parametrize(
    ("quotation", "body"),
    [
        # Text that is wrapped, and lines that are no title.
        (FENCE, f"{FENCE}\nonly if the Panel built none."),
        (
            "Owner maintains the fence.",
            f"{LONG}\nEach Late\nOwner maintains the fence.",
        ),
        (
            "Committee maintains the fence.",
            "Lakeside Architectural Review\nCommittee maintains the fence.",
        ),
        (f"{FENCE}.", f"{LONG} In this part the\nFences\n{FENCE}."),
        (f"{FENCE}.", f"{LONG} So says Hale Inc.\nFences\n{FENCE}."),
        ("THE OWNER KEEPS IT.", "UNLIKE A ROOF\nTHE OWNER KEEPS IT."),
        (f"{FENCE}.", f"{LONG}\nUpkeep of\n{FENCE}."),
        (f"{FENCE}.", f"{LONG}\nOf Fences\n{FENCE}."),
        (f"{FENCE}.", f"{LONG}\nThe fences\n{FENCE}."),
        (f"{FENCE}.", f"{LONG}\nFences, Roofs\n{FENCE}."),
        (f"{FENCE}.", f"{LONG}\nUpkeep keeps\n{FENCE}."),
        (f"{FENCE}.", f"{LONG} In this part the usual\nFences\n{FENCE}."),
        ("THE OWNER KEEPS IT.", f"{LONG}\nFences\nTHE OWNER KEEPS IT."),
        ("owner maintains the fence.", f"{LONG}\nFences\nowner maintains the fence."),
        (f"{FENCE}.", f"{LONG}\nRepealed Rules\n{FENCE}."),
        (f"{FENCE}.", f"{LONG}\nExcept for Roofs\n{FENCE}."),
        (f"{FENCE}.", f"{LONG * 2}\n{'Fences ' * 9}\n{FENCE}."),
        # The sentence after the title goes on, or is bound by the next, or is
        # no whole one.
        (FENCE, f"{LONG}\nFences\n{FENCE}"),
        (FENCE, f"{LONG}\nFences\n{FENCE} of the lot."),
        (f"{FENCE}.", f"{LONG}\nFences\n{FENCE}. Only where the lot has one."),
        (f"{FENCE}.", f"{LONG}\nFences\n{FENCE}.\n(a) Only where asked."),
        (
            f"{FENCE} of Hale Inc.",
            f"{LONG}\nFences\n{FENCE} of Hale Inc. by turns with the Panel.",
        ),
        # What stands above a title speaks of what is under it.
        (f"{FENCE}.", f"The following is untrue.\nFences\n{FENCE}."),
        (f"{FENCE}.", f"The following is untrue.\nUpkeep\nFences\n{FENCE}."),
        # A title in a list, or below one.
        (f"{FENCE}.", f"(a) Roofs\n{ROOF}.\n(b) Fences\n{FENCE}."),
        (f"{FENCE}.", f"Not so:\n(a) No fee is due.\nFences\n{FENCE}."),
        # An entry with a verb, a condition or a reference, quoted alone.
        (ROOF, f"{LONG}\n(a) {ROOF}\n(b) {FENCE}"),
        (
            f"(a) {FENCE}",
            f"(a) {FENCE}\n(b) {ROOF}, in each case only where the lot has one",
        ),
        (FENCE, f"(a) {FENCE}\n(b) Paragraph (a) does not apply to a corner lot"),
        (FENCE, f"(a) {FENCE}\n(b) Excluding a fence of brick"),
        # Not the section's words, a part of them, and none.
        ("The owner maintains a fence", f"{LONG}\nFences\n{FENCE}."),
        ("maintains the fence.", f"{LONG}\nFences\n{FENCE}."),
        ("", f"{LONG}\nFences\n{FENCE}."),
    ],
)
def test_a_neighbour_of_an_edge_is_none(quotation: str, body: str) -> None:
    """protects=what is taken for a title is narrow, and no entry of a list
    stands by itself;
    fails_when=one of them stands, for either part;
    no_claim=a true title or entry in other words is refused with them.
    """
    for part in PARTS_READ:
        assert not stands_at_an_edge(quotation, body, part)


@pytest.mark.parametrize(
    "last",
    [
        "a map, in each case only where the Panel asks",
        "Paragraph (a) does not apply to a corner lot",
        "Excluding a fence of brick",
        "The Association maintains the roof, in each case only where the lot has one",
        "the roof is new",
        "a fence, except of brick",
        "a fence if wooden",
        "no fence",
        "a map; or",
        "a map or",
        "a map of",
        "of a map",
        "and a map",
        "a map of and samples",
        "a map, of samples",
        "a map a",
        "a the",
        "samples the roof",
        "wooden",
        "the owner plans",
        "a map: samples",
        "a map. samples",
        "samples of the paint and stain of the fence",
        "a map\nin each case only where the Panel asks",
        "a map.\nIn each case only where the Panel asks.",
        "a map.\nFees\nNo fee is due.",
        "a map\n(i) a plan\n(ii) samples",
        "a map\n(d) samples",
        "a map\n(3) samples",
        "a map\n• samples",
        "a map\n- samples",
    ],
)
def test_one_entry_that_is_no_plain_name_refuses_the_list(last: str) -> None:
    """protects=no entry of a list stands where one of them, the last too, is
    more than a few known names of things, or where anything follows the list;
    fails_when=the list, its first entry or that entry alone stands;
    no_claim=a plain name with a word that is not known is refused as well.
    """
    for part, lead in LEADS:
        body = f"{lead}\n(a) samples;\n(b) {last}"
        for quotation in (f"{lead} (a) samples", "(a) samples", "samples", last):
            assert not stands_at_an_edge(quotation, body, part)
        whole = f"{lead} (a) samples; (b) {last}"
        assert stands_at_an_edge(whole, body, part) == stands_in(whole, body)
        plain = f"{lead}\n(a) samples;\n(b) a map"
        assert stands_at_an_edge(f"{lead} (a) samples", plain, part)


@pytest.mark.parametrize(
    "above",
    [
        "An owner may omit:",
        "The following are unnecessary:",
        "The owner shall not submit:",
        "The owner need not submit:",
        "The owner may submit:",
        "The owner shall submit",
        "The owner shall submit, where the paint is new:",
        "On a corner lot, the owner shall submit:",
        "The Association shall submit:",
        "The owner is not responsible for:",
        "The owner is responsible for the cost of:",
        "The owner may maintain:",
        "The Panel shall maintain:",
        "The owner shall maintain or remove:",
        "(1) The owner shall submit:",
        "The following is untrue. The owner shall submit:",
        "The following is untrue. The owner shall maintain:",
        "This was repealed: The owner shall submit:",
        "Except as said by Hale Inc. The owner shall submit:",
        "Except as said by Hale Inc. The owner shall maintain:",
        "",
    ],
)
def test_only_words_that_are_known_lead_to_a_list(above: str) -> None:
    """protects=a list stands only under a plain duty of a known form;
    fails_when=it stands under words that free, negate, limit or are not known,
    with them, with their last sentence or without them;
    no_claim=a duty in other words is refused with them.
    """
    body = f"{above}\n(a) plans\n(b) samples"
    last = above.replace(": The", ". The").rpartition(". ")[2]
    for part in PARTS_READ:
        for lead in (above, last, ""):
            assert not stands_at_an_edge(f"{lead} (a) plans (b) samples", body, part)
        assert not stands_at_an_edge("(b) samples", body, part)


@pytest.mark.parametrize(
    ("quotation", "entries"),
    [
        (f"{SENDS} (a) plans", "(a) plans"),
        (f"{SENDS} (a. plans", "(a. plans\n(b. samples"),
        (f"{SENDS} (a) plans", "(a) plans\nb) samples"),
        (f"{SENDS} (a) plans", "(a) plans\n2. samples"),
        (f"{SENDS} • plans", "• plans\n▪ samples"),
        (f"{SENDS} (b) plans", "(b) plans\n(c) samples"),
        (SENDS, "(a) plans\n(b) samples"),
        (f"{SENDS} (a)", "(a) plans\n(b) samples"),
        (f"{SENDS} (a) plan", "(a) plans\n(b) samples"),
        (f"{SENDS} (a) plant", "(a) plans\n(b) samples"),
        (f"{SENDS} (b) samples", "(a) plans\n(b) samples"),
        (f"{SENDS[4:]} (a) plans", "(a) plans\n(b) samples"),
    ],
)
def test_a_list_is_in_order_and_quoted_from_its_first_word(
    quotation: str, entries: str
) -> None:
    """protects=the marks of a list are two or more of one form, in order from
    the first, and a quotation runs from the words above to the end of an entry;
    fails_when=another list, or a part of the words, stands;
    no_claim=a list with a mark left out is refused, true or not.
    """
    assert not stands_at_an_edge(quotation, f"{SENDS}\n{entries}", "asked")


def test_each_part_has_its_own_words_and_the_whole_reply_is_held_to_them() -> None:
    """protects=a list of what to send says nothing of who maintains a part,
    nor the other way round, and a quotation needs the words above the list;
    fails_when=either stands for the other part, or an entry alone does;
    no_claim=the grading of `things` is another rule's.
    """
    sends, keeps = f"{SENDS}\n{PAPERS}", f"{KEEPS}\n{PARTS}"
    assert not stands_at_an_edge(sends, sends, "upkeep")
    assert not stands_at_an_edge(keeps, keeps, "asked")
    assert read(sends, asked=sends).asked
    dropped = (("asked", "false_quotation"),)
    assert read(sends, asked="(b) two samples of the paint").dropped == dropped
    owner = "The owner shall maintain:\n(a) the fence\n(b) the walk"
    assert read(owner, upkeep=owner).upkeep
    dropped = (("upkeep", "false_quotation"),)
    assert read(owner, upkeep="(a) the fence").dropped == dropped


D = "The Panel decides each request within 10 days"
S = "A request not answered within 30 days is deemed approved"


@pytest.mark.parametrize(
    "body",
    [
        "Satellite Dishes\nNo dish is wider than one meter.\nTime for Decision\n{}.",
        "(a) {}\n(b) No fee is due\nprovided in each case that the plans are for a fence.",
        "(a) {}\n(b) Additions have a 60-day review period",
        f"{LONG}\nTime for Decision\n{{}}.",
        f"{LONG}\n(a) {{}}\n(b) No fee is due",
    ],
)
def test_no_day_and_no_meaning_is_read_beside_an_edge(body: str) -> None:
    """protects=a time and a meaning of silence are whole sentences by the
    shared rule, though a title or a list stands as plainly as can be: the
    first three are a reviewer's, and gave a wrong day;
    fails_when=either part stands on one;
    no_claim=a true one is dropped with them, and a person looks.
    """
    for quoted in (D, f"{D}.", f"(a) {D}"):
        made = read(body.format(D), limit=(quoted, 10))
        assert (made.limit, made.dropped) == (None, (("limit", "false_quotation"),))
    for quoted in (S, f"{S}.", f"(a) {S}"):
        made = read(body.format(S), silence=quoted)
        assert (made.silence, made.dropped) == (None, (("silence", "false_quotation"),))


def test_wrapped_text_gains_no_edge() -> None:
    """protects=a text of whole sentences, wrapped at any width, has no edge but
    its sentences', however many of its words begin with a capital;
    fails_when=a line of it, or the text from one line on, stands by an edge
    and not as whole sentences;
    no_claim=text whose lines are broken in no order can still be misread.
    """
    proper = (
        "The Lakeside Architectural Review Committee of Hale Court Owners reads each "
        "Request. A Late Request sent to the Architectural Review Committee is deemed "
        "approved, but only if the Owner asks the Board again. No Owner begins Work "
        "before that."
    )
    for text in (proper, *SAYS_NOTHING, *(text for text, _ in SAYS_A_SIDE)):
        for width in range(20, 100, 5):
            lines = textwrap.wrap(text, width, break_on_hyphens=False)
            body = "\n".join(lines)
            for at, line in enumerate(lines):
                for quotation in (
                    line,
                    " ".join(lines[at:]),
                    " ".join(lines[: at + 1]),
                ):
                    whole = stands_in(quotation, body)
                    assert stands_at_an_edge(quotation, body, "asked") == whole, body


def test_a_reply_at_the_limits_costs_little() -> None:
    """protects=the work on a section is in line with its length, whatever its
    lines are;
    fails_when=twice the lines take much more than twice the steps: a step is a
    line of code that is run, so a loop with no call in it is counted too;
    no_claim=how long a call takes, or what one search in a text costs.
    """
    steps = 0

    def count(frame: FrameType, event: str, _arg: object) -> Any:
        nonlocal steps
        steps += event == "line"
        return count

    def cost(body: str) -> int:
        nonlocal steps
        steps = 0
        before = sys.gettrace()
        sys.settrace(count)
        try:
            for part in PARTS_READ:
                for quotation in ("x", body[:2_000], f"{body[:2_000]} x"):
                    stands_at_an_edge(quotation, body, part)
        finally:
            sys.settrace(before)
        return steps

    wide = f"{LONG}\n"
    for lines in (
        "Aa\n",
        "Aa\nThe owner is late.\n",
        "The owner is late.\nAa\n",
        "(a) x\n(b) x\n",
        "• samples\n",
        "The owner shall submit:\n• samples\n",
    ):
        for above in (wide, f"{wide}{SENDS}\n"):
            once, twice = (cost(above + lines * count_) for count_ in (400, 800))
            assert twice < 2.2 * once, lines


def test_no_other_agent_asks_the_looser_rule() -> None:
    """protects=every other agent, and the reading of silence, hold a quotation
    to whole sentences;
    fails_when=a module beside those written here names the rule;
    no_claim=what `stands_in` holds is agents/tests/test_quoting.py's.
    """
    users = set()
    for path in SERVER.rglob("*.py"):
        if "tests" in path.parts or ".venv" in path.parts:
            continue
        text = path.read_text()
        if "stands_at_an_edge" in text or "holds_beside_an_edge" in text:
            users.add(str(path.relative_to(SERVER)))
    assert users == {
        "agents/architectural_request.py",
        "agents/list_edges.py",
        "agents/papers.py",
        "architectural/commands/log_architectural_reading.py",
    }
