"""Writes the governing documents of every association of the synthetic
world, and the answer key that says where each fact is written.

It is part of the synthetic world's code and keeps its rules: integer
arithmetic only, no random call but randrange, no set, no clock, and a
stream of its own, random.Random(seed + DOCUMENTS_SEED_OFFSET), so that no
draw of the four older streams moves. It reads world.json and changes
nothing but its own two files.

The rules are those of "The world's documents" in
docs/specs/m2-1-governing-documents.md. First every association, in key
order, takes the 45 draws of `DRAWS`, in that order. Only then does every
association, again in key order, take one draw of `randrange(3)` for each
entry of `SECTIONS`, which chooses the wording of that section. So no fact
depends on how many sections there are. Every draw is taken for every
association, whatever its kind and whether or not the result is used.

The documents are made up. They are written for this project in plain
English, follow no state's law and are not legal texts.
"""

import hashlib
import json
import random
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from world import params
from world.generator import WORLD_FILE, dump_line

Json = dict[str, Any]

DOCUMENTS_FILE = "documents.jsonl"
FACTS_FILE = "document-facts.jsonl"
# Written by load_documents. A new pair of files makes it stale.
REPORT_FILE = "documents-report.json"
DOCUMENT_TEMPLATE_DIR = Path(__file__).parent / "templates" / "documents"

# The two files for seed 1 at full scale, as the builder reported them.
DOCUMENTS_SHA256 = "276637cf6b2ccaabe99df3675e576621db832d00aa7dde49876fff476377e4d1"
FACTS_SHA256 = "e23e3cb3f931a91e1fe206ae8378b4b80d4186d804b7cbc09c14bb765519e3bd"
PINNED_SEED = 1
PINNED_SCALE = "full"

# The six kinds of document, in the order an association's documents are
# written in. An amendment comes last.
DOCUMENT_KINDS = (
    "declaration",
    "bylaws",
    "rules",
    "insurance_summary",
    "reserve_study",
    "amendment",
)
AMENDMENT = "amendment"
ASSOCIATION_KINDS = ("hoa", "condo", "townhome")

MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
# A state is written by its full name.
STATE_NAMES = {"FL": "Florida", "TX": "Texas", "CA": "California"}

# --- The draws ----------------------------------------------------------------

# The 45 draws of one association, in order: a name and the bound given to
# randrange. Row 28 of the spec's table is the two insurer draws and row 33
# the six component draws.
DRAWS = (
    ("year_built", 45),
    ("late_fee_grace_days", 3),
    ("late_fee", 5),
    ("overdue_interest_percent", 5),
    ("pet_limit", 5),
    ("pet_weight_limit_lbs", 5),
    ("rental_cap_percent", 6),
    ("minimum_lease_months", 4),
    ("short_term_rentals", 4),
    ("quorum_percent", 5),
    ("annual_meeting_month", 12),
    ("meeting_notice_days", 4),
    ("board_term_years", 3),
    ("amendment_vote_percent", 3),
    ("special_assessment_board_limit_percent", 3),
    ("architectural_response_days", 3),
    ("architectural_no_response", 2),
    ("fine_first_cents", 3),
    ("hearing_notice_days", 2),
    ("windows_and_doors", 2),
    ("balconies_and_patios", 2),
    ("roofs", 2),
    ("property_coverage", 20_000_001),
    ("property_deductible_cents", 4),
    ("liability_coverage_cents", 2),
    ("fidelity_months", 2),
    ("flood_zone", 100),
    ("insurer_name", 8),
    ("insurer_kind", 6),
    ("policy_renewal_month", 12),
    ("reserve_study_year", 4),
    ("percent_funded", 61),
    ("recommended_contribution_percent", 41),
    ("roofing_life", 25),
    ("roofing_cost", 500_001),
    ("painting_life", 25),
    ("painting_cost", 120_001),
    ("paving_life", 25),
    ("paving_cost", 200_001),
    ("commercial_space_percent", 6),
    ("pending_litigation", 100),
    ("developer_turnover_year", 4),
    ("amended", 100),
    ("amended_fact", 4),
    ("amended_year", 9),
)
# Every wording draw has this bound, however many wordings a section has.
WORDING_DRAW = 3

# What a draw chooses from. None means that the documents set no rule.
FIRST_YEAR_BUILT = 1975
GRACE_DAYS = (10, 15, 30)
LATE_FEES: tuple[Json, ...] = (
    {"kind": "flat", "cents": 2_500},
    {"kind": "flat", "cents": 3_500},
    {"kind": "flat", "cents": 5_000},
    {"kind": "percent", "percent": 5},
    {"kind": "percent", "percent": 10},
)
INTEREST_PERCENTS = (0, 6, 10, 12, 18)
PET_LIMITS = (None, 2, 2, 3, 4)
PET_WEIGHT_LIMITS = (None, None, 25, 40, 75)
RENTAL_CAPS = (None, None, 10, 15, 20, 25)
MINIMUM_LEASE_MONTHS = (None, 6, 12, 12)
SHORT_TERM_RENTALS = ("prohibited", "prohibited", "allowed", None)
QUORUM_PERCENTS = (10, 20, 25, 30, 51)
MEETING_NOTICE_DAYS = (10, 14, 21, 30)
BOARD_TERM_YEARS = (1, 2, 3)
AMENDMENT_VOTE_PERCENTS = (51, 67, 75)
SPECIAL_ASSESSMENT_LIMITS = (5, 10, 20)
ARCHITECTURAL_RESPONSE_DAYS = (30, 45, 60)
ARCHITECTURAL_NO_RESPONSE = ("approved", "denied")
FIRST_FINES_CENTS = (2_500, 5_000, 10_000)
HEARING_NOTICE_DAYS = (10, 14)
MAINTAINERS = ("association", "owner")
# Property coverage for each unit: this much and the draw on top. An `hoa`
# insures its common property only, a tenth of that.
PROPERTY_COVERAGE_BASE_CENTS = 15_000_000
HOA_COVERAGE_DIVISOR = 10
PROPERTY_DEDUCTIBLES_CENTS = (500_000, 1_000_000, 2_500_000, 5_000_000)
LIABILITY_COVERAGES_CENTS = (100_000_000, 200_000_000)
FIDELITY_MONTHS = (3, 6)
# Fidelity coverage is rounded up to a whole 10,000 dollars.
FIDELITY_STEP_CENTS = 1_000_000
FLOOD_ZONE_BELOW = 30
INSURER_NAMES = (
    "Alderwick",
    "Brambleton",
    "Corvane",
    "Dunmere",
    "Elmhollow",
    "Fenwright",
    "Garrowby",
    "Halvering",
)
INSURER_KINDS = ("Casualty", "Indemnity", "Assurance", "Surety", "Property", "General")
INSURER_SUFFIX = "Mutual"
# The year a policy is renewed in, and the year it then runs out in.
POLICY_YEAR = 2026
POLICY_EXPIRES_YEAR = 2027
FIRST_RESERVE_STUDY_YEAR = 2021
RESERVE_STUDY_MONTH = 7
FIRST_PERCENT_FUNDED = 35
FIRST_CONTRIBUTION_PERCENT = 90
# The three components of a reserve study, each with the cents of its
# replacement cost for each unit: this much and the draw on top.
COMPONENTS = (("roofing", 300_000), ("painting", 60_000), ("paving", 80_000))
COMMERCIAL_SPACE_PERCENTS = (0, 0, 0, 5, 10, 20)
LITIGATION_BELOW = 12
AMENDED_BELOW = 30
# The four facts an amendment can change, each with the table its drawn
# value came from.
AMENDABLE: tuple[tuple[str, tuple[Any, ...]], ...] = (
    ("rental_cap_percent", RENTAL_CAPS),
    ("late_fee", LATE_FEES),
    ("minimum_lease_months", MINIMUM_LEASE_MONTHS),
    ("quorum_percent", QUORUM_PERCENTS),
)
AMENDABLE_FACTS = tuple(name for name, _ in AMENDABLE)
FIRST_AMENDED_YEAR = 2015
# An amendment is dated at least this many years after the homes were built.
AMENDED_AFTER_YEARS = 2

