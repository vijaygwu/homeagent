"""manage.py seed_lender_questionnaires: give the questionnaires page two
known questionnaires, the first drafted by the stand-in model. For the
browser test; it calls no model."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from actions.models import Proposal
from agents.api import questionnaire_status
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
# has run; the second has no ledger.
DEMO_ASSOCIATIONS = ("assoc-001", "assoc-002")
# Wording A of four questions about a figure and of one that nothing
# answers.
DEMO_KINDS = ("F01", "F03", "F07", "F10", "N01")
# The month the first is drafted from: the latest the month-close check
# leaves closed.
DEMO_AS_OF = "2025-02"


def demo_questions() -> list[str]:
    return [KINDS_BY_CODE[code].wordings[0] for code in DEMO_KINDS]


def first_unit(company: Company, association: str) -> str:
    """The first unit of an association, in key order."""
    prefix = f"unit-{association.removeprefix('assoc-')}-"
    units = sorted(key for key in company.unit_ids if key.startswith(prefix))
    if not units:
        raise CommandError(f"{association} has no unit in id-map.json")
    return units[0]


def statuses(company_id: UUID, questionnaire_ids: list[UUID]) -> list[str]:
    """Each questionnaire's status, by the rule the endpoints read it by,
    and for a drafted one the month it was drafted from: `new`,
    `finalized`, `needs_person` or `drafted YYYY-MM`."""
    found = []
    with transaction.atomic():
        set_company(company_id)
        for questionnaire_id in questionnaire_ids:
            draft = (
                QuestionnaireDraft.objects.filter(questionnaire_id=questionnaire_id)
                .select_related("as_of_period")
                .first()
            )
            proposal_status = (
                None
                if draft is None or draft.proposal_id is None
                else Proposal.objects.values_list("status", flat=True).get(
                    pk=draft.proposal_id
                )
            )
            status = questionnaire_status(
                QuestionnaireAnswerSheet.objects.filter(
                    questionnaire_id=questionnaire_id
                ).exists(),
                None if draft is None else draft.outcome,
                proposal_status,
            )
            if status == "drafted" and draft is not None:
                status = f"drafted {draft.as_of_period.first_day.isoformat()[:7]}"
            found.append(status)
    return found


class Command(BaseCommand):
    help = (
        "Take in two questionnaires dated 2025-03-10 from one made-up lender "
        "for the company of the loaded world in a folder, each of five "
        "questions, for the first unit of assoc-001 and of assoc-002, and "
        "draft them with the stand-in model, which calls nothing. The first "
        "becomes a pending draft as of February 2025, the month the "
        "month-close check leaves closed; the second, whose association has "
        "no closed month, stays new. The command exits 1 if they came to "
        "anything else. Run again, it changes nothing."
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
        # A questionnaire that a person has since finalized, or whose draft
        # was set aside, is left as it is.
        with transaction.atomic():
            set_company(company.id)
            known = LenderQuestionnaire.objects.filter(pk__in=questionnaire_ids).count()
        if known != len(questionnaire_ids):
            raise CommandError("the two questionnaires are not in the database")
        try:
            done = draft_questionnaires(
                company.id, questionnaire_ids, StandInQuestionnaireModel()
            )
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        for drafted in done:
            self.stdout.write(drafted_line(drafted))
        # Whether this run drafted the first or an earlier one did, and
        # whatever a person has done with it since: the first has a draft
        # of that month or is finalized, and the second is new. The browser
        # test is written for that.
        found = statuses(company.id, questionnaire_ids)
        first_ok = found[0] in (f"drafted {DEMO_AS_OF}", "finalized")
        if not first_ok or found[1] != "new":
            raise CommandError(
                f"the two questionnaires did not come to a draft as of "
                f"{DEMO_AS_OF} and one that is new: {', '.join(found)}"
            )
