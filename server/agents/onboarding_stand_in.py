"""The stand-in for the onboarding agent's model: code that reads the
made-up documents and calls nothing
(docs/specs/m5-1-association-onboarding.md, "The stand-in").

It finds the made-up world's own clauses by pattern, in any section in force
of any document, and gives each sentence that holds one. So it reads every
made-up association and the demo's new one, and finds nothing in a text that
is worded otherwise.

What it returns is checked as a model's reply is. This module imports no
model client.
"""

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from agents.model import STAND_IN_MODEL
from agents.onboarding import FoundRead, ReaderReply, SheetModelRequest, SheetReading
from agents.quoting import sentences_of
from onboarding.rules import (
    CENTS,
    CHOICE,
    COUNT,
    DAYS,
    LEASE_RULE,
    MONTH,
    MONTH_NAMES,
    MONTHS,
    NO_RULE,
    PERCENT,
    POUNDS,
    SHORT_TERM_RULE,
    STATE_NAMES,
    YEARS,
    Value,
)

# No clause has a longer figure, and Python reads none of 4,300 digits.
_AMOUNT = r"\$([0-9,]{1,15}\.[0-9]{2})"
_NUMBER = r"([0-9]{1,12})"
_MONTH = rf"({'|'.join(MONTH_NAMES)})"


def _number(kind: str) -> Callable[[str], Value]:
    return lambda text: Value(kind, number=int(text))


def _cents(text: str) -> Value:
    return Value(CENTS, number=int(re.sub(r"[,.]", "", text)))


def _month(text: str) -> Value:
    return Value(MONTH, number=1 + MONTH_NAMES.index(text))


def _one_of(words: dict[str, str]) -> Callable[[str], Value]:
    return lambda text: Value(CHOICE, choice=words[text])


@dataclass(frozen=True)
class Clause:
    """A clause of the made-up documents: the rule it states, its pattern,
    and what its one group says."""

    rule: str
    pattern: re.Pattern[str]
    value: Callable[[str], Value]


def _clause(rule: str, pattern: str, value: Callable[[str], Value]) -> Clause:
    return Clause(rule, re.compile(rf"(?<!\w){pattern}(?!\w)"), value)


def _none(rule: str, pattern: str) -> Clause:
    return _clause(rule, f"(no rule) on {pattern}", lambda _: Value(NO_RULE))


_PARTIES = _one_of({"Association": "association", "owner of the home": "owner"})
_UPKEEP = {
    "roofs": "the roofs are maintained",
    "exterior_walls": "the exterior walls are maintained",
    "windows_and_doors": "the windows and doors are maintained",
    "balconies_and_patios": "the balconies and patios are maintained",
    "plumbing_within_a_home": "plumbing within a home is maintained",
    "plumbing_serving_several_homes": "plumbing serving several homes is maintained",
    "heating_and_cooling": "heating and cooling equipment is maintained",
    "lot_landscaping": "the landscaping of a lot is maintained",
    "common_areas": "the upkeep of the common areas is carried out",
}