# --- The facts ------------------------------------------------------------------

# The nine parts of a home or of the property that somebody maintains, in
# the order of the declaration's sections. Each is a fact named
# `maintenance_<part>`.
MAINTENANCE_PARTS = (
    "roofs",
    "exterior_walls",
    "windows_and_doors",
    "balconies_and_patios",
    "plumbing_within_a_home",
    "plumbing_serving_several_homes",
    "heating_and_cooling",
    "lot_landscaping",
    "common_areas",
)
# What the kind of association decides. A part that is not listed is the
# owner's, unless a draw decides it.
ASSOCIATION_MAINTAINS = {
    "hoa": ("common_areas",),
    "condo": (
        "roofs",
        "exterior_walls",
        "plumbing_serving_several_homes",
        "lot_landscaping",
        "common_areas",
    ),
    "townhome": (
        "exterior_walls",
        "plumbing_serving_several_homes",
        "common_areas",
    ),
}
# The parts a draw decides, by kind: the part and the name of its draw.
DRAWN_MAINTENANCE = {
    "hoa": (),
    "condo": (
        ("windows_and_doors", "windows_and_doors"),
        ("balconies_and_patios", "balconies_and_patios"),
    ),
    "townhome": (
        ("windows_and_doors", "windows_and_doors"),
        ("balconies_and_patios", "balconies_and_patios"),
        ("roofs", "roofs"),
    ),
}

# The two facts no document states: the right answer is "the documents do
# not say".
UNSTATED_FACTS = ("pending_litigation", "developer_turnover_year")
# The four facts written in many places. Their sources are every section
# their text is found in.
WIDESPREAD_FACTS = ("name", "city", "state", "kind")
# The five facts that can be none, each with what a section then says of
# its subject: only that the document sets no rule on it.
NO_RULE_TEXTS = {
    "pet_limit": "set no rule on the number of pets kept in a home",
    "pet_weight_limit_lbs": "set no rule on the weight of a pet",
    "rental_cap_percent": "sets no rule on the number of homes that may be leased",
    "minimum_lease_months": "sets no rule on the term of a lease",
    "short_term_rentals": "sets no rule on short-term rentals",
}

# Every fact of the answer key, 57 of them.
FACT_NAMES = (
    *WIDESPREAD_FACTS,
    "unit_count",
    "year_built",
    "commercial_space_percent",
    "assessment_frequency",
    "late_fee_grace_days",
    "late_fee",
    "overdue_interest_percent",
    "special_assessment_board_limit_percent",
    *(f"maintenance_{part}" for part in MAINTENANCE_PARTS),
    "rental_cap_percent",
    "minimum_lease_months",
    "short_term_rentals",
    "architectural_response_days",
    "architectural_no_response",
    "amendment_vote_percent",
    "annual_meeting_month",
    "meeting_notice_days",
    "quorum_percent",
    "board_size",
    "board_term_years",
    "fiscal_year_start_month",
    "pet_limit",
    "pet_weight_limit_lbs",
    "fine_first_cents",
    "fine_second_cents",
    "fine_later_cents",
    "hearing_notice_days",
    "insurer",
    "policy_expires",
    "property_coverage_cents",
    "property_deductible_cents",
    "liability_coverage_cents",
    "fidelity_coverage_cents",
    "flood_zone",
    "reserve_study_year",
    *(
        f"{component}_{figure}"
        for component, _ in COMPONENTS
        for figure in ("remaining_life_years", "replacement_cost_cents")
    ),
    "percent_funded",
    "recommended_annual_contribution_cents",
    *UNSTATED_FACTS,
)


