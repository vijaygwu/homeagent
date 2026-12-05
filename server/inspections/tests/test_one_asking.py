"""One asking for a notice
(docs/specs/c2-a-second-round-of-repairs.md, R5, criteria C2-18 to
C2-20): what stops a notice and the notice's draft are one answer, which
each of the four places that need either asks once and acts on, so that
nothing recorded between two askings can leave a place with a refusal it
did not ask for.

The four places are the draft's reading, the reading of a violation with
a proposed notice, the command `make_violation_notice` and the proposing
of agents/follow.py. Each is asked here as it is asked in the product:
the two readings through the endpoints, the command through the action
layer as a manager, and the proposing by its own function.

The ground is the first piece's fixture for the letter, Taylor
Homeowners Association (inspections/tests/taylor.py), with its home's
lawn seen in the round of 2025-02-12, a first notice of 2025-02-14 to
put right by 2025-02-28, and the lawn seen again in the round of
2025-03-12. The second notice of that home for 2025-03-14, to put right
by 2025-03-28, is the fixture's second letter, written out there, and
its digest is worked out here from that text: nothing a test expects of
a draft is asked of the code under test.

`_drafted` of inspections/rules.py, which reads what a notice would be,
is wrapped for each test that counts: every asking is kept and handed on
to the function itself. Every test that takes the database is rolled
back, and every name is made up.
"""

import ast
import datetime
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.models import Proposal
from agents.follow import Proposing, propose_notice
from agents.tests.follow_rows import (
    ANOTHER_AGENT,
    Place,
    SeenAgain,
    notices_proposed,
    place_of,
    seen_again,
)
from conftest import ApiClient, run_command
from inspections import rules
from inspections.models import Violation, ViolationNotice
from inspections.rules import NoticeDraft
from inspections.tests.reading import letter_digest, read, utc
from inspections.tests.support import NOTICE
from inspections.tests.taylor import (
    SECOND_CURE_BY,
    SECOND_LETTER,
    SECOND_NOTICE_DATE,
    SECOND_ROUND,
    build_taylor,
)
from tenancy.context import set_company

SERVER = Path(__file__).resolve().parents[2]
# The file that holds the notice's functions, from the server's folder.
RULES = "inspections/rules.py"
# The name of the asking that went, which this file alone may hold.
OLD_NAME = "why_no_notice"

# The two days of the home's second notice.
DAY = datetime.date.fromisoformat(SECOND_NOTICE_DATE)
CURE_BY = datetime.date.fromisoformat(SECOND_CURE_BY)
# The address the fixture's admin signs in with.
ADMIN_EMAIL = "admin@example.com"

Drafted = Callable[[Violation, datetime.date, datetime.date], NoticeDraft | str]


@dataclass
class Asked:
    """`_drafted` of inspections/rules.py as a test watches it. Every
    asking is kept, by its violation, and handed on to the function
    itself; but where the test said that a violation's notice is stopped
    after its next asking, that one asking is handed on and every asking
    of the violation after it is given `closed`, as a closing recorded
    between two askings would give it."""

    real: Drafted
    # The violation of each asking, in the order they came.
    violations: list[UUID] = field(default_factory=list)
    # For a violation whose notice the test stops: how many of its
    # askings are still handed on.
    handed_on: dict[UUID, int] = field(default_factory=dict)

    def __call__(
        self, violation: Violation, notice_date: datetime.date, cure_by: datetime.date
    ) -> NoticeDraft | str:
        self.violations.append(violation.id)
        left = self.handed_on.get(violation.id)
        if left == 0:
            return "closed"
        if left is not None:
            self.handed_on[violation.id] = left - 1
        return self.real(violation, notice_date, cure_by)

    def closed_after_the_next(self, violation_id: UUID) -> None:
        """Stop a violation's notice for every asking after its next."""
        self.handed_on[violation_id] = 1

    def during(self, act: Callable[[], Any]) -> tuple[Any, int]:
        """What an act gave, and how many askings came while it ran."""
        before = len(self.violations)
        given = act()
        return given, len(self.violations) - before


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> Asked:
    """The module's `_drafted` with a test's watch in its place, for the
    length of the test."""
    watched = Asked(rules._drafted)
    monkeypatch.setattr(rules, "_drafted", watched)
    return watched


@dataclass(frozen=True)
class Ground:
    """The fixture's home, whose lawn was seen again after its first
    notice's day to put it right, and what its second notice would be."""

    place: Place
    seen: SeenAgain
    # The digest that binds the fixture's second letter to its photograph.
    digest: str
    # That photograph as a violation's reading sends it.
    picture: dict[str, Any]

    @property
    def violation_id(self) -> UUID:
        return self.seen.violation_id

    def payload(self) -> dict[str, str]:
        """What a call of `make_violation_notice` for the two days is
        sent, with the digest of the letter as it stands."""
        return {
            "violation_id": str(self.violation_id),
            "notice_date": SECOND_NOTICE_DATE,
            "cure_by": SECOND_CURE_BY,
            "letter_sha256": self.digest,
        }


