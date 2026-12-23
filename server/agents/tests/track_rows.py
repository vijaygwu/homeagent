"""Rows of every one of the 14 kinds of proposal, for the test of what
became of each (docs/specs/a1-agent-track-record.md, criterion 16).

The agents' own fixtures cannot make 903 proposals in the time a test has,
so each row here is one the database accepts, with the helpers the earlier
pieces wrote for their tables, and is what the reading joins: a proposal
with its status, and the row of the agent that names it.

Not a test module. Everything here is made up.
"""

import datetime
import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.utils import timezone

from actions.models import Proposal
from actions.tests.world import World
from agents.models import (
    BoardReportDraft,
    ClosePreparation,
    LenderQuestionnaire,
    QuestionnaireDraft,
)
from agents.tests.check_rows import an_email, bill_columns, coding_row
from architectural.tests import raw_rows as requests
from assistant.tests import raw_rows as questions
from correspondence.tests import raw_rows as owner_emails
from inspections.tests.raw_rows import Ground, insert, insert_closing_proposal
from ledger.models import Period
from ledger.tests.books import new_association
from onboarding.tests import raw_rows as sheets

# The version that every row of a kind that has one is of. No fixture and no
# setting names it.
MADE_UP = ("made-up-model", "made-up-wording")
STATUSES = ("pending", "approved", "rejected")

# How many proposals of each kind wait, were approved and were rejected: 42
# numbers, no two the same and none of them 0, so that a kind under another
# agent and a status under another name are both seen. In the order of the
# agents' cards.
NUMBERS: dict[str, tuple[int, int, int]] = {
    "record_vendor_invoice": (22, 23, 24),
    "finalize_lender_questionnaire": (19, 20, 21),
    "make_board_packet": (1, 2, 3),
    "match_bank_statement": (25, 26, 27),
    "record_bank_item": (28, 29, 30),
    "reconcile_bank_account": (31, 32, 33),
    "close_period": (34, 35, 36),
    "record_inspection_finding": (16, 17, 18),
    "close_violation": (13, 14, 15),
    "make_violation_notice": (37, 38, 39),
    "finalize_owner_reply": (10, 11, 12),
    "post_assistant_answer": (7, 8, 9),
    "record_architectural_decide_by_day": (4, 5, 6),
    "record_association_rules": (40, 41, 42),
}
assert sorted(n for three in NUMBERS.values() for n in three) == list(range(1, 43))
CLOSE_STEPS = (
    "match_bank_statement",
    "record_bank_item",
    "reconcile_bank_account",
    "close_period",
)

_TOKENS = {
    "input_tokens": 0,
    "output_tokens": 0,
    "cache_read_tokens": 0,
    "cache_write_tokens": 0,
}


def _proposals(world: World, command: str) -> list[UUID]:
    """The proposals of one kind, as many of each status as `NUMBERS` says."""
    company = world.company
    bill = bill_columns(company.id)
    made: list[Proposal] = []
    for status, number in zip(STATUSES, NUMBERS[command], strict=True):
        decided = status != "pending"
        for _ in range(number):
            payload = (
                {
                    **{name: _text(value) for name, value in bill.items()},
                    "invoice_number": f"MADE-UP-{len(made)}",
                    "description": "A made-up bill",
                }
                if command == "record_vendor_invoice"
                else {}
            )
            made.append(
                Proposal(
                    company_id=company.id,
                    command_name=command,
                    payload=payload,
                    proposed_by_agent_id=company.agent_id,
                    reason="suggest",
                    status=status,
                    decided_by_staff_id=company.admin_id if decided else None,
                    decided_at=timezone.now() if decided else None,
                )
            )
    return [proposal.id for proposal in Proposal.objects.bulk_create(made)]


def _text(value: Any) -> Any:
    return str(value) if isinstance(value, UUID) else value