class DocumentsError(Exception):
    """The documents cannot be built or read, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Formats ----------------------------------------------------------------------


def dollars(cents: int) -> str:
    """An amount as a document writes it: `$35.00`, `$1,250.00`."""
    return f"${cents // 100:,}.{cents % 100:02d}"


def first_of(year: int, month: int) -> str:
    """The first day of a month, written YYYY-MM-DD."""
    return f"{year:04d}-{month:02d}-01"


def found(clause: str, text: str) -> bool:
    """Whether `clause` stands in `text` with no letter or digit straight
    before it or after it. This is what "found" means in the spec."""
    start = text.find(clause)
    while start != -1:
        end = start + len(clause)
        before = text[start - 1] if start > 0 else " "
        after = text[end] if end < len(text) else " "
        if not before.isalnum() and not after.isalnum():
            return True
        start = text.find(clause, start + 1)
    return False


def _years(count: int) -> str:
    return f"{count} year" if count == 1 else f"{count} years"


def _maintained_by(subject: str) -> Callable[[Any], str]:
    """The clause of a maintenance fact: who keeps `subject` up."""

    def clause(value: Any) -> str:
        return f"{subject} {_MAINTAINER_WORDS[value]}"

    return clause


_MAINTAINER_WORDS = {
    "association": "by the Association",
    "owner": "by the owner of the home",
}
_FREQUENCY_WORDS = {"monthly": "month", "quarterly": "quarter", "annual": "year"}
_SHORT_TERM_WORDS = {"prohibited": "prohibits", "allowed": "allows"}


def _late_fee(value: Any) -> str:
    if value["kind"] == "flat":
        return f"a late fee of {dollars(value['cents'])}"
    return f"a late fee of {value['percent']} percent of the overdue amount"


def _interest(value: Any) -> str:
    if value == 0:
        return "no interest on an overdue amount"
    return f"interest at {value} percent a year on an overdue amount"


def _commercial_space(value: Any) -> str:
    if value == 0:
        return "no commercial space"
    return f"commercial space making up {value} percent of the floor area"


def _flood_zone(value: Any) -> str:
    if value:
        return "the property lies inside a mapped flood zone"
    return "the property lies outside every mapped flood zone"


def _policy_expires(value: Any) -> str:
    year, month, day = (int(part) for part in value.split("-"))
    return f"the current policy expires on {MONTH_NAMES[month - 1]} {day}, {year}"


def _component_clauses(component: str) -> dict[str, Callable[[Any], str]]:
    return {
        f"{component}_remaining_life_years": lambda value: (
            f"a remaining life of {_years(value)} for {component}"
        ),
        f"{component}_replacement_cost_cents": lambda value: (
            f"a replacement cost of {dollars(value)} for {component}"
        ),
    }


# The clause each stated fact's value is written with: a run of words that
# names the fact's subject and its value. No clause of one fact is found in
# a clause of another, and no two values of one fact share a clause.
_CLAUSES: dict[str, Callable[[Any], str]] = {
    "name": str,
    "city": str,
    "state": lambda value: STATE_NAMES[value],
    "kind": lambda value: params.KIND_SUFFIX[value],
    "unit_count": lambda value: f"a total of {value} homes",
    "year_built": lambda value: f"construction completed in {value}",
    "commercial_space_percent": _commercial_space,
    "assessment_frequency": lambda value: (
        f"assessments are due each {_FREQUENCY_WORDS[value]}"
    ),
    "late_fee_grace_days": lambda value: f"a grace period of {value} days",
    "late_fee": _late_fee,
    "overdue_interest_percent": _interest,
    "special_assessment_board_limit_percent": lambda value: (
        f"special assessments of up to {value} percent of the annual budget "
        "without a vote of the owners"
    ),
    "maintenance_roofs": _maintained_by("the roofs are maintained"),
    "maintenance_exterior_walls": _maintained_by("the exterior walls are maintained"),
    "maintenance_windows_and_doors": _maintained_by(
        "the windows and doors are maintained"
    ),
    "maintenance_balconies_and_patios": _maintained_by(
        "the balconies and patios are maintained"
    ),
    "maintenance_plumbing_within_a_home": _maintained_by(
        "plumbing within a home is maintained"
    ),
    "maintenance_plumbing_serving_several_homes": _maintained_by(
        "plumbing serving several homes is maintained"
    ),
    "maintenance_heating_and_cooling": _maintained_by(
        "heating and cooling equipment is maintained"
    ),
    "maintenance_lot_landscaping": _maintained_by(
        "the landscaping of a lot is maintained"
    ),
    "maintenance_common_areas": _maintained_by(
        "the upkeep of the common areas is carried out"
    ),
    "rental_cap_percent": lambda value: (
        f"limits the homes that may be leased at one time to {value} percent "
        "of all homes"
    ),
    "minimum_lease_months": lambda value: (
        f"sets the shortest term of a lease at {value} months"
    ),
    "short_term_rentals": lambda value: (
        f"{_SHORT_TERM_WORDS[value]} short-term rentals"
    ),
    "architectural_response_days": lambda value: (
        f"a written decision within {value} days"
    ),
    "architectural_no_response": lambda value: (
        f"a request the committee fails to answer in time is treated as {value}"
    ),
    "amendment_vote_percent": lambda value: (
        f"the approval of {value} percent of all owners"
    ),
    "annual_meeting_month": lambda value: (
        f"the annual meeting is held in {MONTH_NAMES[value - 1]}"
    ),
    "meeting_notice_days": lambda value: (
        f"written notice of a meeting at least {value} days before it"
    ),
    "quorum_percent": lambda value: f"a quorum of {value} percent of the owners",
    "board_size": lambda value: f"a board of {value} directors",
    "board_term_years": lambda value: f"a term of {_years(value)} for each director",
    "fiscal_year_start_month": lambda value: (
        f"the fiscal year begins in {MONTH_NAMES[value - 1]}"
    ),
    "pet_limit": lambda value: f"limit the number of pets kept in a home to {value}",
    "pet_weight_limit_lbs": lambda value: (
        f"limit the weight of a pet to {value} pounds"
    ),
    "fine_first_cents": lambda value: (
        f"a fine of {dollars(value)} for a first violation"
    ),
    "fine_second_cents": lambda value: (
        f"a fine of {dollars(value)} for a second violation"
    ),
    "fine_later_cents": lambda value: (
        f"a fine of {dollars(value)} for each later violation"
    ),
    "hearing_notice_days": lambda value: (
        f"written notice of a hearing at least {value} days before it"
    ),
    "insurer": lambda value: f"insured by {value}",
    "policy_expires": _policy_expires,
    "property_coverage_cents": lambda value: f"property coverage of {dollars(value)}",
    "property_deductible_cents": lambda value: (
        f"a property deductible of {dollars(value)}"
    ),
    "liability_coverage_cents": lambda value: f"liability coverage of {dollars(value)}",
    "fidelity_coverage_cents": lambda value: f"fidelity coverage of {dollars(value)}",
    "flood_zone": _flood_zone,
    "reserve_study_year": lambda value: f"a reserve study completed in {value}",
    **{
        name: clause
        for component, _ in COMPONENTS
        for name, clause in _component_clauses(component).items()
    },
    "percent_funded": lambda value: f"the reserve fund is {value} percent funded",
    "recommended_annual_contribution_cents": lambda value: (
        f"a recommended yearly contribution of {dollars(value)}"
    ),
}


def fact_text(name: str, value: Any) -> str:
    """The clause the value of a fact is written with, such as "a grace
    period of 15 days". The templates use it and the key carries it, so that
    a fact can be found in its section.

    Raises ValueError for a fact that no document states, for a value of
    none, which has no clause, and for a name or a value that is not a
    fact's.
    """
    if name in UNSTATED_FACTS:
        raise ValueError(f"no document states {name}")
    if value is None:
        raise ValueError(f"a {name} of none has no clause")
    clause = _CLAUSES.get(name)
    if clause is None:
        raise ValueError(f"{name!r} is not a fact")
    try:
        return clause(value)
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError(f"{value!r} is not a value of {name}") from exc


def no_rule_text(name: str) -> str:
    """What a section says of a fact that is none: that the document sets
    no rule on its subject. Raises ValueError for a fact that always has a
    value."""
    if name not in NO_RULE_TEXTS:
        raise ValueError(f"{name} is never none")
    return NO_RULE_TEXTS[name]


# --- The sections -----------------------------------------------------------------


@dataclass(frozen=True)
class Section:
    """One section an association can have: where it stands, the template
    file its wordings are in, and the facts it states.

    The amendment's entry has no number and no heading of its own: it takes
    those of the section it replaces, and its template is the one of the
    amended fact.
    """

    document: str
    number: str
    heading: str
    template: str
    facts: tuple[str, ...] = ()
    # Placeholders that every wording must hold besides the facts.
    holds: tuple[str, ...] = ()
    # The kinds of association that have it.
    kinds: tuple[str, ...] = ASSOCIATION_KINDS


def _articles(
    document: str,
    articles: tuple[tuple[str, tuple[tuple[str, str, tuple[str, ...]], ...]], ...],
) -> list[Section]:
    """The sections of a document numbered `article.section`: each heading
    is the article's name, a colon, a space and the section's own subject."""
    sections = []
    for article_number, (article, entries) in enumerate(articles, start=1):
        for section_number, (subject, template, facts) in enumerate(entries, start=1):
            sections.append(
                Section(
                    document=document,
                    number=f"{article_number}.{section_number}",
                    heading=f"{article}: {subject}",
                    template=f"{document}_{template}",
                    facts=facts,
                    holds=(
                        WIDESPREAD_PLACEHOLDERS
                        if (document, template) == LOCATION_TEMPLATE
                        else ()
                    ),
                )
            )
    return sections


def _numbered(
    document: str,
    prefix: str,
    entries: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...],
) -> list[Section]:
    """The sections of a document numbered 1 upward, one for each heading."""
    return [
        Section(
            document=document,
            number=str(number),
            heading=heading,
            template=f"{prefix}_{template}",
            facts=facts,
            kinds=kinds,
        )
        for number, (heading, template, facts, kinds) in enumerate(entries, start=1)
    ]


# What a template may hold besides its facts: the association's name, its
# city and its state's full name.
WIDESPREAD_PLACEHOLDERS = ("name", "city", "state")
# The amendment's template also holds the number of the section it replaces.
SECTION_PLACEHOLDER = "section"
# The one section whose every wording holds all three, and so all four
# facts: the name tells the kind.
LOCATION_TEMPLATE = ("declaration", "location")

_ALL = ASSOCIATION_KINDS

# Every section any association can have, in document order: the fixed list
# the wording draws are taken for. A section an association does not have
# still takes its draw.
SECTIONS: tuple[Section, ...] = (
    *_articles(
        "declaration",
        (
            ("Definitions", (("Terms", "terms", ()),)),
            (
                "The Property",
                (
                    ("Name and Location", "location", ()),
                    ("Homes", "homes", ("unit_count",)),
                    ("Construction", "construction", ("year_built",)),
                    (
                        "Commercial Space",
                        "commercial_space",
                        ("commercial_space_percent",),
                    ),
                ),
            ),
            (
                "Membership and Voting",
                (("Members", "members", ()), ("Votes", "votes", ())),
            ),
            (
                "Assessments",
                (
                    (
                        "Regular Assessments",
                        "regular_assessments",
                        ("assessment_frequency",),
                    ),
                    ("Grace Period", "grace_period", ("late_fee_grace_days",)),
                    ("Late Fees", "late_fees", ("late_fee",)),
                    ("Interest", "interest", ("overdue_interest_percent",)),
                    (
                        "Special Assessments",
                        "special_assessments",
                        ("special_assessment_board_limit_percent",),
                    ),
                ),
            ),
            (
                "Maintenance",
                (
                    ("Roofs", "roofs", ("maintenance_roofs",)),
                    (
                        "Exterior Walls",
                        "exterior_walls",
                        ("maintenance_exterior_walls",),
                    ),
                    (
                        "Windows and Doors",
                        "windows_and_doors",
                        ("maintenance_windows_and_doors",),
                    ),
                    (
                        "Balconies and Patios",
                        "balconies_and_patios",
                        ("maintenance_balconies_and_patios",),
                    ),
                    (
                        "Plumbing Within a Home",
                        "plumbing_within_a_home",
                        ("maintenance_plumbing_within_a_home",),
                    ),
                    (
                        "Plumbing Serving Several Homes",
                        "plumbing_serving_several_homes",
                        ("maintenance_plumbing_serving_several_homes",),
                    ),
                    (
                        "Heating and Cooling",
                        "heating_and_cooling",
                        ("maintenance_heating_and_cooling",),
                    ),
                    (
                        "Landscaping of a Lot",
                        "landscaping_of_a_lot",
                        ("maintenance_lot_landscaping",),
                    ),
                    ("Common Areas", "common_areas", ("maintenance_common_areas",)),
                ),
            ),
            (
                "Use Restrictions",
                (
                    ("Residential Use", "residential_use", ()),
                    ("Leasing Cap", "leasing_cap", ("rental_cap_percent",)),
                    ("Lease Term", "lease_term", ("minimum_lease_months",)),
                    (
                        "Short-Term Rentals",
                        "short_term_rentals",
                        ("short_term_rentals",),
                    ),
                ),
            ),
            (
                "Architectural Control",
                (
                    (
                        "Review of Requests",
                        "review_of_requests",
                        ("architectural_response_days",),
                    ),
                    (
                        "Requests Left Unanswered",
                        "unanswered_requests",
                        ("architectural_no_response",),
                    ),
                ),
            ),
            ("Insurance", (("Coverage Carried", "coverage", ()),)),
            ("Enforcement", (("Remedies", "remedies", ()),)),
            (
                "Amendment",
                (("Vote Required", "vote_required", ("amendment_vote_percent",)),),
            ),
            ("General Provisions", (("Severability and Notices", "general", ()),)),
        ),
    ),
    *_articles(
        "bylaws",
        (
            ("Name and Offices", (("Name and Office", "name_and_office", ()),)),
            (
                "Meetings of Owners",
                (
                    ("Annual Meeting", "annual_meeting", ("annual_meeting_month",)),
                    ("Notice", "notice", ("meeting_notice_days",)),
                    ("Quorum", "quorum", ("quorum_percent",)),
                ),
            ),
            (
                "Board of Directors",
                (
                    ("Number of Directors", "number_of_directors", ("board_size",)),
                    ("Terms", "terms", ("board_term_years",)),
                ),
            ),
            ("Officers", (("Offices", "offices", ()),)),
            (
                "Fiscal Matters",
                (
                    ("Fiscal Year", "fiscal_year", ("fiscal_year_start_month",)),
                    ("Budget", "budget", ()),
                ),
            ),
            ("Records", (("Books and Records", "records", ()),)),
            ("Amendment", (("Changing the Bylaws", "amendment", ()),)),
        ),
    ),
    *_numbered(
        "rules",
        "rules",
        (
            ("Pets", "pets", ("pet_limit", "pet_weight_limit_lbs"), _ALL),
            ("Parking", "parking", (), _ALL),
            ("Trash", "trash", (), _ALL),
            ("Quiet Hours", "quiet_hours", (), _ALL),
            ("Pool", "pool", (), _ALL),
            ("Leasing", "leasing", (), _ALL),
            ("Architectural Requests", "architectural_requests", (), _ALL),
            (
                "Fines",
                "fines",
                (
                    "fine_first_cents",
                    "fine_second_cents",
                    "fine_later_cents",
                    "hearing_notice_days",
                ),
                _ALL,
            ),
            ("Moving", "moving", (), ("condo",)),
        ),
    ),
    *_numbered(
        "insurance_summary",
        "insurance",
        (
            ("Insurer", "insurer", ("insurer", "policy_expires"), _ALL),
            (
                "Property",
                "property",
                ("property_coverage_cents", "property_deductible_cents"),
                _ALL,
            ),
            ("Liability", "liability", ("liability_coverage_cents",), _ALL),
            ("Fidelity", "fidelity", ("fidelity_coverage_cents",), _ALL),
            ("Flood", "flood", ("flood_zone",), _ALL),
            ("Owners' Own Insurance", "owners", (), _ALL),
        ),
    ),
    *_numbered(
        "reserve_study",
        "reserve",
        (
            ("The Study", "study", ("reserve_study_year",), _ALL),
            *(
                (
                    component.capitalize(),
                    component,
                    (
                        f"{component}_remaining_life_years",
                        f"{component}_replacement_cost_cents",
                    ),
                    _ALL,
                )
                for component, _ in COMPONENTS
            ),
            (
                "Funding",
                "funding",
                ("percent_funded", "recommended_annual_contribution_cents"),
                _ALL,
            ),
        ),
    ),
    # One entry, whichever fact is amended.
    Section(document=AMENDMENT, number="", heading="", template=AMENDMENT),
)

# Where each stated fact is written: the one section that holds its clause.
FACT_SECTIONS: dict[str, Section] = {
    fact: section for section in SECTIONS for fact in section.facts
}

_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


def template_names(section: Section) -> list[str]:
    """The template files of a section: one, or for the amendment's entry
    one for each fact an amendment can change."""
    if section.document == AMENDMENT:
        return [f"{section.template}_{fact}" for fact in AMENDABLE_FACTS]
    return [section.template]


def _allowed_placeholders(
    section: Section, template: str
) -> tuple[list[str], list[str]]:
    """What every wording of a template must hold, and what it may hold
    besides."""
    if section.document == AMENDMENT:
        fact = template.removeprefix(f"{section.template}_")
        return [fact, SECTION_PLACEHOLDER], []
    return [*section.facts, *section.holds], list(WIDESPREAD_PLACEHOLDERS)


def load_wordings() -> dict[str, list[str]]:
    """The wordings of every template file, keyed by file name without
    ".txt": one wording a line, one to three of them.

    Files are named from `SECTIONS`, never listed from the folder, so the
    order the file system returns them in cannot matter. Raises
    DocumentsError for a file that is missing, holds no wording or more
    than three, or holds a wording that lacks a placeholder of its
    section, repeats one, or holds one that is not its section's.
    """
    texts: dict[str, list[str]] = {}
    for section in SECTIONS:
        for name in template_names(section):
            path = DOCUMENT_TEMPLATE_DIR / f"{name}.txt"
            if not path.exists():
                raise DocumentsError(f"{path} does not exist")
            wordings = path.read_text(encoding="ascii").splitlines()
            if not 1 <= len(wordings) <= WORDING_DRAW:
                raise DocumentsError(
                    f"{path} holds {len(wordings)} wordings, not 1 to {WORDING_DRAW}"
                )
            required, optional = _allowed_placeholders(section, name)
            for wording in wordings:
                held = _PLACEHOLDER.findall(wording)
                wrong = [
                    placeholder
                    for placeholder in [*required, *held]
                    if (placeholder in required and held.count(placeholder) != 1)
                    or (placeholder not in required and placeholder not in optional)
                ]
                if wrong or wording != wording.strip() or not wording:
                    raise DocumentsError(
                        f"{path} holds a wording that is empty, padded, or wrong "
                        f"about {wrong}"
                    )
            texts[name] = wordings
    amendment_counts = [
        len(texts[name])
        for section in SECTIONS
        if section.document == AMENDMENT
        for name in template_names(section)
    ]
    if min(amendment_counts) != max(amendment_counts):
        raise DocumentsError(
            "the amendment's templates do not all hold the same number of wordings"
        )
    return texts


def wording_count(section: Section, texts: Mapping[str, list[str]]) -> int:
    """How many wordings a section has."""
    return len(texts[template_names(section)[0]])


def render(wording: str, values: Mapping[str, str]) -> str:
    """A wording with each `{placeholder}` replaced by its value."""
    return _PLACEHOLDER.sub(lambda match: values[match.group(1)], wording)


# --- One association's facts ------------------------------------------------------


@dataclass(frozen=True)
class Amendment:
    """What an association's amendment changes: the fact, the year, the
    value that was drawn, which may be none, and the value that now stands."""

    fact: str
    year: int
    drawn: Any
    value: Any


@dataclass(frozen=True)
class Facts:
    """The 45 draws of one association and what they give: every fact's
    value as it stands, and the amendment if there is one."""

    draws: list[int]
    values: dict[str, Any]
    amendment: Amendment | None


def amended_value(table: tuple[Any, ...], index: int) -> Any:
    """The value an amendment puts in place of the one drawn at `index`:
    the next value of the table that is neither none nor equal to the drawn
    one, going round to the start."""
    drawn = table[index]
    for step in range(1, len(table)):
        candidate = table[(index + step) % len(table)]
        if candidate is not None and candidate != drawn:
            return candidate
    raise ValueError("the table holds no other value")


def association_facts(
    association: Json, unit_count: int, board_size: int, draws: list[int]
) -> Facts:
    """Every fact of one association, from its 45 draws and what world.json
    says of it."""
    draw = dict(zip((name for name, _ in DRAWS), draws, strict=True))
    kind: str = association["kind"]
    year_built = FIRST_YEAR_BUILT + draw["year_built"]
    first_fine = FIRST_FINES_CENTS[draw["fine_first_cents"]]

    values: dict[str, Any] = {
        "name": association["name"],
        "city": association["city"],
        "state": association["state"],
        "kind": kind,
        "unit_count": unit_count,
        "assessment_frequency": association["assessment_frequency"],
        "fiscal_year_start_month": association["fiscal_year_start_month"],
        "board_size": board_size,
        "year_built": year_built,
        "late_fee_grace_days": GRACE_DAYS[draw["late_fee_grace_days"]],
        "late_fee": LATE_FEES[draw["late_fee"]],
        "overdue_interest_percent": INTEREST_PERCENTS[draw["overdue_interest_percent"]],
        "pet_limit": PET_LIMITS[draw["pet_limit"]],
        "pet_weight_limit_lbs": PET_WEIGHT_LIMITS[draw["pet_weight_limit_lbs"]],
        "rental_cap_percent": RENTAL_CAPS[draw["rental_cap_percent"]],
        "minimum_lease_months": MINIMUM_LEASE_MONTHS[draw["minimum_lease_months"]],
        "short_term_rentals": SHORT_TERM_RENTALS[draw["short_term_rentals"]],
        "quorum_percent": QUORUM_PERCENTS[draw["quorum_percent"]],
        "annual_meeting_month": 1 + draw["annual_meeting_month"],
        "meeting_notice_days": MEETING_NOTICE_DAYS[draw["meeting_notice_days"]],
        "board_term_years": BOARD_TERM_YEARS[draw["board_term_years"]],
        "amendment_vote_percent": AMENDMENT_VOTE_PERCENTS[
            draw["amendment_vote_percent"]
        ],
        "special_assessment_board_limit_percent": SPECIAL_ASSESSMENT_LIMITS[
            draw["special_assessment_board_limit_percent"]
        ],
        "architectural_response_days": ARCHITECTURAL_RESPONSE_DAYS[
            draw["architectural_response_days"]
        ],
        "architectural_no_response": ARCHITECTURAL_NO_RESPONSE[
            draw["architectural_no_response"]
        ],
        "fine_first_cents": first_fine,
        "fine_second_cents": 2 * first_fine,
        "fine_later_cents": 4 * first_fine,
        "hearing_notice_days": HEARING_NOTICE_DAYS[draw["hearing_notice_days"]],
        "property_deductible_cents": PROPERTY_DEDUCTIBLES_CENTS[
            draw["property_deductible_cents"]
        ],
        "liability_coverage_cents": LIABILITY_COVERAGES_CENTS[
            draw["liability_coverage_cents"]
        ],
        "flood_zone": draw["flood_zone"] < FLOOD_ZONE_BELOW,
        "insurer": (
            f"{INSURER_NAMES[draw['insurer_name']]} "
            f"{INSURER_KINDS[draw['insurer_kind']]} {INSURER_SUFFIX}"
        ),
        "policy_expires": first_of(
            POLICY_EXPIRES_YEAR, 1 + draw["policy_renewal_month"]
        ),
        "reserve_study_year": FIRST_RESERVE_STUDY_YEAR + draw["reserve_study_year"],
        "percent_funded": FIRST_PERCENT_FUNDED + draw["percent_funded"],
        "pending_litigation": draw["pending_litigation"] < LITIGATION_BELOW,
        "developer_turnover_year": year_built + 1 + draw["developer_turnover_year"],
    }

    # Property coverage: the whole product is divided for an `hoa`, and
    # rounded down.
    coverage = unit_count * (PROPERTY_COVERAGE_BASE_CENTS + draw["property_coverage"])
    if kind == "hoa":
        coverage = coverage // HOA_COVERAGE_DIVISOR
    values["property_coverage_cents"] = coverage

    # Fidelity coverage: the opening reserve cash and some months of every
    # unit's assessment, rounded up to a whole 10,000 dollars.
    handled = (
        association["opening_reserve_cash_cents"]
        + FIDELITY_MONTHS[draw["fidelity_months"]]
        * unit_count
        * association["assessment_cents_2025"]
    )
    values["fidelity_coverage_cents"] = (
        (handled + FIDELITY_STEP_CENTS - 1) // FIDELITY_STEP_CENTS
    ) * FIDELITY_STEP_CENTS

    values["recommended_annual_contribution_cents"] = (
        unit_count
        * association["reserve_cents_2025"]
        * 12
        * (FIRST_CONTRIBUTION_PERCENT + draw["recommended_contribution_percent"])
        // 100
    )
    for component, base_cents in COMPONENTS:
        values[f"{component}_remaining_life_years"] = 1 + draw[f"{component}_life"]
        values[f"{component}_replacement_cost_cents"] = unit_count * (
            base_cents + draw[f"{component}_cost"]
        )

    # Only a `condo` has commercial space; the draw is taken all the same.
    values["commercial_space_percent"] = (
        COMMERCIAL_SPACE_PERCENTS[draw["commercial_space_percent"]]
        if kind == "condo"
        else 0
    )

    # Who maintains what: the kind decides, and for some parts a draw.
    drawn_parts = dict(DRAWN_MAINTENANCE[kind])
    for part in MAINTENANCE_PARTS:
        if part in drawn_parts:
            maintainer = MAINTAINERS[draw[drawn_parts[part]]]
        elif part in ASSOCIATION_MAINTAINS[kind]:
            maintainer = "association"
        else:
            maintainer = "owner"
        values[f"maintenance_{part}"] = maintainer

    amendment = None
    if draw["amended"] < AMENDED_BELOW:
        fact, table = AMENDABLE[draw["amended_fact"]]
        amendment = Amendment(
            fact=fact,
            year=max(
                FIRST_AMENDED_YEAR + draw["amended_year"],
                year_built + AMENDED_AFTER_YEARS,
            ),
            drawn=values[fact],
            value=amended_value(table, draw[fact]),
        )
        values[fact] = amendment.value

    # A lease of months already rules a short stay out, whatever was drawn,
    # and whether the minimum lease was drawn or added by the amendment.
    if values["minimum_lease_months"] is not None:
        values["short_term_rentals"] = "prohibited"

    return Facts(draws=list(draws), values=values, amendment=amendment)


# --- One association's documents ----------------------------------------------------


def document_key(association_key: str, kind: str) -> str:
    """The key of an association's document of one kind."""
    return f"{association_key}:{kind}"


