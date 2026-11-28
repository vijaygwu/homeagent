"""manage.py seed_lender_questionnaires: give the questionnaires page two
known questionnaires, the first drafted by the stand-in model. For the
browser test and for the demo a hosted copy shows; it calls no model.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a database
that people have used. Run again it executes nothing, whatever a person has
done with the two since: a questionnaire is taken in under a key of its
own, and one that has a draft or an answer sheet is never drafted again.
The questions, the lender and the date are part of what was stored under
the two keys, so they are not to change.
"""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from agents.invoice import RunStopped
from agents.lender_eval import Company, EvalError, company_of
from agents.management.commands.draft_lender_questionnaires import drafted_line
from agents.models import (
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.questionnaire import draft_questionnaires, take_in_questionnaire
from agents.questionnaire_model import StandInQuestionnaireModel
from tenancy.context import set_company
from world import params
from world.questions import KINDS_BY_CODE

DEMO_LENDER = params.LENDERS[0]
DEMO_DATE = "2025-03-10"
# The two associations, in the order of the keys `demo:lender:1` and
# `demo:lender:2`. The first has a closed month once the month-close check
# has run, and its questionnaire is drafted. The second one's is left new:
# under `make check` its association has no ledger, and in the demo, where
# its whole year is closed, a visitor finds one to answer by hand.
DEMO_ASSOCIATIONS = ("assoc-001", "assoc-002")
# Wording A of four questions about a figure and of one that nothing
# answers.
DEMO_KINDS = ("F01", "F03", "F07", "F10", "N01")


def demo_questions() -> list[str]:
    return [KINDS_BY_CODE[code].wordings[0] for code in DEMO_KINDS]


def first_unit(company: Company, association: str) -> str:
    """The first unit of an association, in key order."""
    prefix = f"unit-{association.removeprefix('assoc-')}-"
    units = sorted(key for key in company.unit_ids if key.startswith(prefix))
    if not units:
        raise CommandError(f"{association} has no unit in id-map.json")
    return units[0]


def what_the_first_came_to(company_id: UUID, questionnaire_id: UUID) -> str | None:
    """What the drafting made of the first questionnaire, as it is stored,
    which nothing a person does afterwards changes: its draft's outcome,
    `proposed` or `needs_person`; `finalized` when it has no draft and a
    person has finalized it by hand; None when it has neither."""
    with transaction.atomic():
        set_company(company_id)
        outcome: str | None = (
            QuestionnaireDraft.objects.filter(questionnaire_id=questionnaire_id)
            .values_list("outcome", flat=True)
            .first()
        )
        if outcome is not None:
            return outcome
        if QuestionnaireAnswerSheet.objects.filter(
            questionnaire_id=questionnaire_id
        ).exists():
            return "finalized"
    return None


class Command(BaseCommand):
    help = (
        "Take in two questionnaires dated 2025-03-10 from one made-up lender "
        "for the company of the loaded world in a folder, each of five "
        "questions, for the first unit of assoc-001 and of assoc-002, and "
        "draft the first with the stand-in model, which calls nothing: it "
        "becomes a draft that waits for a person, as of the latest closed "
        "month of assoc-001. The second is left new. The command exits 1 if "
        "a questionnaire is refused or the first came to no such draft. Run "
        "again it executes nothing and exits 0, whatever a person has done "
        "with the two since."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            company = company_of(options["dir"])
        except EvalError as exc:
            raise CommandError(exc.reason) from None
        questionnaire_ids = []
        for number, association in enumerate(DEMO_ASSOCIATIONS, start=1):
            if association not in company.association_ids:
                raise CommandError(f"{association} is not in id-map.json")
            # The same key and payload on a second run returns the stored
            # result, so the questionnaire is not taken in twice.
            outcome = take_in_questionnaire(
                company.id,
                {
                    "association_id": company.association_ids[association],
                    "unit_id": company.unit_ids[first_unit(company, association)],
                    "lender_name": DEMO_LENDER,
                    "received_date": DEMO_DATE,
                    "questions": demo_questions(),
                },
                f"demo:lender:{number}",
            )
            if outcome.outcome != "executed" or outcome.result is None:
                raise CommandError(
                    f"receive_lender_questionnaire: demo:lender:{number} ended "
                    f"{outcome.outcome}"
                )
            questionnaire_ids.append(UUID(outcome.result["questionnaire_id"]))
        with transaction.atomic():
            set_company(company.id)
            known = LenderQuestionnaire.objects.filter(pk__in=questionnaire_ids).count()
        if known != len(questionnaire_ids):
            raise CommandError("the two questionnaires are not in the database")
        # The first alone is drafted. One that has a draft or an answer
        # sheet is passed over, so a person's work on it is left as it is.
        first, second = questionnaire_ids
        try:
            done = draft_questionnaires(
                company.id, [first], StandInQuestionnaireModel()
            )
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        for drafted in done:
            self.stdout.write(drafted_line(drafted))
        self.stdout.write(f"{second}: not drafted: it is left for a person")
        # Whether this run drafted the first or an earlier one did, and
        # whatever a person has done with it since: its draft was a
        # proposal, or a person finalized it before any draft was made.
        found = what_the_first_came_to(company.id, first)
        if found not in ("proposed", "finalized"):
            raise CommandError(
                "the first questionnaire did not come to a draft that waits "
                f"for a person: {'it has no draft' if found is None else found}"
            )