def _ground() -> Ground:
    """The ground of this file. The company is left set."""
    taylor = build_taylor()
    place = place_of(taylor)
    seen = seen_again(
        place, taylor.unit_id, (taylor.first_photograph, taylor.second_photograph)
    )
    set_company(place.company_id)
    return Ground(
        place=place,
        seen=seen,
        digest=letter_digest(SECOND_LETTER, taylor.second_photograph),
        picture={
            "id": str(taylor.second_photograph),
            "round_id": str(taylor.second_round),
            "walked_on": SECOND_ROUND,
            "width": 8,
            "height": 6,
        },
    )


def _signed_in(client: ApiClient, ground: Ground) -> ApiClient:
    """The client signed in as the fixture's admin, with the company left
    set."""
    assert client.login(ADMIN_EMAIL).status_code == 200
    set_company(ground.place.company_id)
    return client


def _the_draft(client: ApiClient, ground: Ground) -> Any:
    """The draft's reading for the two days, which must answer 200. The
    company is left set."""
    answer = read(
        client,
        f"/api/violations/{ground.violation_id}/notice-draft",
        {"notice_date": SECOND_NOTICE_DATE, "cure_by": SECOND_CURE_BY},
    )
    set_company(ground.place.company_id)
    return answer


def _the_proposed(client: ApiClient, ground: Ground) -> Any:
    """The proposed notices a violation's reading shows, which must
    answer 200. The company is left set."""
    answer = read(client, f"/api/violations/{ground.violation_id}")
    set_company(ground.place.company_id)
    return answer["notice_proposals"]


def _as_drafted(ground: Ground) -> dict[str, Any]:
    """The draft's reading of the second notice, every name written
    out."""
    return {
        "number": 2,
        "letter": SECOND_LETTER,
        "letter_sha256": ground.digest,
        "photograph_id": ground.picture["id"],
    }


def _as_shown(ground: Ground, proposal_id: UUID, proposed_by: str) -> dict[str, Any]:
    """A proposed notice for the two days as a violation's reading sends
    it while its letter is the fixture's second, every name written
    out."""
    return {
        "proposal_id": str(proposal_id),
        "notice_date": SECOND_NOTICE_DATE,
        "cure_by": SECOND_CURE_BY,
        "proposed_by": proposed_by,
        "proposed_at": utc(Proposal.objects.get(pk=proposal_id).created_at),
        "number": 2,
        "letter": SECOND_LETTER,
        "photograph": ground.picture,
        "refusal": None,
    }


# --- C2-18: each place asks once ------------------------------------------------------


