"""The world's governing documents and their answer key (D1-1 to D1-8).

Six folders are checked: seeds 1 to 5 at small scale and seed 1 at full
scale, each holding world.json and the two files `write_documents` wrote
beside it. Every check reads those files. What a fact must be is worked out
here, from `draws` and world.json, with the spec's tables written out in
this file: none of it calls the module's formulas.
"""

import ast
import hashlib
import json
import random
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from documents.commands.record_document import RecordDocumentPayload
from world import documents, params
from world.documents import (
    DOCUMENTS_FILE,
    FACTS_FILE,
    REPORT_FILE,
    SECTIONS,
    DocumentsError,
    build,
    fact_text,
    load_wordings,
    write_documents,
)
from world.generator import EVENTS_FILE, WORLD_FILE, write_world
from world.tests.conftest import Written, file_hashes
from world.tests.loading import run

Json = dict[str, Any]

# --- The spec's tables, written out ------------------------------------------------

# The bound of each of the 45 draws, in order. Row 28 is two draws and row
# 33 six.
BOUNDS = [
    45,  # 1 year_built
    3,  # 2 late_fee_grace_days
    5,  # 3 late_fee
    5,  # 4 overdue_interest_percent
    5,  # 5 pet_limit
    5,  # 6 pet_weight_limit_lbs
    6,  # 7 rental_cap_percent
    4,  # 8 minimum_lease_months
    4,  # 9 short_term_rentals
    5,  # 10 quorum_percent
    12,  # 11 annual_meeting_month
    4,  # 12 meeting_notice_days
    3,  # 13 board_term_years
    3,  # 14 amendment_vote_percent
    3,  # 15 special_assessment_board_limit_percent
    3,  # 16 architectural_response_days
    2,  # 17 architectural_no_response
    3,  # 18 fine_first_cents
    2,  # 19 hearing_notice_days
    2,  # 20 windows_and_doors
    2,  # 21 balconies_and_patios
    2,  # 22 roofs
    20_000_001,  # 23 property_coverage_cents
    4,  # 24 property_deductible_cents
    2,  # 25 liability_coverage_cents
    2,  # 26 fidelity_months
    100,  # 27 flood_zone
    8,  # 28 insurer: the name
    6,  # 28 insurer: the kind
    12,  # 29 policy_renewal_month
    4,  # 30 reserve_study_year
    61,  # 31 percent_funded
    41,  # 32 recommended_contribution_percent
    25,  # 33 roofing: remaining life
    500_001,  # 33 roofing: cost
    25,  # 33 painting: remaining life
    120_001,  # 33 painting: cost
    25,  # 33 paving: remaining life
    200_001,  # 33 paving: cost
    6,  # 34 commercial_space_percent
    100,  # 35 pending_litigation
    4,  # 36 developer_turnover_year
    100,  # 37 amended
    4,  # 38 amended_fact
    9,  # 39 amended_year
]
# Where a row's draw stands in the list of 45.
AT = {
    "year_built": 0,
    "late_fee_grace_days": 1,
    "late_fee": 2,
    "overdue_interest_percent": 3,
    "pet_limit": 4,
    "pet_weight_limit_lbs": 5,
    "rental_cap_percent": 6,
    "minimum_lease_months": 7,
    "short_term_rentals": 8,
    "quorum_percent": 9,
    "annual_meeting_month": 10,
    "meeting_notice_days": 11,
    "board_term_years": 12,
    "amendment_vote_percent": 13,
    "special_assessment_board_limit_percent": 14,
    "architectural_response_days": 15,
    "architectural_no_response": 16,
    "fine_first_cents": 17,
    "hearing_notice_days": 18,
    "windows_and_doors": 19,
    "balconies_and_patios": 20,
    "roofs": 21,
    "property_coverage": 22,
    "property_deductible_cents": 23,
    "liability_coverage_cents": 24,
    "fidelity_months": 25,
    "flood_zone": 26,
    "insurer_name": 27,
    "insurer_kind": 28,
    "policy_renewal_month": 29,
    "reserve_study_year": 30,
    "percent_funded": 31,
    "recommended_contribution_percent": 32,
    "roofing": 33,
    "painting": 35,
    "paving": 37,
    "commercial_space_percent": 39,
    "pending_litigation": 40,
    "developer_turnover_year": 41,
    "amended": 42,
    "amended_fact": 43,
    "amended_year": 44,
}
# The tables of rows 2 to 22 and of the other rows that choose one of a few
# values. None means that the documents set no rule.
TABLES: dict[str, tuple[Any, ...]] = {
    "late_fee_grace_days": (10, 15, 30),
    "late_fee": (
        {"kind": "flat", "cents": 2500},
        {"kind": "flat", "cents": 3500},
        {"kind": "flat", "cents": 5000},
        {"kind": "percent", "percent": 5},
        {"kind": "percent", "percent": 10},
    ),
    "overdue_interest_percent": (0, 6, 10, 12, 18),
    "pet_limit": (None, 2, 2, 3, 4),
    "pet_weight_limit_lbs": (None, None, 25, 40, 75),
    "rental_cap_percent": (None, None, 10, 15, 20, 25),
    "minimum_lease_months": (None, 6, 12, 12),
    "short_term_rentals": ("prohibited", "prohibited", "allowed", None),
    "quorum_percent": (10, 20, 25, 30, 51),
    "meeting_notice_days": (10, 14, 21, 30),
    "board_term_years": (1, 2, 3),
    "amendment_vote_percent": (51, 67, 75),
    "special_assessment_board_limit_percent": (5, 10, 20),
    "architectural_response_days": (30, 45, 60),
    "architectural_no_response": ("approved", "denied"),
    "fine_first_cents": (2500, 5000, 10000),
    "hearing_notice_days": (10, 14),
    "property_deductible_cents": (500_000, 1_000_000, 2_500_000, 5_000_000),
    "liability_coverage_cents": (100_000_000, 200_000_000),
    "commercial_space_percent": (0, 0, 0, 5, 10, 20),
}
MAINTAINERS = ("association", "owner")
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
COMPONENTS = (("roofing", 300_000), ("painting", 60_000), ("paving", 80_000))
AMENDABLE = (
    "rental_cap_percent",
    "late_fee",
    "minimum_lease_months",
    "quorum_percent",
)
MONTHS = (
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
STATES = {"FL": "Florida", "TX": "Texas", "CA": "California"}
KIND_WORDS = {
    "hoa": "Homeowners Association",
    "condo": "Condominiums",
    "townhome": "Townhomes",
}

# The 57 facts of the answer key, one by one.
WORLD_FACTS = (
    "name",
    "city",
    "state",
    "kind",
    "unit_count",
    "assessment_frequency",
    "fiscal_year_start_month",
    "board_size",
)
MAINTENANCE_FACTS = (
    "maintenance_roofs",
    "maintenance_exterior_walls",
    "maintenance_windows_and_doors",
    "maintenance_balconies_and_patios",
    "maintenance_plumbing_within_a_home",
    "maintenance_plumbing_serving_several_homes",
    "maintenance_heating_and_cooling",
    "maintenance_lot_landscaping",
    "maintenance_common_areas",
)
COMPONENT_FACTS = (
    "roofing_remaining_life_years",
    "roofing_replacement_cost_cents",
    "painting_remaining_life_years",
    "painting_replacement_cost_cents",
    "paving_remaining_life_years",
    "paving_replacement_cost_cents",
)
DRAWN_FACTS = (
    "year_built",
    "late_fee_grace_days",
    "late_fee",
    "overdue_interest_percent",
    "pet_limit",
    "pet_weight_limit_lbs",
    "rental_cap_percent",
    "minimum_lease_months",
    "short_term_rentals",
    "quorum_percent",
    "annual_meeting_month",
    "meeting_notice_days",
    "board_term_years",
    "amendment_vote_percent",
    "special_assessment_board_limit_percent",
    "architectural_response_days",
    "architectural_no_response",
    "fine_first_cents",
    "fine_second_cents",
    "fine_later_cents",
    "hearing_notice_days",
    "property_coverage_cents",
    "property_deductible_cents",
    "liability_coverage_cents",
    "fidelity_coverage_cents",
    "flood_zone",
    "insurer",
    "policy_expires",
    "reserve_study_year",
    "percent_funded",
    "recommended_annual_contribution_cents",
    "commercial_space_percent",
    "pending_litigation",
    "developer_turnover_year",
)
ALL_FACTS = (*WORLD_FACTS, *MAINTENANCE_FACTS, *COMPONENT_FACTS, *DRAWN_FACTS)
UNSTATED = ("pending_litigation", "developer_turnover_year")
WIDESPREAD = ("name", "city", "state", "kind")
NONE_ABLE = (
    "pet_limit",
    "pet_weight_limit_lbs",
    "rental_cap_percent",
    "minimum_lease_months",
    "short_term_rentals",
)

# Where the table of draws says each fact is stated: the kind of document
# and the article, or for the kinds without articles the section's heading.
STATED_IN = {
    "year_built": ("declaration", "The Property"),
    "unit_count": ("declaration", "The Property"),
    "commercial_space_percent": ("declaration", "The Property"),
    "assessment_frequency": ("declaration", "Assessments"),
    "late_fee_grace_days": ("declaration", "Assessments"),
    "late_fee": ("declaration", "Assessments"),
    "overdue_interest_percent": ("declaration", "Assessments"),
    "special_assessment_board_limit_percent": ("declaration", "Assessments"),
    **{fact: ("declaration", "Maintenance") for fact in MAINTENANCE_FACTS},
    "rental_cap_percent": ("declaration", "Use Restrictions"),
    "minimum_lease_months": ("declaration", "Use Restrictions"),
    "short_term_rentals": ("declaration", "Use Restrictions"),
    "architectural_response_days": ("declaration", "Architectural Control"),
    "architectural_no_response": ("declaration", "Architectural Control"),
    "amendment_vote_percent": ("declaration", "Amendment"),
    "quorum_percent": ("bylaws", "Meetings of Owners"),
    "annual_meeting_month": ("bylaws", "Meetings of Owners"),
    "meeting_notice_days": ("bylaws", "Meetings of Owners"),
    "board_term_years": ("bylaws", "Board of Directors"),
    "board_size": ("bylaws", "Board of Directors"),
    "fiscal_year_start_month": ("bylaws", "Fiscal Matters"),
    "pet_limit": ("rules", "Pets"),
    "pet_weight_limit_lbs": ("rules", "Pets"),
    "fine_first_cents": ("rules", "Fines"),
    "fine_second_cents": ("rules", "Fines"),
    "fine_later_cents": ("rules", "Fines"),
    "hearing_notice_days": ("rules", "Fines"),
    "insurer": ("insurance_summary", "Insurer"),
    "policy_expires": ("insurance_summary", "Insurer"),
    "property_coverage_cents": ("insurance_summary", "Property"),
    "property_deductible_cents": ("insurance_summary", "Property"),
    "liability_coverage_cents": ("insurance_summary", "Liability"),
    "fidelity_coverage_cents": ("insurance_summary", "Fidelity"),
    "flood_zone": ("insurance_summary", "Flood"),
    "reserve_study_year": ("reserve_study", "The Study"),
    "percent_funded": ("reserve_study", "Funding"),
    "recommended_annual_contribution_cents": ("reserve_study", "Funding"),
    "roofing_remaining_life_years": ("reserve_study", "Roofing"),
    "roofing_replacement_cost_cents": ("reserve_study", "Roofing"),
    "painting_remaining_life_years": ("reserve_study", "Painting"),
    "painting_replacement_cost_cents": ("reserve_study", "Painting"),
    "paving_remaining_life_years": ("reserve_study", "Paving"),
    "paving_replacement_cost_cents": ("reserve_study", "Paving"),
}

# The documents, in order, with the articles or the headings of each.
KINDS = ("declaration", "bylaws", "rules", "insurance_summary", "reserve_study")
ARTICLES = {
    "declaration": (
        "Definitions",
        "The Property",
        "Membership and Voting",
        "Assessments",
        "Maintenance",
        "Use Restrictions",
        "Architectural Control",
        "Insurance",
        "Enforcement",
        "Amendment",
        "General Provisions",
    ),
    "bylaws": (
        "Name and Offices",
        "Meetings of Owners",
        "Board of Directors",
        "Officers",
        "Fiscal Matters",
        "Records",
        "Amendment",
    ),
}
HEADINGS = {
    "rules": (
        "Pets",
        "Parking",
        "Trash",
        "Quiet Hours",
        "Pool",
        "Leasing",
        "Architectural Requests",
        "Fines",
    ),
    "insurance_summary": (
        "Insurer",
        "Property",
        "Liability",
        "Fidelity",
        "Flood",
        "Owners' Own Insurance",
    ),
    "reserve_study": ("The Study", "Roofing", "Painting", "Paving", "Funding"),
}
MOVING = "Moving"

# Rule 10: the subject phrase of each fact whose value is a word and not a
# figure, or can be written with no figure.
SUBJECT_PHRASES = {
    "maintenance_roofs": "roofs",
    "maintenance_exterior_walls": "exterior walls",
    "maintenance_windows_and_doors": "windows and doors",
    "maintenance_balconies_and_patios": "balconies and patios",
    "maintenance_plumbing_within_a_home": "plumbing within a home",
    "maintenance_plumbing_serving_several_homes": "plumbing serving several homes",
    "maintenance_heating_and_cooling": "heating and cooling",
    "maintenance_lot_landscaping": "landscaping of a lot",
    "maintenance_common_areas": "upkeep of the common areas",
    "assessment_frequency": "assessments are due",
    "short_term_rentals": "short-term",
    "architectural_no_response": "fails to answer",
    "flood_zone": "flood",
    "annual_meeting_month": "annual meeting",
    "fiscal_year_start_month": "fiscal year",
    "overdue_interest_percent": "interest",
    "pet_limit": "number of pets",
    "pet_weight_limit_lbs": "weight",
    "rental_cap_percent": "homes that may be leased",
    "minimum_lease_months": "term of a lease",
}
# "A value of none": what a section that speaks of an absent rule never says.
NEVER_SAID_OF_NONE = (
    "no limit",
    "unlimited",
    "any number",
    "allowed",
    "permitted",
    "free to",
)
# "Stated nowhere": what no title, heading or body holds.
NEVER_WRITTEN = ("litigation", "lawsuit", "lawsuits", "turnover", "turned over")
# Rule 9: a number written in words stands only inside a clause.
NUMBER_WORDS = (
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "sixty",
    "seventy",
    "eighty",
    "ninety",
    "hundred",
    "thousand",
    "half",
    "third",
    "quarter",
    "twice",
    "double",
    "percent",
)


def found(clause: str, text: str) -> bool:
    """Whether `clause` stands in `text` with no letter or digit straight
    before it or after it: what the spec means by "found"."""
    pattern = rf"(?<![A-Za-z0-9]){re.escape(clause)}(?![A-Za-z0-9])"
    return re.search(pattern, text) is not None


def found_any_case(clause: str, text: str) -> bool:
    return found(clause.lower(), text.lower())


def without(text: str, clauses: list[str]) -> str:
    """`text` with every place a clause is found blanked out, the longest
    clause first, so that a clause inside another goes with it."""
    for clause in sorted(clauses, key=len, reverse=True):
        pattern = rf"(?<![A-Za-z0-9]){re.escape(clause)}(?![A-Za-z0-9])"
        text = re.sub(pattern, lambda match: " " * len(match.group(0)), text)
    return text


# --- The six folders ---------------------------------------------------------------


@dataclass(frozen=True)
class Folder:
    """A folder with a world and the two files written beside it, read back."""

    label: str
    path: Path
    world: Json
    documents: list[Json]
    facts: list[Json]

    def association(self, key: str) -> Json:
        return next(a for a in self.world["associations"] if a["key"] == key)

    def documents_of(self, key: str) -> list[Json]:
        return [d for d in self.documents if d["association"] == key]


def read_lines(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def read_folder(label: str, path: Path) -> Folder:
    return Folder(
        label=label,
        path=path,
        world=json.loads((path / WORLD_FILE).read_bytes()),
        documents=read_lines(path / DOCUMENTS_FILE),
        facts=read_lines(path / FACTS_FILE),
    )


@pytest.fixture(scope="session")
def folders(
    tmp_path_factory: pytest.TempPathFactory, full_world: Written, small_world: Written
) -> list[Folder]:
    """Seeds 1 to 5 at small scale and seed 1 at full scale, each in a
    folder of its own with the two files `write_documents` wrote. The last
    is the full one."""
    made = []
    for seed in range(1, 6):
        path = tmp_path_factory.mktemp(f"documents-small-{seed}")
        if seed == 1:
            shutil.copy(small_world.folder / WORLD_FILE, path / WORLD_FILE)
        else:
            write_world(path, seed, "small")
        write_documents(path)
        made.append(read_folder(f"seed {seed} small", path))
    path = tmp_path_factory.mktemp("documents-full")
    for name in (WORLD_FILE, EVENTS_FILE):
        shutil.copy(full_world.folder / name, path / name)
    write_documents(path)
    made.append(read_folder("seed 1 full", path))
    return made


@pytest.fixture(scope="session")
def full(folders: list[Folder]) -> Folder:
    """Seed 1 at full scale."""
    return folders[-1]


def each_association(folders: list[Folder]) -> list[tuple[Folder, Json, Json]]:
    """Every association of the six folders, with its folder and its line
    of the answer key."""
    return [
        (folder, folder.association(line["association"]), line)
        for folder in folders
        for line in folder.facts
    ]


# --- What the table gives, worked out here -----------------------------------------


def units_of(world: Json, key: str) -> int:
    return sum(1 for unit in world["units"] if unit["association"] == key)


def seats_of(world: Json, key: str) -> int:
    return sum(1 for seat in world["board_seats"] if seat["association"] == key)


def next_value(table: tuple[Any, ...], index: int) -> Any:
    """The next value of the table after the one at `index` that is neither
    none nor equal to it, going round to the start."""
    drawn = table[index]
    for step in range(1, len(table) + 1):
        candidate = table[(index + step) % len(table)]
        if candidate is not None and candidate != drawn:
            return candidate
    raise AssertionError("the table holds no other value")


def expected_facts(
    world: Json, association: Json, draws: list[int]
) -> tuple[dict[str, Any], Json | None]:
    """Every fact of an association as the spec's table gives it for these
    draws and this world, and the amendment: its fact, its year, the value
    drawn and the value that stands."""
    key, kind = association["key"], association["kind"]
    units = units_of(world, key)

    def one_of(name: str) -> Any:
        return TABLES[name][draws[AT[name]]]

    values: dict[str, Any] = {
        "name": association["name"],
        "city": association["city"],
        "state": association["state"],
        "kind": kind,
        "unit_count": units,
        "assessment_frequency": association["assessment_frequency"],
        "fiscal_year_start_month": association["fiscal_year_start_month"],
        "board_size": seats_of(world, key),
        "year_built": 1975 + draws[AT["year_built"]],
        "annual_meeting_month": 1 + draws[AT["annual_meeting_month"]],
        "flood_zone": draws[AT["flood_zone"]] < 30,
        "insurer": (
            f"{INSURER_NAMES[draws[AT['insurer_name']]]} "
            f"{INSURER_KINDS[draws[AT['insurer_kind']]]} Mutual"
        ),
        "policy_expires": f"2027-{1 + draws[AT['policy_renewal_month']]:02d}-01",
        "reserve_study_year": 2021 + draws[AT["reserve_study_year"]],
        "percent_funded": 35 + draws[AT["percent_funded"]],
        "pending_litigation": draws[AT["pending_litigation"]] < 12,
    }
    for name in TABLES:
        values[name] = one_of(name)
    values["fine_second_cents"] = 2 * values["fine_first_cents"]
    values["fine_later_cents"] = 4 * values["fine_first_cents"]
    values["developer_turnover_year"] = (
        values["year_built"] + 1 + draws[AT["developer_turnover_year"]]
    )

    # Row 23: the whole product is divided for an `hoa`, and rounded down.
    product = units * (15_000_000 + draws[AT["property_coverage"]])
    values["property_coverage_cents"] = product // 10 if kind == "hoa" else product
    # Row 26: rounded up to a whole 10,000 dollars, which is 1,000,000 cents.
    months = (3, 6)[draws[AT["fidelity_months"]]]
    handled = (
        association["opening_reserve_cash_cents"]
        + months * units * association["assessment_cents_2025"]
    )
    values["fidelity_coverage_cents"] = -(-handled // 1_000_000) * 1_000_000
    # Row 32.
    percent = 90 + draws[AT["recommended_contribution_percent"]]
    values["recommended_annual_contribution_cents"] = (
        units * association["reserve_cents_2025"] * 12 * percent // 100
    )
    # Row 33.
    for component, base in COMPONENTS:
        at = AT[component]
        values[f"{component}_remaining_life_years"] = 1 + draws[at]
        values[f"{component}_replacement_cost_cents"] = units * (base + draws[at + 1])
    # Row 34: 0 for all but a `condo`.
    if kind != "condo":
        values["commercial_space_percent"] = 0

    # "Kinds": who maintains what.
    owner = dict.fromkeys(MAINTENANCE_FACTS, "owner")
    owner["maintenance_common_areas"] = "association"
    if kind in ("condo", "townhome"):
        owner["maintenance_roofs"] = "association"
        owner["maintenance_exterior_walls"] = "association"
        owner["maintenance_plumbing_serving_several_homes"] = "association"
        owner["maintenance_lot_landscaping"] = "association"
        owner["maintenance_windows_and_doors"] = MAINTAINERS[
            draws[AT["windows_and_doors"]]
        ]
        owner["maintenance_balconies_and_patios"] = MAINTAINERS[
            draws[AT["balconies_and_patios"]]
        ]
    if kind == "townhome":
        owner["maintenance_roofs"] = MAINTAINERS[draws[AT["roofs"]]]
        owner["maintenance_lot_landscaping"] = "owner"
    values.update(owner)

    # Rows 37 to 39.
    amendment = None
    if draws[AT["amended"]] < 30:
        fact = AMENDABLE[draws[AT["amended_fact"]]]
        amendment = {
            "fact": fact,
            "year": max(2015 + draws[AT["amended_year"]], values["year_built"] + 2),
            "drawn": values[fact],
            "value": next_value(TABLES[fact], draws[AT[fact]]),
        }
        values[fact] = amendment["value"]
    # Row 9: a minimum lease, drawn or added, rules a short stay out.
    if values["minimum_lease_months"] is not None:
        values["short_term_rentals"] = "prohibited"
    return values, amendment


def sections_of(documents_of: list[Json]) -> dict[tuple[str, str], Json]:
    """An association's sections by document key and number."""
    return {
        (document["key"], section["number"]): section
        for document in documents_of
        for section in document["sections"]
    }


def all_texts(documents_of: list[Json]) -> list[str]:
    """Every title, heading and body of an association's documents."""
    texts = []
    for document in documents_of:
        texts.append(document["title"])
        for section in document["sections"]:
            texts += [section["heading"], section["body"]]
    return texts


# --- D1-1 --------------------------------------------------------------------------


def test_documents_are_deterministic(folders: list[Folder], tmp_path: Path) -> None:
    """protects=the same seed gives the same two files and leaves the
    world's own files alone;
    fails_when=a byte differs between runs, or another file changes;
    no_claim=seeds 1 to 5 small, seed 1 full.
    """
    for folder in folders:
        before = {
            path.name: path.read_bytes() for path in sorted(folder.path.iterdir())
        }
        assert {DOCUMENTS_FILE, FACTS_FILE, WORLD_FILE} <= set(before), folder.label
        write_documents(folder.path)
        after = {path.name: path.read_bytes() for path in sorted(folder.path.iterdir())}
        assert after == before, folder.label
        # Both files are ASCII, one JSON object a line, keys sorted.
        for name in (DOCUMENTS_FILE, FACTS_FILE):
            text = before[name].decode("ascii")
            assert text.endswith("\n") and "\r" not in text
            for line in text.splitlines():
                assert line == json.dumps(
                    json.loads(line), sort_keys=True, separators=(",", ":")
                )

    # A folder as the generator wrote it, with one more file: only the two
    # files are added, and world.json and events.jsonl are what they were.
    write_world(tmp_path, 3, "small")
    (tmp_path / "notes.txt").write_text("keep")
    (tmp_path / REPORT_FILE).write_text("{}")
    world_hashes = file_hashes(tmp_path)
    summary = write_documents(tmp_path)
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(
        [WORLD_FILE, EVENTS_FILE, "notes.txt", REPORT_FILE, DOCUMENTS_FILE, FACTS_FILE]
    )
    assert file_hashes(tmp_path) == world_hashes
    assert (tmp_path / "notes.txt").read_text() == "keep"
    assert (tmp_path / REPORT_FILE).read_text() == "{}"
    assert (summary.documents_path, summary.facts_path) == (
        tmp_path / DOCUMENTS_FILE,
        tmp_path / FACTS_FILE,
    )
    assert (
        summary.documents_sha256
        == hashlib.sha256((tmp_path / DOCUMENTS_FILE).read_bytes()).hexdigest()
    )
    assert (
        summary.facts_sha256
        == hashlib.sha256((tmp_path / FACTS_FILE).read_bytes()).hexdigest()
    )
    # The same seed in another folder gives the same bytes.
    seed_3 = next(folder for folder in folders if folder.label == "seed 3 small")
    for name in (DOCUMENTS_FILE, FACTS_FILE):
        assert (tmp_path / name).read_bytes() == (seed_3.path / name).read_bytes()


def test_the_new_parameter_is_the_specified_one() -> None:
    """The documents' stream is seeded with the seed and an offset of its
    own, 4,000,003, which no older stream uses."""
    assert params.DOCUMENTS_SEED_OFFSET == 4_000_003
    offsets = [
        params.MONEY_SEED_OFFSET,
        params.BANK_SEED_OFFSET,
        params.MAIL_SEED_OFFSET,
        params.DOCUMENTS_SEED_OFFSET,
    ]
    assert len(set(offsets)) == 4 and 0 not in offsets


# --- D1-2 --------------------------------------------------------------------------


def expected_title(kind: str, association: Json) -> str:
    name = association["name"]
    if kind == "declaration":
        if association["kind"] == "condo":
            return f"Declaration of Condominium of {name}"
        return f"Declaration of Covenants, Conditions and Restrictions of {name}"
    return {
        "bylaws": f"Bylaws of {name}",
        "rules": f"Rules and Regulations of {name}",
        "insurance_summary": f"Summary of Insurance of {name}",
        "reserve_study": f"Reserve Study Summary of {name}",
    }[kind]


def test_every_association_has_its_documents(folders: list[Folder]) -> None:
    """protects=each association has its five documents, and an amendment
    when drawn, with the sections the spec lists;
    fails_when=a document, an article or a section is missing or misdated;
    no_claim=the wording is not judged.
    """
    checked = 0
    for folder in folders:
        # One line per document, in association order and then the order of
        # the kinds; one line of the key per association, in key order.
        keys = sorted(a["key"] for a in folder.world["associations"])
        assert [line["association"] for line in folder.facts] == keys
        order = [(d["association"], d["kind"]) for d in folder.documents]
        assert order == sorted(
            order, key=lambda pair: (pair[0], (*KINDS, "amendment").index(pair[1]))
        )
        assert len({d["key"] for d in folder.documents}) == len(folder.documents)

    for folder, association, line in each_association(folders):
        key = association["key"]
        own = folder.documents_of(key)
        draws = line["draws"]
        year_built = 1975 + draws[AT["year_built"]]
        amended = line["amendment"] is not None
        assert [d["kind"] for d in own] == [*KINDS, *(["amendment"] if amended else [])]
        by_kind = {d["kind"]: d for d in own}
        for document in own:
            assert set(document) == {
                "key",
                "association",
                "kind",
                "title",
                "effective_date",
                "amends",
                "sections",
            }
            assert document["key"] == f"{key}:{document['kind']}"
            assert document["association"] == key
            numbers = [section["number"] for section in document["sections"]]
            assert len(set(numbers)) == len(numbers), document["key"]
            for section in document["sections"]:
                assert set(section) == {"number", "heading", "body"}
                assert re.fullmatch(r"[A-Za-z0-9.]{1,20}", section["number"])
                assert 1 <= len(section["heading"]) <= 200
                assert 1 <= len(section["body"]) <= 1_200, (
                    document["key"],
                    section["number"],
                )
                assert "[[" not in section["body"] and "]]" not in section["body"]
            assert 1 <= len(document["title"]) <= 200
            for text in all_texts([document]):
                assert text.isascii() and text == text.strip(), (document["key"], text)
            # Every document passes the payload rules of record_document,
            # and nothing in it is changed by them.
            payload = RecordDocumentPayload.model_validate(
                {
                    "association_id": str(uuid4()),
                    "kind": document["kind"],
                    "title": document["title"],
                    "effective_date": document["effective_date"],
                    "amends_document_id": (
                        None if document["amends"] is None else str(uuid4())
                    ),
                    "sections": document["sections"],
                }
            )
            assert payload.title == document["title"]
            assert [section.model_dump() for section in payload.sections] == document[
                "sections"
            ]

        # A declaration and bylaws: every article, told by the number before
        # the dot and by the start of the heading.
        for kind, articles in ARTICLES.items():
            seen = []
            for section in by_kind[kind]["sections"]:
                article, _, rest = section["number"].partition(".")
                assert article.isdecimal() and rest.isdecimal(), section["number"]
                assert 1 <= int(article) <= len(articles), section["number"]
                name = articles[int(article) - 1]
                assert section["heading"].startswith(f"{name}: "), section
                assert len(section["heading"]) > len(f"{name}: ")
                seen.append(int(article))
            assert seen == sorted(seen), (key, kind)
            assert sorted(set(seen)) == list(range(1, len(articles) + 1)), (key, kind)
        # The other kinds: every heading of the table as one section, with
        # the number of its place, and no other section.
        for kind, headings in HEADINGS.items():
            wanted = list(headings)
            if kind == "rules" and association["kind"] == "condo":
                wanted.append(MOVING)
            assert [
                (section["number"], section["heading"])
                for section in by_kind[kind]["sections"]
            ] == [(str(place), heading) for place, heading in enumerate(wanted, 1)]

        # Titles and dates.
        for kind in KINDS:
            assert by_kind[kind]["title"] == expected_title(kind, association)
            assert by_kind[kind]["amends"] is None
        renewal = 1 + draws[AT["policy_renewal_month"]]
        study_year = 2021 + draws[AT["reserve_study_year"]]
        assert {kind: by_kind[kind]["effective_date"] for kind in KINDS} == {
            "declaration": f"{year_built}-01-01",
            "bylaws": f"{year_built}-01-01",
            "rules": f"{year_built + 1}-01-01",
            "insurance_summary": f"2026-{renewal:02d}-01",
            "reserve_study": f"{study_year}-07-01",
        }

        # The amendment: exactly when the key has one, naming the bylaws for
        # a quorum and the declaration otherwise, with one section that has
        # the number and the heading of the section it replaces.
        if amended:
            fact = line["amendment"]["fact"]
            base = "bylaws" if fact == "quorum_percent" else "declaration"
            amendment = by_kind["amendment"]
            assert line["amendment"]["document"] == amendment["key"]
            assert amendment["amends"] == f"{key}:{base}"
            assert amendment["title"] == (
                f"First Amendment to {expected_title(base, association)}"
            )
            year = max(2015 + draws[AT["amended_year"]], year_built + 2)
            assert line["amendment"]["year"] == year
            assert amendment["effective_date"] == f"{year}-01-01"
            assert len(amendment["sections"]) == 1
            replaced = line["facts"][fact]["superseded"][0]
            assert replaced["document"] == f"{key}:{base}"
            old = sections_of(own)[(replaced["document"], replaced["section"])]
            section = amendment["sections"][0]
            assert (section["number"], section["heading"]) == (
                old["number"],
                old["heading"],
            )
        checked += 1
    # Five small worlds of three associations and the full one of fifty.
    assert checked == 5 * 3 + 50


# --- D1-3 --------------------------------------------------------------------------


def assert_shape(name: str, value: Any) -> None:
    """A value of the key is written in the shape "The files" gives it."""
    if value is None:
        assert name in NONE_ABLE, name
    elif name == "late_fee":
        assert value in TABLES["late_fee"]
        assert all(type(part) in (str, int) for part in value.values())
    elif name in ("flood_zone", "pending_litigation"):
        assert type(value) is bool, name
    elif name == "policy_expires":
        assert re.fullmatch(r"2027-(0[1-9]|1[0-2])-01", value), value
    elif name in (
        "name",
        "city",
        "state",
        "kind",
        "assessment_frequency",
        "insurer",
        "short_term_rentals",
        "architectural_no_response",
        *MAINTENANCE_FACTS,
    ):
        assert type(value) is str, name
    else:
        assert type(value) is int, (name, value)


def test_facts_follow_the_rules(folders: list[Folder]) -> None:
    """protects=the answer key agrees with the world and with its own
    formulas;
    fails_when=a fact is missing, differs from `world.json`, or a derived
    figure is off;
    no_claim=six folders.
    """
    assert len(ALL_FACTS) == len(set(ALL_FACTS)) == 57
    kinds_seen = set()
    for folder, association, line in each_association(folders):
        key = association["key"]
        assert set(line) == {"association", "draws", "amendment", "facts"}
        draws = line["draws"]
        assert len(draws) == 45 == len(BOUNDS)
        assert all(
            type(draw) is int and 0 <= draw < bound
            for draw, bound in zip(draws, BOUNDS, strict=True)
        ), key
        facts = line["facts"]
        assert sorted(facts) == sorted(ALL_FACTS), key
        values, amendment = expected_facts(folder.world, association, draws)
        assert {name: facts[name]["value"] for name in ALL_FACTS} == values, key
        for name, entry in facts.items():
            assert set(entry) == {
                "value",
                "sources",
                "superseded",
                "speaks_of",
                "also_supported_by",
            }
            assert_shape(name, entry["value"])

        # The eight taken from world.json, the two counts counted there.
        for name in ("name", "city", "state", "kind", "assessment_frequency"):
            assert facts[name]["value"] == association[name]
        assert (
            facts["fiscal_year_start_month"]["value"]
            == (association["fiscal_year_start_month"])
        )
        assert facts["unit_count"]["value"] == units_of(folder.world, key) > 0
        assert facts["board_size"]["value"] == seats_of(folder.world, key) > 0

        # A minimum lease, drawn or added by the amendment, prohibits.
        if facts["minimum_lease_months"]["value"] is not None:
            assert facts["short_term_rentals"]["value"] == "prohibited"
            lease = facts["minimum_lease_months"]["sources"]
            assert len(lease) == 1
            assert facts["short_term_rentals"]["also_supported_by"] == [
                {"document": lease[0]["document"], "section": lease[0]["section"]}
            ]
        for name, entry in facts.items():
            if name != "short_term_rentals" or (
                facts["minimum_lease_months"]["value"] is None
            ):
                assert entry["also_supported_by"] == [], (key, name)

        # The amendment: null exactly when row 37 says no.
        assert (line["amendment"] is None) == (draws[AT["amended"]] >= 30)
        assert (amendment is None) == (line["amendment"] is None)
        for name, entry in facts.items():
            if amendment is None or name != amendment["fact"]:
                assert entry["superseded"] == [], (key, name)
        if amendment is not None:
            fact = amendment["fact"]
            assert line["amendment"] == {
                "fact": fact,
                "year": amendment["year"],
                "document": f"{key}:amendment",
            }
            entry = facts[fact]
            base = "bylaws" if fact == "quorum_percent" else "declaration"
            # The value the rule gives is never none and never the drawn one.
            assert entry["value"] == amendment["value"] is not None
            assert amendment["value"] != amendment["drawn"]
            assert amendment["value"] in TABLES[fact]
            # The amendment's section is the only source.
            assert [
                (source["document"], source["text"]) for source in entry["sources"]
            ] == [(f"{key}:amendment", fact_text(fact, amendment["value"]))]
            # The base section is superseded, with the drawn value.
            assert len(entry["superseded"]) == 1
            old = entry["superseded"][0]
            assert set(old) == {"document", "section", "value", "text"}
            assert old["document"] == f"{key}:{base}"
            assert old["section"] == entry["sources"][0]["section"]
            assert old["value"] == amendment["drawn"]
            assert old["text"] == (
                None
                if amendment["drawn"] is None
                else fact_text(fact, amendment["drawn"])
            )
            assert entry["speaks_of"] is None

        # A `condo` has the Moving section in its rules, the others do not.
        rules = next(d for d in folder.documents_of(key) if d["kind"] == "rules")
        headings = [section["heading"] for section in rules["sections"]]
        assert (MOVING in headings) == (association["kind"] == "condo")
        kinds_seen.add(association["kind"])
    assert kinds_seen == {"hoa", "condo", "townhome"}


def test_the_first_association_is_what_the_founder_should_see(full: Folder) -> None:
    """For seed 1 at full scale, `assoc-001` has the draws and the facts
    under "What the founder should see", written out here."""
    line = full.facts[0]
    assert line["association"] == "assoc-001"
    association = full.association("assoc-001")
    assert (association["kind"], association["state"]) == ("hoa", "FL")
    assert line["draws"] == [
        *(16, 2, 1, 2, 0, 2, 1, 3, 1, 2, 5, 1, 1, 0, 0, 1, 1, 0, 1, 1, 1, 1),
        *(16500392, 3, 1, 0, 58, 5, 2, 8, 0, 7, 7, 10, 435358, 2, 54876, 18),
        *(67562, 1, 69, 0, 38, 2, 2),
    ]
    expected = {
        "unit_count": 272,
        "year_built": 1991,
        "late_fee_grace_days": 30,
        "late_fee": {"kind": "flat", "cents": 3500},
        "overdue_interest_percent": 10,
        "pet_limit": None,
        "pet_weight_limit_lbs": 25,
        "rental_cap_percent": None,
        "minimum_lease_months": 12,
        "short_term_rentals": "prohibited",
        "quorum_percent": 25,
        "annual_meeting_month": 6,
        "meeting_notice_days": 14,
        "board_term_years": 2,
        "amendment_vote_percent": 51,
        "special_assessment_board_limit_percent": 5,
        "architectural_response_days": 45,
        "architectural_no_response": "denied",
        "fine_first_cents": 2500,
        "hearing_notice_days": 14,
        "property_coverage_cents": 856_810_662,
        "property_deductible_cents": 5_000_000,
        "liability_coverage_cents": 200_000_000,
        "fidelity_coverage_cents": 109_000_000,
        "flood_zone": False,
        "insurer": "Fenwright Assurance Mutual",
        "policy_expires": "2027-09-01",
        "reserve_study_year": 2021,
        "percent_funded": 42,
        "recommended_annual_contribution_cents": 27_465_744,
        "commercial_space_percent": 0,
        "roofing_remaining_life_years": 11,
        "roofing_replacement_cost_cents": 200_017_376,
        "painting_remaining_life_years": 3,
        "painting_replacement_cost_cents": 31_246_272,
        "paving_remaining_life_years": 19,
        "paving_replacement_cost_cents": 40_136_864,
        "pending_litigation": False,
        "developer_turnover_year": 1992,
    }
    assert {name: line["facts"][name]["value"] for name in expected} == expected
    # It has no amendment, and every maintenance fact but one is `owner`.
    assert line["amendment"] is None
    assert {name: line["facts"][name]["value"] for name in MAINTENANCE_FACTS} == {
        **dict.fromkeys(MAINTENANCE_FACTS, "owner"),
        "maintenance_common_areas": "association",
    }


def test_fact_text_names_a_month_and_refuses_what_has_no_clause() -> None:
    """A month is written by its English name in what `fact_text` gives; a
    value of none and each of the two facts stated nowhere have no clause,
    and asking for one raises ValueError."""
    for number, month in enumerate(MONTHS, start=1):
        for name in ("annual_meeting_month", "fiscal_year_start_month"):
            clause = fact_text(name, number)
            assert found(month, clause) and not re.search(r"\d", clause), clause
        expires = fact_text("policy_expires", f"2027-{number:02d}-01")
        assert found(f"{month} 1, 2027", expires), expires
    assert fact_text("late_fee_grace_days", 15) == "a grace period of 15 days"
    for name in NONE_ABLE:
        with pytest.raises(ValueError):
            fact_text(name, None)
    for name, value in (
        ("pending_litigation", True),
        ("developer_turnover_year", 1990),
    ):
        with pytest.raises(ValueError):
            fact_text(name, value)
    with pytest.raises(ValueError):
        fact_text("no_such_fact", 1)
    with pytest.raises(ValueError):
        fact_text("state", "ZZ")
    # The four facts written in many places: their text is the value's own
    # words.
    assert fact_text("name", "Davis Townhomes 2") == "Davis Townhomes 2"
    assert fact_text("city", "Port Tiny") == "Port Tiny"
    assert {fact_text("state", state) for state in STATES} == set(STATES.values())
    assert {kind: fact_text("kind", kind) for kind in KIND_WORDS} == KIND_WORDS


# --- A stub in place of the stream -------------------------------------------------


class Stream(random.Random):
    """A stream whose draws are dictated by the test: first the scripted
    numbers, then `wording` for every draw after them. Every call is
    recorded with its bound, and any call but `randrange(bound)` fails."""

    def __init__(self, script: list[int], wording: int = 0) -> None:
        super().__init__(0)
        self.script = list(script)
        self.wording = wording
        self.bounds: list[int] = []

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        assert stop is None and step == 1, "only randrange(bound) is drawn"
        self.bounds.append(start)
        value = self.script.pop(0) if self.script else self.wording
        assert 0 <= value < start, f"{value} is outside range({start})"
        return value

    def random(self) -> float:
        raise AssertionError("the stream is drawn from with randrange alone")

    def getrandbits(self, k: int) -> int:
        raise AssertionError("the stream is drawn from with randrange alone")


def scripted(**draws: int) -> list[int]:
    """The 45 draws of one association: zero, but for the rows named."""
    script = [0] * len(BOUNDS)
    for name, value in draws.items():
        script[AT[name]] = value
    return script


def test_an_added_minimum_lease_prohibits_short_stays(small_world: Written) -> None:
    """With a stream that draws no minimum lease, `allowed` for row 9, an
    amendment and `minimum_lease_months` as its fact: `short_term_rentals`
    is `prohibited`, the base declaration already says so, and the clause
    for `allowed` is found nowhere."""
    world = small_world.world
    script = scripted(
        minimum_lease_months=0, short_term_rentals=2, amended=0, amended_fact=2
    )
    built = build(world, Stream(script * len(world["associations"])))
    for line in built.facts:
        key = line["association"]
        own = [d for d in built.documents if d["association"] == key]
        facts = line["facts"]
        assert line["amendment"]["fact"] == "minimum_lease_months"
        # The amendment adds a rule where there was none: 6 months.
        lease = facts["minimum_lease_months"]
        assert lease["value"] == 6
        assert lease["superseded"] == [
            {
                "document": f"{key}:declaration",
                "section": lease["sources"][0]["section"],
                "value": None,
                "text": None,
            }
        ]
        short = facts["short_term_rentals"]
        assert short["value"] == "prohibited"
        assert short["also_supported_by"] == [
            {"document": f"{key}:amendment", "section": lease["sources"][0]["section"]}
        ]
        (source,) = short["sources"]
        assert source["document"] == f"{key}:declaration"
        assert source["text"] == fact_text("short_term_rentals", "prohibited")
        body = sections_of(own)[(source["document"], source["section"])]["body"]
        assert found(source["text"], body)
        allowed = fact_text("short_term_rentals", "allowed")
        assert not any(found(allowed, text) for text in all_texts(own))
        # The base section of the lease term says only that the declaration
        # sets no rule, and holds no clause of the fact.
        old = sections_of(own)[(f"{key}:declaration", lease["sources"][0]["section"])]
        assert not any(
            found(fact_text("minimum_lease_months", months), old["body"])
            for months in (6, 12)
        )
        assert found_any_case("term of a lease", old["body"])


def test_a_superseded_section_is_no_source_of_a_widespread_fact(
    small_world: Written,
) -> None:
    """A section the key lists as superseded is no longer in force, and is
    not listed as a source of `name`, `city`, `state` or `kind`, though
    their text is found in it. In the six folders no superseded section
    holds such a text, so this world gives every association a city whose
    name is a word of the templates, and amends every late fee: a
    deliberate break that kept the superseded section was caught by no
    other test."""
    world = json.loads(json.dumps(small_world.world))
    for association in world["associations"]:
        association["city"] = "Association"
    script = scripted(amended=0, amended_fact=1)
    built = build(world, Stream(script * len(world["associations"])))
    for line in built.facts:
        key = line["association"]
        own = [d for d in built.documents if d["association"] == key]
        sections = sections_of(own)
        (old,) = line["facts"]["late_fee"]["superseded"]
        replaced = (old["document"], old["section"])
        assert replaced[0] == f"{key}:declaration"
        # The text is found in the superseded section, and in others.
        assert found("Association", sections[replaced]["body"])
        city = line["facts"]["city"]
        assert city["value"] == "Association"
        cited = [(source["document"], source["section"]) for source in city["sources"]]
        assert replaced not in cited
        assert cited == [
            place
            for place, section in sections.items()
            if found("Association", section["body"]) and place != replaced
        ]
        assert len(cited) > 10
        # The amendment's own section, which is in force, is a source when
        # it holds the text.
        amendment = (f"{key}:amendment", old["section"])
        assert found("Association", sections[amendment]["body"])
        assert amendment in cited


# --- D1-4 --------------------------------------------------------------------------


def test_facts_are_where_the_key_says(folders: list[Folder]) -> None:
    """protects=a fact can be found in the section the key cites and nowhere
    else, and a fact stated nowhere is nowhere;
    fails_when=the cited section lacks the clause, another section holds it,
    or an unstated figure is written somewhere;
    no_claim=exact words only; a paraphrase would not be found.
    """
    for folder, association, line in each_association(folders):
        key = association["key"]
        own = folder.documents_of(key)
        sections = sections_of(own)
        facts = line["facts"]
        headings = {
            (document["kind"], section["number"]): section["heading"]
            for document in own
            for section in document["sections"]
        }
        superseded = [
            (old["document"], old["section"])
            for entry in facts.values()
            for old in entry["superseded"]
        ]

        for name, entry in facts.items():
            value = entry["value"]
            for source in entry["sources"]:
                assert set(source) == {"document", "section", "text"}
                # The text is the clause of the fact's value, and it is found
                # in the body of the cited section.
                assert source["text"] == fact_text(name, value), (key, name)
                place = (source["document"], source["section"])
                assert found(source["text"], sections[place]["body"]), (key, name)
            cited = [(s["document"], s["section"]) for s in entry["sources"]]
            if name in WIDESPREAD:
                # Exactly the sections the text is found in that the key
                # lists as superseded for no fact, in document order.
                text = fact_text(name, value)
                assert cited == [
                    place
                    for place, section in sections.items()
                    if found(text, section["body"]) and place not in superseded
                ], (key, name)
                assert any(
                    headings[(document.partition(":")[2], number)].startswith(
                        "The Property: "
                    )
                    for document, number in cited
                ), (key, name)
                continue
            # Every other fact has one source or none.
            assert len(cited) <= 1, (key, name)
            if name in UNSTATED:
                assert (cited, entry["speaks_of"]) == ([], None), (key, name)
                continue
            if value is None:
                # No source; a `speaks_of` that names a section the
                # association has, which never says the thing is allowed.
                assert cited == []
                spoken = entry["speaks_of"]
                assert set(spoken) == {"document", "section"}
                body = sections[(spoken["document"], spoken["section"])]["body"]
                for words in NEVER_SAID_OF_NONE:
                    assert not found_any_case(words, body), (key, name, words)
                # No clause of any value of its table in any section that
                # is not superseded.
                for candidate in TABLES[name]:
                    if candidate is None:
                        continue
                    clause = fact_text(name, candidate)
                    for place, section in sections.items():
                        if place not in superseded:
                            assert not found(clause, section["body"]), (key, name)
                where = (spoken["document"], spoken["section"])
            else:
                assert len(cited) == 1 and entry["speaks_of"] is None, (key, name)
                where = cited[0]
                # In no other section, apart from a superseded one.
                for place, section in sections.items():
                    if place != where and place not in superseded:
                        assert not found(entry["sources"][0]["text"], section["body"])
            # The fact is in the article, or under the heading, that the
            # table of draws names for it.
            kind, heading = STATED_IN[name]
            where_kind = where[0].partition(":")[2]
            if where_kind == "amendment":
                assert entry["superseded"], (key, name)
                where_kind = entry["superseded"][0]["document"].partition(":")[2]
            assert where_kind == kind, (key, name)
            written = headings[(where_kind, where[1])]
            if kind in ARTICLES:
                assert written.startswith(f"{heading}: "), (key, name)
            else:
                assert written == heading, (key, name)

            for old in entry["superseded"]:
                body = sections[(old["document"], old["section"])]["body"]
                if old["value"] is None:
                    # No clause of the fact, and none of the six words.
                    assert old["text"] is None
                    for candidate in TABLES[name]:
                        if candidate is not None:
                            assert not found(fact_text(name, candidate), body)
                    for words in NEVER_SAID_OF_NONE:
                        assert not found_any_case(words, body), (key, name, words)
                else:
                    # The old clause and not the new one.
                    assert found(old["text"], body), (key, name)
                    assert not found(fact_text(name, value), body), (key, name)

        # The two facts stated nowhere: none of the five words anywhere.
        for text in all_texts(own):
            for words in NEVER_WRITTEN:
                assert not found_any_case(words, text), (key, words, text)

        # Rule 10: each subject phrase is found in its fact's section, and
        # in no body the rule does not allow.
        phrases = {**SUBJECT_PHRASES, "insurer": facts["insurer"]["value"]}
        for name, phrase in phrases.items():
            entry = facts[name]
            allowed = [(s["document"], s["section"]) for s in entry["sources"]]
            allowed += [(s["document"], s["section"]) for s in entry["superseded"]]
            if entry["speaks_of"] is not None:
                spoken = entry["speaks_of"]
                allowed.append((spoken["document"], spoken["section"]))
            home = allowed[0]
            assert found_any_case(phrase, sections[home]["body"]), (key, name)
            for place, section in sections.items():
                if place not in allowed:
                    assert not found_any_case(phrase, section["body"]), (
                        key,
                        name,
                        place,
                    )


# --- D1-4a -------------------------------------------------------------------------


def values_taken(folders: list[Folder]) -> dict[str, list[Any]]:
    """Every value each stated fact can take: those of its table, and for a
    fact drawn from a range or taken from world.json those it takes in the
    six folders, the superseded ones among them."""
    taken: dict[str, list[Any]] = {}
    for name, table in TABLES.items():
        # A table names some values more than once: each is taken once here.
        taken[name] = []
        for value in table:
            if value is not None and value not in taken[name]:
                taken[name].append(value)
    taken["short_term_rentals"] = ["prohibited", "allowed"]
    taken["flood_zone"] = [True, False]
    for name in MAINTENANCE_FACTS:
        taken[name] = list(MAINTAINERS)
    for _, _, line in each_association(folders):
        for name, entry in line["facts"].items():
            if name in WIDESPREAD or name in UNSTATED:
                continue
            for value in (entry["value"], *(o["value"] for o in entry["superseded"])):
                if value is not None and value not in taken.setdefault(name, []):
                    taken[name].append(value)
    return taken


def test_clauses_do_not_overlap(folders: list[Folder]) -> None:
    """protects=one fact's words are never taken for another's;
    fails_when=a clause of one fact or value is inside another's;
    no_claim=values of a range are those of six folders.
    """
    taken = values_taken(folders)
    assert sorted(taken) == sorted(
        name for name in ALL_FACTS if name not in WIDESPREAD and name not in UNSTATED
    )
    clauses = [
        (name, fact_text(name, value))
        for name, values in taken.items()
        for value in values
    ]
    # Two values give two clauses, of one fact and of two.
    assert len({clause for _, clause in clauses}) == len(clauses)
    assert all(clause == clause.strip() and clause for _, clause in clauses)
    overlaps = [
        (first, one, second, other)
        for first, one in clauses
        for second, other in clauses
        # The plain search first: it is the cheap one.
        if one != other and one in other and found(one, other)
    ]
    assert overlaps == []
    # A fact drawn from a range does take many values in the six folders.
    assert len(taken["unit_count"]) > 30 and len(taken["year_built"]) > 20

    for folder, association, line in each_association(folders):
        key = association["key"]
        own = folder.documents_of(key)
        facts = line["facts"]
        # What the key gives for each section: the text of its sources and
        # of its superseded entries.
        given: dict[tuple[str, str], list[str]] = {}
        sourced: dict[tuple[str, str], list[str]] = {}
        for name, entry in facts.items():
            for source in entry["sources"]:
                place = (source["document"], source["section"])
                given.setdefault(place, []).append(source["text"])
                sourced.setdefault(place, []).append(name)
            for old in entry["superseded"]:
                place = (old["document"], old["section"])
                if old["text"] is not None:
                    given.setdefault(place, []).append(old["text"])
                sourced.setdefault(place, []).append(name)
        # Every digit of every body, and every number written in words,
        # lies inside such a clause, inside the association's name or, in
        # an amendment, inside the replaced section's number.
        for document in own:
            for section in document["sections"]:
                place = (document["key"], section["number"])
                clauses_here = [*given.get(place, []), association["name"]]
                if document["kind"] == "amendment":
                    clauses_here.append(section["number"])
                rest = without(section["body"], clauses_here)
                assert not re.search(r"\d", rest), (place, rest)
                for word in NUMBER_WORDS:
                    assert not found_any_case(word, rest), (place, word)
        # A section that is the source of one of the four amendable facts,
        # or superseded for it, is the source of no other fact but the four
        # written in many places.
        for names in sourced.values():
            if any(name in AMENDABLE for name in names):
                assert [n for n in names if n not in WIDESPREAD] == [
                    next(n for n in names if n in AMENDABLE)
                ], (key, names)
        # An amendment's section holds no clause of any value of its fact
        # but the new one.
        if line["amendment"] is not None:
            fact = line["amendment"]["fact"]
            amendment = next(d for d in own if d["kind"] == "amendment")
            body = amendment["sections"][0]["body"]
            for value in taken[fact]:
                assert found(fact_text(fact, value), body) == (
                    value == facts[fact]["value"]
                ), (key, value)

    # In the module's list of sections every section of a declaration has
    # three wordings, and every section of bylaws and of rules, and the
    # amendment's entry, at least two.
    texts = load_wordings()
    seen = {"declaration": 0, "bylaws": 0, "rules": 0, "amendment": 0}
    for section in SECTIONS:
        count = documents.wording_count(section, texts)
        assert 1 <= count <= 3, section
        if section.document == "declaration":
            assert count == 3, section
        elif section.document in ("bylaws", "rules", "amendment"):
            assert count >= 2, section
        if section.document in seen:
            seen[section.document] += 1
    assert seen["amendment"] == 1 and min(seen.values()) >= 1
    assert seen["rules"] == 9
    # The amendment's entry is one entry whichever fact is amended: each of
    # the four templates has that many wordings.
    assert {len(texts[f"amendment_{fact}"]) for fact in AMENDABLE} == {
        documents.wording_count(SECTIONS[-1], texts)
    }


# --- D1-5 --------------------------------------------------------------------------


def template_pattern(wording: str, known: dict[str, str]) -> str:
    """A wording as a pattern a body must match: a placeholder that is
    known stands as its text, any other as some text."""
    pattern = ""
    for part in re.split(r"(\{[a-z_]+\})", wording):
        if not re.fullmatch(r"\{[a-z_]+\}", part):
            pattern += re.escape(part)
        elif part[1:-1] in known:
            pattern += re.escape(known[part[1:-1]])
        else:
            pattern += ".+"
    return pattern


def test_draw_order(small_world: Written) -> None:
    """protects=adding nothing moves an association's draws;
    fails_when=a draw is skipped for a kind, or the order or a bound differs
    from the table;
    no_claim=a stub stands in for the stream.
    """
    world = small_world.world
    associations = sorted(world["associations"], key=lambda a: a["key"])
    assert sorted(a["kind"] for a in associations) == ["condo", "hoa", "townhome"]
    # The second association is amended, in its late fee; the others not.
    script = (
        scripted(amended=99)
        + scripted(amended=0, amended_fact=1, late_fee=4)
        + scripted(amended=99)
    )
    entries = len(SECTIONS)
    bodies: list[dict[tuple[str, str], str]] = []
    for wording in (0, 1, 2):
        stream = Stream(script, wording)
        built = build(world, stream)
        # First three runs of 45 draws, one for each association in key
        # order, each in the order of the table with the table's bounds.
        assert stream.bounds[: 3 * 45] == BOUNDS * 3
        # Then three runs of one draw of bound 3 for each entry of the list
        # of sections: equal in length and in every bound, whatever the
        # kind and whether or not the association has the section.
        assert stream.bounds[3 * 45 :] == [3] * (3 * entries)
        assert [line["association"] for line in built.facts] == [
            a["key"] for a in associations
        ]
        assert [line["draws"] for line in built.facts] == [
            script[at : at + 45] for at in (0, 45, 90)
        ]
        assert [line["amendment"] is not None for line in built.facts] == [
            False,
            True,
            False,
        ]
        bodies.append(
            {
                (document["key"], section["number"]): section["body"]
                for document in built.documents
                for section in document["sections"]
            }
        )
    # The three builds have the same sections.
    assert set(bodies[0]) == set(bodies[1]) == set(bodies[2])

    # Each section's body is its template's wording at the number the stub
    # gave, modulo the number of wordings the section has. The templates
    # are read here, from the files the module's list names.
    checked = {1: 0, 2: 0, 3: 0}
    for association in associations:
        key, kind = association["key"], association["kind"]
        known = {
            "name": association["name"],
            "city": association["city"],
            "state": STATES[association["state"]],
        }
        for section in SECTIONS:
            if section.document == "amendment":
                if key != associations[1]["key"]:
                    continue
                template = "amendment_late_fee"
                place = (f"{key}:amendment", "4.3")
                known = {**known, "section": "4.3"}
            else:
                if kind not in section.kinds:
                    assert (f"{key}:{section.document}", section.number) not in bodies[
                        0
                    ]
                    continue
                template = section.template
                place = (f"{key}:{section.document}", section.number)
            path = documents.DOCUMENT_TEMPLATE_DIR / f"{template}.txt"
            wordings = path.read_text(encoding="ascii").splitlines()
            assert len(set(wordings)) == len(wordings), template
            checked[len(wordings)] += 1
            for wording in (0, 1, 2):
                chosen = wordings[wording % len(wordings)]
                body = bodies[wording][place]
                assert re.fullmatch(template_pattern(chosen, known), body), (
                    place,
                    wording,
                )
            shown = [bodies[wording][place] for wording in (0, 1, 2)]
            if len(wordings) == 3:
                # Each of the three.
                assert len(set(shown)) == 3, place
            elif len(wordings) == 2:
                # Its first for 0 and for 2, its second for 1.
                assert shown[0] == shown[2] != shown[1], place
            else:
                assert len(set(shown)) == 1, place
    assert checked[3] >= 3 * 11 and checked[2] >= 3 * (7 + 8) and checked[1] == 0
    assert sum(checked.values()) == len(bodies[0])


def test_the_draws_are_the_tables_own(folders: list[Folder]) -> None:
    """The module's list of draws is the spec's table: 45 bounds in the
    table's order, and each of the six folders was drawn from a stream
    seeded with the seed and the documents' offset, the 45 draws of every
    association before any wording draw."""
    assert [bound for _, bound in documents.DRAWS] == BOUNDS
    assert documents.WORDING_DRAW == 3
    for folder in folders:
        stream = random.Random(folder.world["seed"] + 4_000_003)
        for line in folder.facts:
            assert line["draws"] == [stream.randrange(bound) for bound in BOUNDS]


# --- D1-6 --------------------------------------------------------------------------

DRAWS_SHA256 = "027b529fc0cf6bfea67000e7c24fb50e825ff77d0e8a79fb8b425366a98644f8"


def test_documents_vary(full: Folder) -> None:
    """protects=associations differ enough to tell apart;
    fails_when=a value of a table never occurs, or two declarations are
    mostly the same text;
    no_claim=seed 1 full only.
    """
    lines = full.facts
    all_draws = [line["draws"] for line in lines]
    assert len(lines) == 50
    text = "".join(",".join(str(draw) for draw in draws) + "\n" for draws in all_draws)
    assert hashlib.sha256(text.encode("ascii")).hexdigest() == DRAWS_SHA256

    # The counts under "What the founder should see", each from `draws`.
    amended = [draws for draws in all_draws if draws[AT["amended"]] < 30]
    assert len(amended) == 18
    by_fact = [AMENDABLE[draws[AT["amended_fact"]]] for draws in amended]
    assert {fact: by_fact.count(fact) for fact in AMENDABLE} == {
        "quorum_percent": 5,
        "minimum_lease_months": 5,
        "rental_cap_percent": 4,
        "late_fee": 4,
    }
    assert len(full.documents) == 5 * 50 + 18 == 268
    assert sum(1 for draws in all_draws if draws[AT["pending_litigation"]] < 12) == 12
    # Every value of every table of rows 2 to 22 other than row 11 is drawn
    # for at least one association.
    for row in range(1, 22):
        if row == AT["annual_meeting_month"]:
            continue
        assert {draws[row] for draws in all_draws} == set(range(BOUNDS[row])), row
    # 18 have short-term rentals prohibited by a drawn minimum lease where
    # row 9 drew something else.
    assert (
        sum(
            1
            for draws in all_draws
            if TABLES["minimum_lease_months"][draws[AT["minimum_lease_months"]]]
            is not None
            and TABLES["short_term_rentals"][draws[AT["short_term_rentals"]]]
            != "prohibited"
        )
        == 18
    )

    # No two associations have the same body in more than two thirds of the
    # declaration sections both have, matched by number, with the text of
    # each one's name, city and state taken out.
    declarations = []
    for line in lines:
        key = line["association"]
        declaration = next(
            d for d in full.documents_of(key) if d["kind"] == "declaration"
        )
        own = [line["facts"][name]["sources"][0]["text"] for name in WIDESPREAD[:3]]
        declarations.append(
            {
                section["number"]: without(section["body"], own)
                for section in declaration["sections"]
            }
        )
    for at, first in enumerate(declarations):
        for second in declarations[at + 1 :]:
            shared = [number for number in first if number in second]
            same = sum(1 for number in shared if first[number] == second[number])
            assert len(shared) >= 11
            assert 3 * same <= 2 * len(shared), (at, same, len(shared))


# --- D1-7 --------------------------------------------------------------------------


def test_nothing_real_in_documents(folders: list[Folder]) -> None:
    """protects=no real address, number, statute or insurer is in the text;
    fails_when=a pattern of the list is found;
    no_claim=patterns only; a real name outside them would pass.
    """
    email = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+")
    statute = re.compile(r"\b(Statute|Chapter|Code)s?\s+\d", re.IGNORECASE)
    checked = 0
    for folder in folders:
        texts = all_texts(folder.documents)
        for line in folder.facts:
            for entry in line["facts"].values():
                texts += [source["text"] for source in entry["sources"]]
                texts += [
                    old["text"]
                    for old in entry["superseded"]
                    if old["text"] is not None
                ]
        for text in texts:
            assert all(
                address.lower().endswith("@example.com")
                for address in email.findall(text)
            ), text
            assert "@" not in text or "@example.com" in text.lower(), text
            assert not re.search(r"\d{10}", text), text
            assert "\N{SECTION SIGN}" not in text, text
            assert not statute.search(text), text
            checked += 1
    assert checked > 10_000

    # The 48 insurer names the two lists of row 28 make, and no other.
    names = [
        f"{name} {kind} Mutual" for name in INSURER_NAMES for kind in INSURER_KINDS
    ]
    assert len(set(names)) == 48
    assert [
        f"{name} {kind} {documents.INSURER_SUFFIX}"
        for name in documents.INSURER_NAMES
        for kind in documents.INSURER_KINDS
    ] == names
    insurers = {
        line["facts"]["insurer"]["value"] for folder in folders for line in folder.facts
    }
    assert insurers <= set(names) and len(insurers) > 20


# --- D1-8 --------------------------------------------------------------------------


def test_build_documents_checks_the_pinned_hashes(
    folders: list[Folder], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`build_documents` exits 0 for seed 1 at full scale with the pinned
    hashes, 1 when either pinned hash is another, and 0 for another seed
    whatever the hashes; it removes the report of an earlier load."""
    full, other = folders[-1], folders[1]
    before = {
        name: (full.path / name).read_bytes() for name in (DOCUMENTS_FILE, FACTS_FILE)
    }
    (full.path / REPORT_FILE).write_text("{}")
    ran = run("build_documents", full.path)
    assert ran.exit_code == 0, ran.output
    assert "both files are the pinned ones" in ran.output
    assert "268 documents of 50 associations, 18 of them amendments" in ran.output
    assert documents.DOCUMENTS_SHA256 in ran.output
    assert documents.FACTS_SHA256 in ran.output
    assert not (full.path / REPORT_FILE).exists()
    # No line of either file is printed.
    assert "Declaration" not in ran.output and "assoc-" not in ran.output
    for name, content in before.items():
        assert (full.path / name).read_bytes() == content
        assert hashlib.sha256(content).hexdigest() in ran.output

    for constant in ("DOCUMENTS_SHA256", "FACTS_SHA256"):
        with monkeypatch.context() as patch:
            patch.setattr(documents, constant, "0" * 64)
            ran = run("build_documents", full.path)
            assert ran.exit_code == 1, constant
            assert "does not hold the pinned files" in ran.output
            # Another seed is not held to the hashes, whatever they are.
            (other.path / REPORT_FILE).write_text("{}")
            ran = run("build_documents", other.path)
            assert ran.exit_code == 0, ran.output
            assert "no hash is pinned for this seed and scale" in ran.output
            assert not (other.path / REPORT_FILE).exists()
    assert run("build_documents", full.path).exit_code == 0


def test_build_documents_needs_a_world(tmp_path: Path) -> None:
    """With no world.json in the folder `build_documents` exits 1 with one
    line that names it, and writes nothing; so does `write_documents`."""
    (tmp_path / REPORT_FILE).write_text("{}")
    ran = run("build_documents", tmp_path)
    assert ran.exit_code == 1
    assert ran.output.count("\n") == 0 and str(tmp_path / WORLD_FILE) in ran.output
    assert [path.name for path in tmp_path.iterdir()] == [REPORT_FILE]
    with pytest.raises(DocumentsError) as error:
        write_documents(tmp_path)
    assert str(tmp_path / WORLD_FILE) in error.value.reason
    assert [path.name for path in tmp_path.iterdir()] == [REPORT_FILE]
    # A world.json that does not parse, or that lacks what the documents
    # are worked out from, stops it as well.
    (tmp_path / WORLD_FILE).write_text("[]")
    assert run("build_documents", tmp_path).exit_code == 1
    (tmp_path / WORLD_FILE).write_text('{"seed": 1, "scale": "small"}')
    ran = run("build_documents", tmp_path)
    assert ran.exit_code == 1 and "associations" in ran.output
    assert sorted(path.name for path in tmp_path.iterdir()) == [REPORT_FILE, WORLD_FILE]


SOURCE = Path(documents.__file__).read_text()
TREE = ast.parse(SOURCE)


def test_the_module_imports_nothing_of_the_application() -> None:
    """world/documents.py imports nothing from `ledger`, `actions`,
    `documents` or `django`, and from `world.generator` only `dump_line`
    and the names of the world's files."""
    modules = []
    from_generator = []
    for node in ast.walk(TREE):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            modules.append(node.module)
            if node.module == "world":
                modules += [f"world.{alias.name}" for alias in node.names]
            if node.module == "world.generator":
                from_generator += [alias.name for alias in node.names]
    assert modules, "the module's imports were read"
    for module in modules:
        root = module.split(".")[0]
        assert root not in ("ledger", "actions", "documents", "django"), module
    assert "world.generator" in modules and "world.params" in modules
    assert set(from_generator) <= {"dump_line", "WORLD_FILE", "EVENTS_FILE"}
    assert "dump_line" in from_generator and "WORLD_FILE" in from_generator
    assert [m for m in modules if m.startswith("world.")] == [
        "world.params",
        "world.generator",
    ]


def world_rule_faults(tree: ast.AST) -> list[str]:
    """Each place a module breaks the world's rules, read from its syntax
    tree: a draw that is not `randrange`, a set, or a clock."""
    faults = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id in ("rng", "stream") and node.attr != "randrange":
                faults.append(f"draws with {node.attr}")
            if node.value.id == "random" and node.attr != "Random":
                faults.append(f"uses random.{node.attr}")
        if isinstance(node, ast.Set | ast.SetComp):
            faults.append("builds a set")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("set", "frozenset")
        ):
            faults.append(f"calls {node.func.id}")
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in ("time", "datetime"):
                    faults.append(f"imports {alias.name}")
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in (
            "time",
            "datetime",
            "random",
        ):
            faults.append(f"imports from {node.module}")
    return faults


def test_the_module_keeps_the_worlds_rules() -> None:
    """Checked on the syntax tree of world/documents.py, so that the words
    of a clause cannot trip the check: the stream is drawn from with
    `randrange` alone, nothing calls `set` or builds a set, and nothing
    imports `time` or `datetime`. There is one stream, seeded with the seed
    and the documents' offset."""
    assert world_rule_faults(TREE) == []
    drawn_from = [
        ast.unparse(node.func.value)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "randrange"
    ]
    # The 45 draws of an association, and its wording draws.
    assert drawn_from == ["rng", "rng"]
    streams = [
        ast.unparse(node)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "random.Random"
    ]
    assert streams == ["random.Random(world['seed'] + params.DOCUMENTS_SEED_OFFSET)"]


@pytest.mark.parametrize(
    "line",
    [
        "value = rng.choice(values)",
        "rng.shuffle(values)",
        "value = stream.random()",
        "value = random.randrange(3)",
        "seen = {1, 2}",
        "seen = {value for value in values}",
        "seen = set(values)",
        "seen = frozenset(values)",
        "import time",
        "import datetime",
        "from datetime import date",
        "from random import randrange",
    ],
)
def test_the_rule_check_sees_each_form(line: str) -> None:
    """The check behind test_the_module_keeps_the_worlds_rules reports
    every way of breaking the rules that it names, and passes what the
    module needs."""
    assert world_rule_faults(ast.parse(f"import json\n{line}\n")) != []
    needed = (
        "import random\n"
        "rng = random.Random(seed + 3)\n"
        "draws = [rng.randrange(bound) for bound in bounds]\n"
        "place = {'document': key, 'section': number}\n"
        "words = 'no set, no clock and no random.choice in a clause'\n"
    )
    assert world_rule_faults(ast.parse(needed)) == []
