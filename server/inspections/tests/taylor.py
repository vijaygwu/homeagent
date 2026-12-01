"""The spec's fixture for the letter (docs/specs/m4-7-1-inspections.md,
"The letter"): the made-up company, association, home and declaration the
spec names, a round of 2025-02-12 and one of 2025-03-12, the two
observations, and the two letters as the spec writes them, character by
character.

Not a test module. The texts stand here once, so that the test of the
letter alone (test_letter.py) and the test of the stored notice
(test_notice.py) hold the same characters. Nothing here is read from the
code under test: every word of a letter is written out below.

Every name is made up for this project, and the one address is at
example.com.
"""

from dataclasses import dataclass
from uuid import UUID

from accounts.bootstrap import create_company
from actions.actor import Actor
from conftest import PASSWORD, executed, staff_actor
from inspections.tests.support import ROUND, RULE, added, png
from ledger.tests.actors import system_actor

COMPANY = "Example Management"
ASSOCIATION = "Taylor Homeowners Association"
LABEL = "0042"
STREET = "961 Ashlee Grove"
CITY = "Springfield"
POSTAL_CODE = "32003"

DECLARATION_TITLE = (
    "Declaration of Covenants, Conditions and Restrictions of "
    "Taylor Homeowners Association"
)
# The section the letter quotes.
SECTION_NUMBER = "5.8"
SECTION_HEADING = "Maintenance: Landscaping of a Lot"
SECTION_BODY = (
    "Under this Declaration, the landscaping of a lot is maintained by the "
    "owner of the home. The duty covers lawns, plants and trees on the lot "
    "itself."
)
# A second section of the same declaration, written for this project, for
# a rule line that is recorded again and then cites another section.
OTHER_SECTION_NUMBER = "5.9"
OTHER_SECTION_HEADING = "Maintenance: Trees and Shrubs"
OTHER_SECTION_BODY = (
    "Trees and shrubs on a lot are trimmed by the owner of the home, so that "
    "they stay clear of the walk and of the street's edge."
)

FIRST_ROUND = "2025-02-12"
SECOND_ROUND = "2025-03-12"
FIRST_OBSERVATION = (
    "The front lawn has not been mowed and weeds stand above the door's sill."
)
SECOND_OBSERVATION = "Grass and weeds still stand above the door's sill."

# The first notice's two days, as the spec's letter carries them, and the
# second's: two days after its round, with fourteen days to put it right,
# as the first has.
FIRST_NOTICE_DATE = "2025-02-14"
FIRST_CURE_BY = "2025-02-28"
SECOND_NOTICE_DATE = "2025-03-14"
SECOND_CURE_BY = "2025-03-28"

# The first notice, exactly as the spec writes it. The first two lines are
# one paragraph, the paragraphs are divided by one empty line, and nothing
# stands after the last full stop.
FIRST_LETTER = (
    "Example Management\n"
    "On behalf of Taylor Homeowners Association\n"
    "\n"
    "February 14, 2025\n"
    "\n"
    "To the owner of 0042, 961 Ashlee Grove, Springfield 32003\n"
    "\n"
    "Notice 1 about the lawn\n"
    "\n"
    "On February 12, 2025, during an inspection of the community, this was "
    "seen at the home: The front lawn has not been mowed and weeds stand "
    "above the door's sill.\n"
    "\n"
    "Declaration of Covenants, Conditions and Restrictions of Taylor "
    "Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, "
    "says:\n"
    "\n"
    "Under this Declaration, the landscaping of a lot is maintained by the "
    "owner of the home. The duty covers lawns, plants and trees on the lot "
    "itself.\n"
    "\n"
    "Please put this right by February 28, 2025.\n"
    "\n"
    "If you have put it right already, or if you believe this notice is a "
    "mistake, contact Example Management."
)

# The second notice, made after the second sighting, written out whole.
SECOND_LETTER = (
    "Example Management\n"
    "On behalf of Taylor Homeowners Association\n"
    "\n"
    "March 14, 2025\n"
    "\n"
    "To the owner of 0042, 961 Ashlee Grove, Springfield 32003\n"
    "\n"
    "Notice 2 about the lawn\n"
    "\n"
    "On February 12, 2025, during an inspection of the community, this was "
    "seen at the home: The front lawn has not been mowed and weeds stand "
    "above the door's sill. It was seen again on March 12, 2025: Grass and "
    "weeds still stand above the door's sill.\n"
    "\n"
    "Declaration of Covenants, Conditions and Restrictions of Taylor "
    "Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, "
    "says:\n"
    "\n"
    "Under this Declaration, the landscaping of a lot is maintained by the "
    "owner of the home. The duty covers lawns, plants and trees on the lot "
    "itself.\n"
    "\n"
    "Please put this right by March 28, 2025.\n"
    "\n"
    "If you have put it right already, or if you believe this notice is a "
    "mistake, contact Example Management."
)