def document_titles(association: Json, amendment: Amendment | None) -> dict[str, str]:
    """The title of each document an association has, by kind."""
    name: str = association["name"]
    declaration = (
        f"Declaration of Condominium of {name}"
        if association["kind"] == "condo"
        else f"Declaration of Covenants, Conditions and Restrictions of {name}"
    )
    titles = {
        "declaration": declaration,
        "bylaws": f"Bylaws of {name}",
        "rules": f"Rules and Regulations of {name}",
        "insurance_summary": f"Summary of Insurance of {name}",
        "reserve_study": f"Reserve Study Summary of {name}",
    }
    if amendment is not None:
        titles[AMENDMENT] = f"First Amendment to {titles[amended_document(amendment)]}"
    return titles


def amended_document(amendment: Amendment) -> str:
    """The kind of the document an amendment amends: the one that holds
    the section it replaces."""
    return FACT_SECTIONS[amendment.fact].document


def document_dates(facts: Facts) -> dict[str, str]:
    """The date of each document an association has, by kind."""
    values = facts.values
    renewal_month = int(values["policy_expires"][5:7])
    dates = {
        "declaration": first_of(values["year_built"], 1),
        "bylaws": first_of(values["year_built"], 1),
        "rules": first_of(values["year_built"] + 1, 1),
        "insurance_summary": first_of(POLICY_YEAR, renewal_month),
        "reserve_study": first_of(values["reserve_study_year"], RESERVE_STUDY_MONTH),
    }
    if facts.amendment is not None:
        dates[AMENDMENT] = first_of(facts.amendment.year, 1)
    return dates


