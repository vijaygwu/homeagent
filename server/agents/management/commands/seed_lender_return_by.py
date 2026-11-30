"""manage.py seed_lender_return_by: give the questionnaires page one known
questionnaire that came with a return-by day and a lender's contact
(docs/specs/w1-when-it-is-due.md). For the demo a hosted copy shows and for
`make check`; it calls no model and drafts nothing.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a database
that people have used. Run again it executes nothing, whatever a person has
done with the questionnaire since: it is taken in under a key of its own,
and this command reads nothing of a draft or an answer sheet. The lender,
the two days, the contact and the questions are part of what was stored
under the key, so they are not to change.

The contact is made up for this project: the name is nobody's, the address
is at example.com, and the phone number is of the kind the world draws,
`params.PHONE_PREFIX` and two digits.
"""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents.lender_eval import Company, EvalError, company_of
from agents.management.commands.seed_lender_questionnaires import demo_questions
from agents.questionnaire import take_in_questionnaire
from world import params

# The key the questionnaire is taken in under. The 53rd step of the demo
# holds `demo:lender:1` and `demo:lender:2`.
DEMO_KEY = "demo:lender:3"
# The association, whose fiscal year 2025 is closed in the demo, so that a
# visitor can answer the questionnaire; and which of its homes, in key
# order: the second, since the 53rd step's questionnaire is of the first.
DEMO_ASSOCIATION = "assoc-002"
DEMO_UNIT_PLACE = 1
# The world's second lender: the 53rd step's two are the first one's.
DEMO_LENDER = params.LENDERS[1]
DEMO_RECEIVED = "2025-03-12"
DEMO_RETURN_BY = "2025-03-26"
DEMO_CONTACT_NAME = "Marlow Quince"
DEMO_CONTACT_EMAIL = "marlow.quince@example.com"
DEMO_CONTACT_PHONE = f"{params.PHONE_PREFIX}47"


def second_unit(company: Company, association: str) -> str:
    """The second unit of an association, in key order."""
    prefix = f"unit-{association.removeprefix('assoc-')}-"
    units = sorted(key for key in company.unit_ids if key.startswith(prefix))
    if len(units) <= DEMO_UNIT_PLACE:
        raise CommandError(f"{association} has no second unit in id-map.json")
    return units[DEMO_UNIT_PLACE]


def demo_payload(company: Company) -> dict[str, Any]:
    """What is sent under the key: the five fields a questionnaire always
    had, and the four it can come with."""
    return {
        "association_id": company.association_ids[DEMO_ASSOCIATION],
        "unit_id": company.unit_ids[second_unit(company, DEMO_ASSOCIATION)],
        "lender_name": DEMO_LENDER,
        "received_date": DEMO_RECEIVED,
        "questions": demo_questions(),
        "return_by": DEMO_RETURN_BY,
        "contact_name": DEMO_CONTACT_NAME,
        "contact_email": DEMO_CONTACT_EMAIL,
        "contact_phone": DEMO_CONTACT_PHONE,
    }


class Command(BaseCommand):
    help = (
        "Take in one questionnaire dated 2025-03-12 from a second made-up "
        "lender for the company of the loaded world in a folder, of five "
        "questions, for the second unit of assoc-002, to be returned by "
        "2025-03-26, with a made-up contact: a name, an address at "
        "example.com and a phone number of the world's kind. Nothing is "
        "drafted: the questionnaire is left new. The command prints the "
        "questionnaire's id and its return-by day and exits 1 if the "
        "questionnaire is refused. Run again it executes nothing and exits "
        "0, whatever a person has done with the questionnaire since."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            company = company_of(options["dir"])
        except EvalError as exc:
            raise CommandError(exc.reason) from None
        if DEMO_ASSOCIATION not in company.association_ids:
            raise CommandError(f"{DEMO_ASSOCIATION} is not in id-map.json")
        # The same key and payload on a second run returns the stored
        # result, so the questionnaire is not taken in twice.
        outcome = take_in_questionnaire(company.id, demo_payload(company), DEMO_KEY)
        if outcome.outcome != "executed" or outcome.result is None:
            raise CommandError(
                f"receive_lender_questionnaire: {DEMO_KEY} ended {outcome.outcome}"
            )
        self.stdout.write(
            f"{outcome.result['questionnaire_id']}: to return by {DEMO_RETURN_BY}"
        )