# The four differences the spec names between the two, each as the text
# of the first and the text that stands in its place in the second: the
# date, the number, the day to put it right by, and one more sentence at
# the end of the paragraph of what was seen, after a space.
FOUR_DIFFERENCES = (
    ("\n\nFebruary 14, 2025\n\n", "\n\nMarch 14, 2025\n\n"),
    ("\n\nNotice 1 about", "\n\nNotice 2 about"),
    ("put this right by February 28, 2025.", "put this right by March 28, 2025."),
    (
        "above the door's sill.\n\nDeclaration",
        (
            "above the door's sill. It was seen again on March 12, 2025: Grass "
            "and weeds still stand above the door's sill.\n\nDeclaration"
        ),
    ),
)


@dataclass(frozen=True)
class Taylor:
    """The spec's fixture in the database: the ids of what was made, and
    the two actors a test calls a command as."""

    company_id: UUID
    # The company's admin, a staff member, and the system actor.
    admin: Actor
    system: Actor
    association_id: UUID
    unit_id: UUID
    document_id: UUID
    # The lawn's rule line, which cites section 5.8.
    rule_id: UUID
    first_round: UUID
    second_round: UUID
    # The home's photograph of each round. Neither holds a finding yet.
    first_photograph: UUID
    second_photograph: UUID


def build_taylor() -> Taylor:
    """The spec's fixture, made through the bootstrap function and through
    commands, inside the test's transaction: the company "Example
    Management", the association "Taylor Homeowners Association", the home
    0042, the declaration with its sections 5.8 and 5.9, a rule line for
    the lawn that cites 5.8, the rounds of 2025-02-12 and 2025-03-12, and
    one photograph of the home in each, added by the system actor. The
    company is left set."""
    company_id, admin_id = create_company(COMPANY, "admin@example.com", PASSWORD)
    admin = staff_actor(admin_id)
    system = system_actor(company_id)
    association_id = executed(
        "create_association", {"name": ASSOCIATION, "kind": "hoa", "state": "FL"}, admin
    )["association_id"]
    unit_id = executed(
        "create_unit",
        {
            "association_id": association_id,
            "label": LABEL,
            "street": STREET,
            "city": CITY,
            "postal_code": POSTAL_CODE,
        },
        admin,
    )["unit_id"]
    document_id = executed(
        "record_document",
        {
            "association_id": association_id,
            "kind": "declaration",
            "title": DECLARATION_TITLE,
            "effective_date": "2020-01-01",
            "sections": [
                {
                    "number": SECTION_NUMBER,
                    "heading": SECTION_HEADING,
                    "body": SECTION_BODY,
                },
                {
                    "number": OTHER_SECTION_NUMBER,
                    "heading": OTHER_SECTION_HEADING,
                    "body": OTHER_SECTION_BODY,
                },
            ],
        },
        admin,
    )["document_id"]
    rule_id = executed(
        RULE,
        {
            "association_id": association_id,
            "kind": "lawn",
            "document_id": document_id,
            "section_number": SECTION_NUMBER,
            "pickup_weekday": None,
            "in_force": True,
        },
        admin,
    )["rule_id"]
    rounds = [
        UUID(
            executed(
                ROUND, {"association_id": association_id, "walked_on": day}, admin
            )["round_id"]
        )
        for day in (FIRST_ROUND, SECOND_ROUND)
    ]
    photographs = [
        added(system, round_id, unit_id, png(tail=tail))
        for round_id, tail in zip(rounds, (b"February", b"March"), strict=True)
    ]
    return Taylor(
        company_id=company_id,
        admin=admin,
        system=system,
        association_id=UUID(association_id),
        unit_id=UUID(unit_id),
        document_id=UUID(document_id),
        rule_id=UUID(rule_id),
        first_round=rounds[0],
        second_round=rounds[1],
        first_photograph=photographs[0],
        second_photograph=photographs[1],
    )
