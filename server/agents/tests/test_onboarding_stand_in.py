"""The stand-in for the onboarding agent's model
(docs/specs/m5-1-association-onboarding.md, "The stand-in"). It is held to
the answer key of the 50 made-up associations in
`onboarding/tests/test_made_up_world.py`, and to the demo's own association
in `world/tests/test_quillmere.py`.

No test here has a database, and none calls a model.
"""

import ast
from pathlib import Path

from agents import onboarding_stand_in as module
from agents.model import STAND_IN_MODEL
from agents.onboarding import NOTHING_FOUND, build_request, check_sheet
from agents.onboarding_stand_in import CLAUSES, StandInSheetReader
from agents.owner_reply import DocumentGiven, SectionGiven
from onboarding.rules import RULE_NAMES


def one_section(body: str) -> list[DocumentGiven]:
    return [DocumentGiven("d", "rules", "R", (SectionGiven("1", "Any", body, False),))]


def test_it_knows_a_clause_of_every_rule() -> None:
    """protects=the stand-in can answer each of the 34;
    fails_when=a rule has no clause;
    no_claim=the state is read by a pattern of its own.
    """
    assert {clause.rule for clause in CLAUSES} | {"state"} == set(RULE_NAMES)


def test_it_finds_nothing_in_a_text_worded_otherwise() -> None:
    """protects=a visitor's own text gives no answer rather than a wrong one;
    fails_when=an entry is given for one of these sentences;
    no_claim=a text that uses the world's own clause is read.
    """
    request = build_request(
        one_section(
            "Owners pay every month. A charge of $25.00 is added after ten days. "
            "Two dogs may be kept. The Association shall maintain the roofs."
        )
    )
    reply = StandInSheetReader().read(request)
    assert reply.reading is not None and reply.reading.found == []
    made = check_sheet(reply.reading, request)
    assert {answer.state for answer in made.answers} == {NOTHING_FOUND}


def test_a_figure_longer_than_any_bylaws_stops_nothing() -> None:
    """protects=a clause with a figure of 5,000 digits, which Python makes no
    number of, gives nothing, and the clause after it is read;
    fails_when=the stand-in raises, or gives a value for the long one;
    no_claim=no made-up document has such a figure.
    """
    long = "9" * 5_000
    request = build_request(
        one_section(
            f"We set a fine of ${long}.00 for a first violation. We give a grace "
            f"period of {long} days. We set a fine of $50.00 for a second violation."
        )
    )
    reply = StandInSheetReader().read(request)
    assert reply.reading is not None
    (found,) = reply.reading.found
    assert (found.rule, found.number) == ("fine_second_cents", 5_000)


def test_it_gives_the_sentence_after_a_colon_once() -> None:
    """protects=the text an amendment puts in a section's place is quoted
    from its own beginning, and once;
    fails_when=the sentence is given twice, or with the words before it;
    no_claim=nothing is said of a colon a small letter follows.
    """
    request = build_request(
        one_section(
            "Section 4.3 is replaced. As amended, it reads: The Association adds a "
            "late fee of $50.00 to each overdue assessment."
        )
    )
    reply = StandInSheetReader().read(request)
    assert (StandInSheetReader.model_id, reply.no_reply) == (STAND_IN_MODEL, None)
    assert reply.reading is not None
    (found,) = reply.reading.found
    assert (found.rule, found.number) == ("late_fee", 5_000)
    assert found.quotation == (
        "The Association adds a late fee of $50.00 to each overdue assessment."
    )


def test_it_imports_no_model_client() -> None:
    """protects=the everyday checks and a hosted copy cannot call a model by
    this module;
    fails_when=it imports one;
    no_claim=what the modules it names import is theirs.
    """
    tree = ast.parse(Path(module.__file__).read_text())
    imported = {
        node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    }
    assert imported == {
        *("collections.abc", "dataclasses"),
        *("agents.model", "agents.onboarding", "agents.quoting", "onboarding.rules"),
    }