def _written(name: str, value: Any) -> str:
    """What a template's placeholder for a fact becomes: the value's clause,
    or for a value of none that the document sets no rule."""
    return no_rule_text(name) if value is None else fact_text(name, value)


def association_documents(
    association: Json,
    facts: Facts,
    wording_draws: list[int],
    texts: Mapping[str, list[str]],
) -> list[Json]:
    """The documents of one association, in the order of `DOCUMENT_KINDS`,
    as the lines of documents.jsonl hold them.

    `wording_draws` holds one draw for each entry of `SECTIONS`: a section
    gets the wording at that number modulo its number of wordings. The
    section of the base document that stated an amended fact keeps what was
    drawn; every other section is written from the values that stand.
    """
    key: str = association["key"]
    kind: str = association["kind"]
    amendment = facts.amendment
    widespread = {
        placeholder: fact_text(placeholder, facts.values[placeholder])
        for placeholder in WIDESPREAD_PLACEHOLDERS
    }
    sections: dict[str, list[Json]] = {}
    for section, draw in zip(SECTIONS, wording_draws, strict=True):
        if section.document == AMENDMENT:
            if amendment is None:
                continue
            replaced = FACT_SECTIONS[amendment.fact]
            number, heading = replaced.number, replaced.heading
            wordings = texts[f"{section.template}_{amendment.fact}"]
            values = {
                amendment.fact: fact_text(amendment.fact, amendment.value),
                SECTION_PLACEHOLDER: number,
            }
        else:
            if kind not in section.kinds:
                continue
            number, heading = section.number, section.heading
            wordings = texts[section.template]
            values = dict(widespread)
            for fact in section.facts:
                value = facts.values[fact]
                if amendment is not None and fact == amendment.fact:
                    value = amendment.drawn
                values[fact] = _written(fact, value)
        sections.setdefault(section.document, []).append(
            {
                "number": number,
                "heading": heading,
                "body": render(wordings[draw % len(wordings)], values),
            }
        )

    titles = document_titles(association, amendment)
    dates = document_dates(facts)
    return [
        {
            "key": document_key(key, document),
            "association": key,
            "kind": document,
            "title": titles[document],
            "effective_date": dates[document],
            "amends": (
                document_key(key, amended_document(amendment))
                if document == AMENDMENT and amendment is not None
                else None
            ),
            "sections": sections[document],
        }
        for document in DOCUMENT_KINDS
        if document in sections
    ]