CLAUSES: tuple[Clause, ...] = (
    _clause(
        "assessment_frequency",
        "assessments are due each (month|quarter|year)",
        _one_of({"month": "monthly", "quarter": "quarterly", "year": "annual"}),
    ),
    _clause("late_fee", f"a late fee of {_AMOUNT}", _cents),
    _clause(
        "late_fee",
        f"a late fee of {_NUMBER} percent of the overdue amount",
        _number(PERCENT),
    ),
    _clause("late_fee_grace_days", f"a grace period of {_NUMBER} days", _number(DAYS)),
    _clause(
        "overdue_interest_percent",
        f"interest at {_NUMBER} percent a year on an overdue amount",
        _number(PERCENT),
    ),
    _clause(
        "overdue_interest_percent",
        "(no) interest on an overdue amount",
        lambda _: Value(PERCENT, number=0),
    ),
    _clause(
        "special_assessment_board_limit_percent",
        f"special assessments of up to {_NUMBER} percent of the annual budget",
        _number(PERCENT),
    ),
    _clause("annual_meeting_month", f"the annual meeting is held in {_MONTH}", _month),
    _clause("fiscal_year_start_month", f"the fiscal year begins in {_MONTH}", _month),
    _clause(
        "meeting_notice_days",
        f"written notice of a meeting at least {_NUMBER} days before it",
        _number(DAYS),
    ),
    _clause(
        "quorum_percent",
        f"a quorum of {_NUMBER} percent of the owners",
        _number(PERCENT),
    ),
    _clause(
        "amendment_vote_percent",
        f"the approval of {_NUMBER} percent of all owners",
        _number(PERCENT),
    ),
    _clause("board_size", f"a board of {_NUMBER} directors", _number(COUNT)),
    _clause(
        "board_term_years",
        f"a term of {_NUMBER} years? for each director",
        _number(YEARS),
    ),
    _clause(
        "pet_limit",
        f"limit the number of pets kept in a home to {_NUMBER}",
        _number(COUNT),
    ),
    _none("pet_limit", "the number of pets kept in a home"),
    _clause(
        "pet_weight_limit_lbs",
        f"limit the weight of a pet to {_NUMBER} pounds",
        _number(POUNDS),
    ),
    _none("pet_weight_limit_lbs", "the weight of a pet"),
    _clause(
        "rental_cap_percent",
        (
            f"limits the homes that may be leased at one time to {_NUMBER} percent "
            "of all homes"
        ),
        _number(PERCENT),
    ),
    _none("rental_cap_percent", "the number of homes that may be leased"),
    _clause(
        LEASE_RULE,
        f"sets the shortest term of a lease at {_NUMBER} months",
        _number(MONTHS),
    ),
    _none(LEASE_RULE, "the term of a lease"),
    _clause(
        SHORT_TERM_RULE,
        "(prohibits|allows) short-term rentals",
        _one_of({"prohibits": "prohibited", "allows": "allowed"}),
    ),
    _none(SHORT_TERM_RULE, "short-term rentals"),
    _clause("fine_first_cents", f"a fine of {_AMOUNT} for a first violation", _cents),
    _clause("fine_second_cents", f"a fine of {_AMOUNT} for a second violation", _cents),
    _clause(
        "fine_later_cents", f"a fine of {_AMOUNT} for each later violation", _cents
    ),
    _clause(
        "hearing_notice_days",
        f"written notice of a hearing at least {_NUMBER} days before it",
        _number(DAYS),
    ),
    _clause(
        "architectural_response_days",
        f"a written decision within {_NUMBER} days",
        _number(DAYS),
    ),
    _clause(
        "architectural_no_response",
        (
            "a request the committee fails to answer in time is treated as "
            "(approved|denied)"
        ),
        _one_of({"approved": "approved", "denied": "denied"}),
    ),
    *(
        _clause(
            f"maintenance_{part}",
            f"{words} by the (Association|owner of the home)",
            _PARTIES,
        )
        for part, words in _UPKEEP.items()
    ),
    _clause("unit_count", f"a total of {_NUMBER} homes", _number(COUNT)),
)

# The state stands in the section that says where the property lies, after
# the city.
_LOCATION = re.compile(
    rf"\b(?:lies|located|community) in [^,.;]+, ({'|'.join(STATE_NAMES.values())})\b"
)
_STATE_CODES = {name: code for code, name in STATE_NAMES.items()}


def _own_sentences(body: str) -> Iterator[str]:
    """The sentences of a section. Where one begins after a colon inside
    another, as the text of an amendment does, only the inner one is
    given."""
    sentences = sentences_of(body)
    for place, sentence in enumerate(sentences):
        following = sentences[place + 1 : place + 2]
        if not (following and sentence.endswith(following[0])):
            yield sentence


def stand_in_reading(request: SheetModelRequest) -> SheetReading:
    """Every sentence in force that holds one of the made-up documents'
    clauses, once for each clause it holds."""
    found: list[FoundRead] = []
    for document in request.documents:
        for section in document.sections:
            for sentence in _own_sentences(section.body):
                made = [
                    (clause.rule, clause.value(match[1]))
                    for clause in CLAUSES
                    for match in clause.pattern.finditer(sentence)
                ]
                if place := _LOCATION.search(sentence):
                    code = _STATE_CODES[place[1]]
                    made.append(("state", Value(CHOICE, choice=code)))
                found += [
                    FoundRead.model_validate(
                        {
                            "rule": rule,
                            "document": document.reference,
                            "section": section.number,
                            "quotation": sentence,
                            "kind": value.kind,
                            "number": value.number,
                            "choice": value.choice,
                        }
                    )
                    for rule, value in made
                ]
    return SheetReading(found=found)


class StandInSheetReader:
    """Calls nothing. It exists so that the everyday checks, the demo and a
    hosted copy cost nothing."""

    model_id = STAND_IN_MODEL

    def read(self, request: SheetModelRequest) -> ReaderReply:
        return ReaderReply(reading=stand_in_reading(request), no_reply=None)