@pytest.mark.django_db
def test_each_of_the_four_places_asks_once_for_a_notice(
    asked: Asked, api_client: ApiClient
) -> None:
    """protects=criterion C2-18 and decision 5 of the second round of
    repairs: a place that needs to know what stops a notice, or what the
    notice would be, asks once and acts on that one answer, so that the
    tables are read once and nothing recorded between two readings can
    make the second contradict the first;
    fails_when=`_drafted` is asked another number of times than once by
    the draft's reading, by the proposing of a notice, or by a manager's
    call of the command; another number of times than once by the
    reading of a violation that shows one proposed notice, or than twice
    by the reading of one that shows two; an asking is of another
    violation than the one in hand; or one of the five gives another
    answer than it gave before the repair: the fixture's second letter
    with its number, its digest and its photograph, a proposal by the
    Inspection agent, each proposed notice with that letter and a null
    refusal, and notice 2 made with that letter;
    no_claim=one violation of one home, with every asking answered by
    the function itself: that an answer which changes between two
    askings is no longer met is the next test's. A place that is refused
    is not counted here: it asked once before the repair as after it.
    """
    ground = _ground()
    company_id, violation_id = ground.place.company_id, ground.violation_id
    agent = ground.place.agent()
    manager = ground.place.manager()
    client = _signed_in(api_client, ground)
    counted: dict[str, int] = {}

    draft, counted["the draft's reading"] = asked.during(
        lambda: _the_draft(client, ground)
    )
    assert draft == _as_drafted(ground)

    proposing, counted["the proposing"] = asked.during(
        lambda: propose_notice(company_id, str(violation_id), DAY)
    )
    set_company(company_id)
    (proposed,) = notices_proposed(violation_id)
    assert proposing == Proposing(
        "proposed",
        f"notice 2 proposed for {SECOND_NOTICE_DATE}, to put right by "
        f"{SECOND_CURE_BY}, proposal {proposed.id}",
    )
    assert proposed.payload == ground.payload()

    one, counted["a violation's reading that shows one proposed notice"] = asked.during(
        lambda: _the_proposed(client, ground)
    )
    assert one == [_as_shown(ground, proposed.id, agent.name)]

    # A second proposal for the same two days, by another agent.
    second = ground.place.proposed(NOTICE, ground.payload())
    two, counted["a violation's reading that shows two"] = asked.during(
        lambda: _the_proposed(client, ground)
    )
    assert two == [
        _as_shown(ground, proposed.id, agent.name),
        _as_shown(ground, second, ANOTHER_AGENT),
    ]

    outcome, counted["the command"] = asked.during(
        lambda: run_command(NOTICE, ground.payload(), manager)
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    made = ViolationNotice.objects.get(violation_id=violation_id, number=2)
    assert (made.letter, made.photograph_id) == (
        SECOND_LETTER,
        UUID(ground.picture["id"]),
    )

    assert counted == {
        "the draft's reading": 1,
        "the proposing": 1,
        "a violation's reading that shows one proposed notice": 1,
        "a violation's reading that shows two": 2,
        "the command": 1,
    }
    # Every asking, those of the ground's own notice among them, was of
    # the one violation.
    assert set(asked.violations) == {violation_id}


# --- C2-19: an answer that changes after the one asking --------------------------------

PLACES = (
    "the draft's reading",
    "a violation's reading",
    "the command",
    "the proposing",
)


@pytest.mark.django_db
@pytest.mark.parametrize("asking", PLACES)
def test_a_notice_stopped_after_the_one_asking_is_answered_as_it_was_asked(
    asked: Asked, api_client: ApiClient, asking: str
) -> None:
    """protects=criterion C2-19: a closing recorded while a place is at
    work, after it asked what the notice would be, does not turn its
    answer into an error. The readings answer with the draft they read,
    the command makes the notice it asked for and the proposing proposes
    it;
    fails_when=with every asking of the violation's notice after the
    next given the code `closed`: the draft's reading answers anything
    but 200 with the fixture's second letter, its number, its digest and
    its photograph, or raises; the reading of the violation with one
    proposed notice answers anything but 200 with that notice, its
    letter and a null refusal, or raises; a manager's call of the
    command ends anything but `executed`, or stores another notice than
    number 2 with that letter; the proposing raises, or gives anything
    but `proposed` with the digest of that letter; or the place asked
    another number of times than once, so that the asking after it is
    not the first to be given `closed`;
    no_claim=the change is made by the test's own function in the place
    of `_drafted`, and no closing is recorded: that two transactions at
    one moment are kept apart is not shown here. Under the home's lock,
    which the command and the proposing hold, a closing cannot come
    between two askings, and a rule line or an amendment can; the code
    `closed` stands here for whatever stops a notice.
    """
    ground = _ground()
    company_id, violation_id = ground.place.company_id, ground.violation_id
    agent = ground.place.agent()
    manager = ground.place.manager()
    waits = (
        ground.place.proposed(NOTICE, ground.payload())
        if asking == "a violation's reading"
        else None
    )
    client = _signed_in(api_client, ground)

    # What the test needs of the draft is held: from here on the notice
    # is stopped for every asking after the next.
    asked.closed_after_the_next(violation_id)
    before = len(asked.violations)

    if asking == "the draft's reading":
        assert _the_draft(client, ground) == _as_drafted(ground)
    elif asking == "a violation's reading":
        assert waits is not None
        shown = _the_proposed(client, ground)
        assert shown == [_as_shown(ground, waits, ANOTHER_AGENT)]
    elif asking == "the command":
        outcome = run_command(NOTICE, ground.payload(), manager)
        assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
        made = ViolationNotice.objects.get(violation_id=violation_id, number=2)
        assert (made.letter, made.photograph_id, made.made_by_id) == (
            SECOND_LETTER,
            UUID(ground.picture["id"]),
            manager.id,
        )
    else:
        proposing = propose_notice(company_id, str(violation_id), DAY)
        set_company(company_id)
        (proposed,) = notices_proposed(violation_id)
        assert proposing == Proposing(
            "proposed",
            f"notice 2 proposed for {SECOND_NOTICE_DATE}, to put right by "
            f"{SECOND_CURE_BY}, proposal {proposed.id}",
        )
        assert proposed.payload == ground.payload()
        assert proposed.proposed_by_agent_id == agent.id

    # The place asked once, and the notice was indeed stopped after that:
    # the next asking is given `closed`.
    assert len(asked.violations) - before == 1
    violation = Violation.objects.get(pk=violation_id)
    assert rules._drafted(violation, DAY, CURE_BY) == "closed"


# --- C2-20: read from the files --------------------------------------------------------


def _hidden(inside: Path) -> bool:
    """Whether a path under the server's folder stands in a folder that
    is no part of the tree: one whose name begins with a full stop, or
    the interpreter's own folder of compiled files."""
    return any(
        part.startswith(".") or part == "__pycache__" for part in inside.parts[:-1]
    )


def _naming(tree: ast.AST, name: str) -> list[str]:
    """How a file's syntax names `name`, place by place, by the kind of
    its node: the name itself; an attribute of that name, read off
    anything; an import that takes it, under its own name or another; and
    a text that is that name and nothing more, by which `getattr` would
    reach it. A longer text or a comment that holds the letters is not
    among them."""
    kinds: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == name:
            kinds.append("Name")
        elif isinstance(node, ast.Attribute) and node.attr == name:
            kinds.append("Attribute")
        elif isinstance(node, ast.alias) and name in (node.name, node.asname):
            kinds.append("alias")
        elif isinstance(node, ast.Constant) and node.value == name:
            kinds.append("Constant")
    return kinds


def _product_files_naming(name: str) -> dict[str, list[str]]:
    """The files of the server outside a tests' folder, other than the
    one that holds the notice's functions, whose syntax names `name`: by
    their paths from the server's folder, each with how it names it."""
    found: dict[str, list[str]] = {}
    scanned = 0
    for path in sorted(SERVER.rglob("*.py")):
        inside = path.relative_to(SERVER)
        if _hidden(inside) or "tests" in inside.parts or inside.as_posix() == RULES:
            continue
        scanned += 1
        kinds = _naming(ast.parse(path.read_text(encoding="utf-8")), name)
        if kinds:
            found[inside.as_posix()] = kinds
    assert scanned > 300, scanned
    return found


def test_the_name_of_the_asking_that_went_stands_in_no_file_of_the_server() -> None:
    """protects=criterion C2-20, first half, and decision 5: the asking
    that gave a code alone is gone with its name, so that no file, no
    comment and no docstring sends a reader to a function that is not
    there, or brings the second asking back;
    fails_when=a file under `server/` other than this one holds the
    letters of the old name, in its code, in a comment or in a docstring;
    or fewer than a thousand files were read, so that the search did not
    reach the tree;
    no_claim=the files are read as bytes, whatever their kind. A folder
    whose name begins with a full stop and the interpreter's folders of
    compiled files are not read: a compiled file of the code before the
    repair still holds the name until it is made again. A name put
    together from parts is not found.
    """
    needle = OLD_NAME.encode()
    holding: list[str] = []
    scanned = 0
    for path in sorted(SERVER.rglob("*")):
        inside = path.relative_to(SERVER)
        if not path.is_file() or _hidden(inside) or path.samefile(__file__):
            continue
        scanned += 1
        if needle in path.read_bytes():
            holding.append(inside.as_posix())
    assert scanned > 1000, scanned
    assert holding == []
    # This file is the one that may hold it, and does.
    assert needle in Path(__file__).read_bytes()


def test_no_file_of_the_product_reaches_the_draft_but_through_the_one_asking() -> None:
    """protects=criterion C2-20, second half, and inspection rule 9 as
    this piece words it: `notice_draft`, which raises where something
    stops the notice, is kept for the tests that want a draft, and no
    file of the product calls it; the product asks `notice_or_refusal`,
    which gives the draft or the code in one answer;
    fails_when=a file of the server outside a tests' folder, other than
    inspections/rules.py, names `notice_draft` in its syntax: calls it,
    imports it, reads it off a module, or holds its name as a text by
    which it could be reached; inspections/rules.py no longer defines
    it, or does not define `notice_or_refusal`; or one of the three files
    of the four places, inspections/api.py, the command's and
    agents/follow.py, does not name `notice_or_refusal`;
    no_claim=the files are read on their syntax: a comment or a
    docstring that names the function is not held here, and a call put
    together at run time from parts of the name is not seen. How often a
    place asks is the first test's.
    """
    assert _product_files_naming("notice_draft") == {}

    module = ast.parse((SERVER / RULES).read_text(encoding="utf-8"))
    defined = {node.name for node in module.body if isinstance(node, ast.FunctionDef)}
    assert {"notice_draft", "notice_or_refusal", "_drafted"} <= defined

    # The search reads the three files of the four places, and each names
    # the one asking.
    assert set(_product_files_naming("notice_or_refusal")) >= {
        "agents/follow.py",
        "inspections/api.py",
        "inspections/commands/make_violation_notice.py",
    }