def association_key_line(
    association: Json, facts: Facts, documents: list[Json]
) -> Json:
    """One association's line of document-facts.jsonl: its draws, its
    amendment, and for each fact its value and where that is written."""
    key: str = association["key"]
    amendment = facts.amendment

    def place(fact: str) -> Json:
        section = FACT_SECTIONS[fact]
        return {
            "document": document_key(key, section.document),
            "section": section.number,
        }

    # The section an amendment replaced is no longer in force, so it does not
    # count as a place to cite for any fact.
    superseded = [] if amendment is None else [place(amendment.fact)]

    entries: dict[str, Json] = {}
    for fact in FACT_NAMES:
        value = facts.values[fact]
        entry: Json = {
            "value": value,
            "sources": [],
            "superseded": [],
            "speaks_of": None,
            "also_supported_by": [],
        }
        if fact in WIDESPREAD_FACTS:
            # Written in many places: every section the text is found in,
            # but for a superseded one.
            text = fact_text(fact, value)
            entry["sources"] = [
                {
                    "document": document["key"],
                    "section": section["number"],
                    "text": text,
                }
                for document in documents
                for section in document["sections"]
                if found(text, section["body"])
                and {"document": document["key"], "section": section["number"]}
                not in superseded
            ]
        elif fact in UNSTATED_FACTS:
            pass
        elif amendment is not None and fact == amendment.fact:
            # The amendment's section is the only source. The base section
            # keeps what was drawn and is listed as superseded.
            entry["sources"] = [
                {
                    "document": document_key(key, AMENDMENT),
                    "section": FACT_SECTIONS[fact].number,
                    "text": fact_text(fact, value),
                }
            ]
            entry["superseded"] = [
                {
                    **place(fact),
                    "value": amendment.drawn,
                    "text": (
                        None
                        if amendment.drawn is None
                        else fact_text(fact, amendment.drawn)
                    ),
                }
            ]
        elif value is None:
            entry["speaks_of"] = place(fact)
        else:
            entry["sources"] = [{**place(fact), "text": fact_text(fact, value)}]
        entries[fact] = entry

    # When a minimum lease stands, the section that states it supports the
    # answer that short-term rentals are prohibited as well.
    lease_sources = entries["minimum_lease_months"]["sources"]
    if lease_sources:
        entries["short_term_rentals"]["also_supported_by"] = [
            {"document": source["document"], "section": source["section"]}
            for source in lease_sources
        ]

    return {
        "association": key,
        "draws": facts.draws,
        "amendment": (
            None
            if amendment is None
            else {
                "fact": amendment.fact,
                "year": amendment.year,
                "document": document_key(key, AMENDMENT),
            }
        ),
        "facts": entries,
    }


