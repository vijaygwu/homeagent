"""The demo's new association, Quillmere Commons: a made-up homeowners
association whose documents nobody has read yet
(docs/specs/m5-1-association-onboarding.md, "The demo and the gate").

It is no association of world.json and draws nothing: every fact is written
here, and the documents are written from them by the made-up world's own
templates, so that its wordings are the world's. Four things are its own:

- the declaration says 84 homes, and 82 are recorded;
- section 9.1 of the declaration sets a first fine, and section 8 of the
  rules sets another;
- no section says anything of heating and cooling;
- section 8 of the rules says nothing of how long before a hearing its
  notice is given.

An amendment changes the late fee from $35.00 to $50.00.

It keeps the world's rules: no clock, no set, no random call and no file
written. The documents follow no state's law and are not legal texts.
"""

from typing import Any

from world import documents as world_documents
from world.documents import DRAWS, SECTIONS, fact_text

Json = dict[str, Any]

KEY = "quillmere"
NAME = "Quillmere Commons"
KIND = "hoa"
STATE = "TX"
CITY = "Ellerby Ford"
POSTAL_CODE = "75999"
FISCAL_YEAR_START_MONTH = 1

HOMES_IN_THE_DECLARATION = 84
DIRECTORS = 5
FIRST_FINE_OF_THE_DECLARATION_CENTS = 2_500

# The homes that are recorded, each with its label and its street: 41 on each
# of two streets.
_STREETS = ("Quillmere Way", "Hatchet Pond Lane")
_HOMES_A_STREET = 41
HOMES: tuple[tuple[str, str], ...] = tuple(
    (f"{at * _HOMES_A_STREET + number:04d}", f"{100 + 2 * number} {street}")
    for at, street in enumerate(_STREETS)
    for number in range(1, _HOMES_A_STREET + 1)
)

# What the templates' figures are worked out from.
_ASSOCIATION: Json = {
    "key": KEY,
    "name": NAME,
    "kind": KIND,
    "city": CITY,
    "state": STATE,
    "assessment_frequency": "quarterly",
    "fiscal_year_start_month": FISCAL_YEAR_START_MONTH,
    "opening_reserve_cash_cents": 41_280_000,
    "assessment_cents_2025": 31_500,
    "reserve_cents_2025": 7_250,
}

# Which entry of its table each fact takes, by the name of the world's draw.
# One that is not named takes the first.
_CHOSEN = {
    "year_built": 29,  # 2004
    "late_fee_grace_days": 1,  # 15 days
    "late_fee": 1,  # $35.00, which the amendment makes $50.00
    "overdue_interest_percent": 3,  # 12 percent
    "pet_limit": 1,  # 2
    "pet_weight_limit_lbs": 3,  # 40 pounds
    "rental_cap_percent": 4,  # 20 percent
    "minimum_lease_months": 2,  # 12 months
    "quorum_percent": 2,  # 25 percent
    "annual_meeting_month": 9,  # October
    "meeting_notice_days": 1,  # 14 days
    "board_term_years": 1,  # 2 years
    "amendment_vote_percent": 1,  # 67 percent
    "special_assessment_board_limit_percent": 1,  # 10 percent
    "architectural_response_days": 1,  # 45 days
    "architectural_no_response": 1,  # denied
    "fine_first_cents": 1,  # $50.00
    "property_coverage": 4_000_000,
    "property_deductible_cents": 1,
    "liability_coverage_cents": 1,
    "flood_zone": 99,
    "insurer_name": 4,
    "insurer_kind": 2,
    "policy_renewal_month": 5,
    "reserve_study_year": 2,
    "percent_funded": 28,
    "recommended_contribution_percent": 15,
    "roofing_life": 11,
    "roofing_cost": 90_000,
    "painting_life": 4,
    "painting_cost": 45_000,
    "paving_life": 17,
    "paving_cost": 62_000,
    "pending_litigation": 99,
    "amended": 0,
    "amended_fact": 1,  # the late fee
    "amended_year": 4,  # 2019
}


def _enforcement() -> str:
    fine = fact_text("fine_first_cents", FIRST_FINE_OF_THE_DECLARATION_CENTS)
    return (
        "The Association may enforce this Declaration by written notice, by "
        f"suspending the use of the amenities and by {fine}. An owner is given "
        "the chance to be heard before a fine is imposed."
    )


def _fines(values: Json) -> str:
    first, second, later = (
        fact_text(name, values[name])
        for name in ("fine_first_cents", "fine_second_cents", "fine_later_cents")
    )
    return (
        f"A breach of these Rules may be fined. The schedule is {first}, {second} "
        f"and {later} of the same rule. Before any fine is imposed, the owner may "
        "speak at a hearing."
    )


def documents() -> list[Json]:
    """The five documents and the amendment, which comes last, as the lines of
    documents.jsonl hold them."""
    facts = world_documents.association_facts(
        _ASSOCIATION,
        HOMES_IN_THE_DECLARATION,
        DIRECTORS,
        [_CHOSEN.get(name, 0) for name, _ in DRAWS],
    )
    written = world_documents.association_documents(
        _ASSOCIATION, facts, [0] * len(SECTIONS), world_documents.load_wordings()
    )
    for document in written:
        sections: list[Json] = document["sections"]
        if document["kind"] == "declaration":
            document["sections"] = _own_declaration(sections)
        elif document["kind"] == "rules":
            for section in sections:
                if section["heading"] == "Fines":
                    section["body"] = _fines(facts.values)
    return written


def _own_declaration(sections: list[Json]) -> list[Json]:
    """The declaration's sections without the one on heating and cooling, with
    those of its article after it numbered one less, and with a first fine
    among the remedies."""
    left_out = next(
        section
        for section in sections
        if section["heading"] == "Maintenance: Heating and Cooling"
    )
    article, place = left_out["number"].split(".")
    kept = []
    for section in sections:
        if section is left_out:
            continue
        own_article, own_place = section["number"].split(".")
        if own_article == article and int(own_place) > int(place):
            section["number"] = f"{article}.{int(own_place) - 1}"
        if section["heading"] == "Enforcement: Remedies":
            section["body"] = _enforcement()
        kept.append(section)
    return kept
