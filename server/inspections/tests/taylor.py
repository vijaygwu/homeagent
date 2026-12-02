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


# --- The standards of upkeep (docs/specs/m4-7-3-three-more-kinds.md) ----------------

# A second document of the same association, written for this project: one
# section for each of the three kinds that came after the first three. No
# rule line cites it until a test records one. Its texts stand here once,
# written out, and are read from no template.
UPKEEP_TITLE = "Standards for the Upkeep of Homes"
UPKEEP_EFFECTIVE = "2025-01-01"
WEEDS_BODY = (
    "Each owner keeps the walk and the driveway of the home free of weeds "
    "and of grass growing through the paving."
)
MILDEW_BODY = (
    "Each owner keeps the outside walls of the home free of mildew, mold "
    "and dark stains."
)
MAILBOX_BODY = (
    "Each home's mailbox and its post are kept upright, whole and in good "
    "repair by the owner of the home."
)
# By kind: the section's number, its heading and its body.
UPKEEP_SECTIONS = {
    "weeds": ("1", "Walks and Driveways", WEEDS_BODY),
    "mildew": ("2", "Outside Walls", MILDEW_BODY),
    "mailbox": ("3", "Mailboxes", MAILBOX_BODY),
}
# What is seen of each of the three, in one sentence, and what a notice
# says it is about, after the word "about".
UPKEEP_OBSERVATIONS = {
    "weeds": "Weeds stand in the joints of the walk and of the driveway.",
    "mildew": "Dark streaks of mildew run down the wall beside the door.",
    "mailbox": "The mailbox leans well off upright on its post.",
}
UPKEEP_ABOUT = {"weeds": "weeds", "mildew": "mildew", "mailbox": "the mailbox"}
# The bytes of the two pictures `build_taylor` has the system actor add:
# the company holds them, so a person may add either to a round.
FIRST_PICTURE = png(tail=b"February")
SECOND_PICTURE = png(tail=b"March")


def record_upkeep(taylor: Taylor) -> UUID:
    """The standards of upkeep of the spec's association, recorded by the
    company's admin through the command: the document's id."""
    result = executed(
        "record_document",
        {
            "association_id": str(taylor.association_id),
            "kind": "rules",
            "title": UPKEEP_TITLE,
            "effective_date": UPKEEP_EFFECTIVE,
            "sections": [
                {"number": number, "heading": heading, "body": body}
                for number, heading, body in UPKEEP_SECTIONS.values()
            ],
        },
        taylor.admin,
    )
    return UUID(result["document_id"])


def upkeep_letter(kind: str) -> str:
    """The first notice of the spec's home for one of the three kinds,
    whole: the spec's first letter with its three places that are of the
    lawn changed, the words after "about", what was seen, and the rule's
    document, section and text. Each place stands in the spec's letter
    exactly once."""
    number, heading, body = UPKEEP_SECTIONS[kind]
    # The two paragraphs of the lawn's rule, as the spec's letter has them.
    of_the_lawn = (
        f"{DECLARATION_TITLE}, section {SECTION_NUMBER}, {SECTION_HEADING}, "
        f"says:\n\n{SECTION_BODY}\n\n"
    )
    letter = FIRST_LETTER
    for before, after in (
        (
            "\n\nNotice 1 about the lawn\n\n",
            f"\n\nNotice 1 about {UPKEEP_ABOUT[kind]}\n\n",
        ),
        (
            f"seen at the home: {FIRST_OBSERVATION}\n\n",
            f"seen at the home: {UPKEEP_OBSERVATIONS[kind]}\n\n",
        ),
        (
            of_the_lawn,
            f"{UPKEEP_TITLE}, section {number}, {heading}, says:\n\n{body}\n\n",
        ),
    ):
        assert letter.count(before) == 1, before
        letter = letter.replace(before, after)
    return letter