# --- The whole world ----------------------------------------------------------------


@dataclass(frozen=True)
class Built:
    """The lines of the two files, as JSON values, in file order."""

    documents: list[Json]
    facts: list[Json]


def _association_key(association: Json) -> str:
    key: str = association["key"]
    return key


def build(world: Json, rng: random.Random | None = None) -> Built:
    """The documents and the answer key of every association of `world`.

    `rng` stands in for the stream in a test. Raises DocumentsError when
    world.json lacks something the documents are worked out from.
    """
    texts = load_wordings()
    try:
        if rng is None:
            rng = random.Random(world["seed"] + params.DOCUMENTS_SEED_OFFSET)
        associations = sorted(world["associations"], key=_association_key)
        unit_counts: dict[str, int] = {}
        for unit in world["units"]:
            unit_counts[unit["association"]] = (
                unit_counts.get(unit["association"], 0) + 1
            )
        board_sizes: dict[str, int] = {}
        for seat in world["board_seats"]:
            board_sizes[seat["association"]] = (
                board_sizes.get(seat["association"], 0) + 1
            )

        # First the 45 draws of every association, then the wording draws of
        # every association, so that a section added later moves no fact.
        draws = [[rng.randrange(bound) for _, bound in DRAWS] for _ in associations]
        wording_draws = [
            [rng.randrange(WORDING_DRAW) for _ in SECTIONS] for _ in associations
        ]

        documents: list[Json] = []
        key_lines: list[Json] = []
        for association, drawn, wordings in zip(
            associations, draws, wording_draws, strict=True
        ):
            facts = association_facts(
                association,
                unit_counts.get(association["key"], 0),
                board_sizes.get(association["key"], 0),
                drawn,
            )
            own = association_documents(association, facts, wordings, texts)
            documents += own
            key_lines.append(association_key_line(association, facts, own))
    except KeyError as exc:
        raise DocumentsError(
            f"world.json lacks {exc.args[0]!r}, which the documents are worked out from"
        ) from exc
    except ValueError as exc:
        raise DocumentsError(
            f"world.json holds a value no document can state: {exc}"
        ) from exc
    return Built(documents=documents, facts=key_lines)