def rows_of_every_kind(world: World) -> None:
    """`NUMBERS` proposals of each kind for the world's company, each named
    by a row of its agent, but for the notices, which none names."""
    company = world.company
    company_id, agent_id = company.id, company.agent_id
    association_id, unit_id = company.association_ids[0], company.unit_ids[0]
    model, prompt_version = MADE_UP
    version = {"model": model, "prompt_version": prompt_version}
    login_id = questions.a_login(company_id)
    ground = Ground(company_id, association_id, unit_id, company.document_id)
    violation_id = ground.row("violation")
    first_period = Period.objects.filter(association_id=association_id).earliest(
        "first_day"
    )
    # Months of an association of its own, which no other row names.
    elsewhere = new_association(world.admin)
    months = iter(
        Period.objects.create(
            company_id=company_id,
            association_id=elsewhere,
            first_day=datetime.date(2031, month, 1),
            last_day=datetime.date(2031, month + 1, 1) - datetime.timedelta(days=1),
        )
        for month in range(1, 12)
    )

    def invoice(proposal_id: UUID) -> None:
        email_id = an_email(company_id)
        insert(
            "invoice_coding",
            coding_row(
                company_id,
                email_id,
                outcome="proposed",
                disposition="coded",
                proposal_id=proposal_id,
                reason=None,
                **version,
            ),
        )

    def questionnaire(proposal_id: UUID) -> None:
        asked = LenderQuestionnaire.objects.create(
            company_id=company_id,
            association_id=association_id,
            unit_id=unit_id,
            lender_name="A Made-up Lender",
            received_date="2025-03-10",
            questions=["How many homes are there?"],
            received_by_type="system",
        )
        QuestionnaireDraft.objects.create(
            company_id=company_id,
            questionnaire=asked,
            agent_id=agent_id,
            as_of_period=first_period,
            outcome="proposed",
            disposition="drafted",
            proposal_id=proposal_id,
            unusable=[],
            **version,
            **_TOKENS,
        )

    def report(proposal_id: UUID) -> None:
        month = next(months)
        BoardReportDraft.objects.create(
            company_id=company_id,
            association_id=month.association_id,
            period=month,
            outcome="drafted",
            proposal_id=proposal_id,
            note="A made-up report.",
            statements=[{"text": "A made-up report."}],
            figures_sha256="0" * 64,
            **version,
            **_TOKENS,
        )

    def finding(proposal_id: UUID) -> None:
        reading_id = ground.row(
            "photograph_reading",
            outcome="proposed",
            disposition="read_findings",
            **version,
        )
        insert(
            "photograph_reading_proposal",
            {
                "company_id": company_id,
                "reading_id": reading_id,
                "kind": "lawn",
                "proposal_id": proposal_id,
            },
        )

    def closing(proposal_id: UUID) -> None:
        insert_closing_proposal(
            company_id,
            violation_id,
            ground.row("inspection_photograph"),
            agent_id,
            proposal_id,
        )

    def reply(proposal_id: UUID) -> None:
        owner_emails.insert_draft(
            company_id,
            owner_emails.insert_email(company_id),
            agent_id,
            association_id,
            **owner_emails.proposed(proposal_id),
            **version,
        )

    def answer(proposal_id: UUID) -> None:
        question_id = insert(
            "owner_question",
            questions.question_row(company_id, login_id, association_id, unit_id),
        )
        insert(
            "assistant_reading",
            questions.reading_row(
                company_id,
                question_id,
                agent_id,
                outcome="proposed",
                disposition="usable",
                codes=json.dumps([]),
                proposal_id=proposal_id,
                **version,
            ),
        )

    def request(proposal_id: UUID) -> None:
        request_id = insert(
            "architectural_request",
            requests.request_row(company_id, login_id, association_id, unit_id),
        )
        insert(
            "architectural_reading",
            requests.reading_row(
                company_id,
                request_id,
                association_id,
                agent_id,
                **requests.found_columns(proposal_id=proposal_id, **version),
            ),
        )

    def rules(proposal_id: UUID) -> None:
        request_id = insert(
            "sheet_request",
            sheets.sheet_request_row(
                company_id,
                association_id,
                company.admin_id,
                [company.document_id],
                **version,
            ),
        )
        insert(
            "sheet_reading",
            sheets.sheet_reading_row(
                company_id,
                request_id,
                association_id,
                agent_id,
                proposals=json.dumps({"money_owed": str(proposal_id)}),
                **version,
            ),
        )

    named_by: dict[str, Callable[[UUID], None]] = {
        "record_vendor_invoice": invoice,
        "finalize_lender_questionnaire": questionnaire,
        "make_board_packet": report,
        "record_inspection_finding": finding,
        "close_violation": closing,
        "finalize_owner_reply": reply,
        "post_assistant_answer": answer,
        "record_architectural_decide_by_day": request,
        "record_association_rules": rules,
    }
    for command in NUMBERS:
        proposal_ids = _proposals(world, command)
        if command in CLOSE_STEPS:
            month = next(months)
            ClosePreparation.objects.create(
                company_id=company_id,
                association_id=month.association_id,
                period=month,
                number=1,
                outcome="prepared",
                steps=[
                    {"command": command, "proposal_id": str(proposal_id)}
                    for proposal_id in proposal_ids
                ],
                sheet={},
                figures_sha256="0" * 64,
            )
        elif command in named_by:
            for proposal_id in proposal_ids:
                named_by[command](proposal_id)