def lines_text(lines: list[Json]) -> str:
    """Lines as a file holds them: one canonical line each."""
    return "".join(dump_line(line) for line in lines)


def read_world_file(folder: Path) -> Json:
    """world.json in `folder`."""
    path = folder / WORLD_FILE
    if not path.exists():
        raise DocumentsError(f"{path} does not exist; run generate_world first")
    try:
        world = json.loads(path.read_bytes())
    except ValueError as exc:
        raise DocumentsError(f"{path} does not parse: {exc}") from exc
    if not isinstance(world, dict):
        raise DocumentsError(f"{path} does not parse: it is not a JSON object")
    return world


# --- The files ------------------------------------------------------------------------


@dataclass(frozen=True)
class DocumentsSummary:
    """What was written: the two files, their hashes and their counts. It
    holds no line of either file, so it can be printed."""

    documents_path: Path
    facts_path: Path
    documents_sha256: str
    facts_sha256: str
    documents: int
    associations: int
    amendments: int
    # Whether the folder holds the world the two hashes are pinned for.
    is_pinned_world: bool

    @property
    def is_pinned(self) -> bool:
        """Whether both files are the ones the builder reported."""
        return (
            self.documents_sha256 == DOCUMENTS_SHA256
            and self.facts_sha256 == FACTS_SHA256
        )


def write_documents(folder: Path) -> DocumentsSummary:
    """Write documents.jsonl and document-facts.jsonl into `folder` from
    the world.json there, which is read and not changed. No other file is
    touched."""
    world = read_world_file(folder)
    built = build(world)
    documents = lines_text(built.documents)
    facts = lines_text(built.facts)
    documents_path = folder / DOCUMENTS_FILE
    facts_path = folder / FACTS_FILE
    documents_path.write_text(documents, encoding="ascii", newline="\n")
    facts_path.write_text(facts, encoding="ascii", newline="\n")
    return DocumentsSummary(
        documents_path=documents_path,
        facts_path=facts_path,
        documents_sha256=hashlib.sha256(documents.encode("ascii")).hexdigest(),
        facts_sha256=hashlib.sha256(facts.encode("ascii")).hexdigest(),
        documents=len(built.documents),
        associations=len(built.facts),
        amendments=sum(1 for line in built.facts if line["amendment"] is not None),
        is_pinned_world=(
            world.get("seed") == PINNED_SEED and world.get("scale") == PINNED_SCALE
        ),
    )
