"""Test support for the lender questionnaire agent: one association with
books, homes, documents and a closed month, as the tests address it; a
scripted model; and what a reply's answers are built from.

Not a test module. Everything is built through commands, as the fixtures
are.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.models import Proposal
from actions.tests.world import World
from agents.models import (
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.questionnaire import build_request
from agents.questionnaire_model import (
    CURRENT_LENDER_PROMPT,
    DraftAnswer,
    QuestionnaireReply,
    QuestionnaireRequest,
    SourceRef,
)
from agents.questionnaire_model import QuestionnaireDraft as ReplyDraft
from conftest import executed, run_command
from documents.tests.support import record, section
from ledger.models import Period
from ledger.tests.books import Books, books_of, new_books

Json = dict[str, Any]

LENDER = "Larkmoor Home Loans"
FINALIZE = "finalize_lender_questionnaire"
# What the desk's books hold, in cents.
OPENING_OPERATING = 500_000
OPENING_RESERVE = 900_000
ASSESSMENT = 30_000
RESERVE_SHARE = 5_000
BUDGET_OPERATING = 75_000
BUDGET_RESERVE = 15_000


@dataclass
class Desk:
    """Company A of two_companies with one more association: a ledger for
    2025 whose January is closed, three homes, a budget, and documents of
    which one section is replaced by an amendment. The company must be
    set.

    The homes. `101`: its owner lives in it; billed 30,000 cents for
    January, of which 5,000 are the reserve share, and paid in full. `102`:
    owned by the owner of `101` and lived in by someone else; billed the
    same and unpaid. `103`: owned by a third person, with nobody living in
    it and no charge.

    The documents, in the order of the documents piece. `D1`, the
    declaration: sections 1.1, 2.2, which says how many homes there are,
    6.2, on leasing, which the amendment replaces, and 6.5, which says
    that the declaration sets no rule on pets. `D2`, the bylaws: section
    2.3, on the quorum. `D3`, the amendment to the declaration: section
    6.2.
    """

    world: World
    books: Books
    unit_ids: tuple[UUID, UUID, UUID]
    person_ids: tuple[UUID, UUID, UUID]
    declaration_id: UUID
    bylaws_id: UUID
    amendment_id: UUID

    @property
    def company_id(self) -> UUID:
        return self.world.company.id

    @property
    def association_id(self) -> UUID:
        return self.books.association_id

    @property
    def admin(self) -> Actor:
        return self.world.admin

    @property
    def agent(self) -> Actor:
        return self.world.agent

    def period(self, month: str = "2025-01") -> Period:
        """A month of the desk's ledger, read now."""
        return Period.objects.get(
            association_id=self.association_id, first_day=f"{month}-01"
        )

    def close(self, month: str) -> None:
        """Close one more month of the desk's ledger."""
        executed(
            "close_period",
            {"association_id": str(self.association_id), "period": month},
            self.admin,
        )

    def payload(self, questions: list[str] | None = None, **parts: Any) -> Json:
        """A `receive_lender_questionnaire` payload for the first home of
        the desk's association, unless `parts` say otherwise."""
        return {
            "association_id": str(self.association_id),
            "unit_id": str(self.unit_ids[0]),
            "lender_name": LENDER,
            "received_date": "2025-02-10",
            "questions": (
                ["How many units are in the project?"]
                if questions is None
                else questions
            ),
            **parts,
        }

    def take_in(
        self,
        questions: list[str] | None = None,
        actor: Actor | None = None,
        **parts: Any,
    ) -> UUID:
        """Take in a questionnaire as the admin and return its id."""
        result = executed(
            "receive_lender_questionnaire",
            self.payload(questions, **parts),
            actor or self.admin,
        )
        return UUID(result["questionnaire_id"])

    def request(self, questionnaire_id: UUID) -> QuestionnaireRequest:
        """The request the runner would build for a questionnaire, from
        the desk's closed January."""
        return build_request(
            LenderQuestionnaire.objects.get(pk=questionnaire_id),
            self.period(),
            {"questionnaire": str(questionnaire_id)},
            CURRENT_LENDER_PROMPT,
        )

    def draft_of(self, questionnaire_id: UUID) -> QuestionnaireDraft | None:
        return QuestionnaireDraft.objects.filter(
            questionnaire_id=questionnaire_id
        ).first()

    def proposal_of(self, questionnaire_id: UUID) -> Proposal | None:
        """The proposal the agent made for a questionnaire, if it made
        one."""
        draft = self.draft_of(questionnaire_id)
        if draft is None or draft.proposal_id is None:
            return None
        return Proposal.objects.get(pk=draft.proposal_id)

    def sheet_of(self, questionnaire_id: UUID) -> QuestionnaireAnswerSheet | None:
        return QuestionnaireAnswerSheet.objects.filter(
            questionnaire_id=questionnaire_id
        ).first()

    def finalize_payload(
        self, questionnaire_id: UUID, answers: list[Json], as_of: str = "2025-01"
    ) -> Json:
        return {
            "questionnaire_id": str(questionnaire_id),
            "as_of": as_of,
            "answers": answers,
        }

    def finalize(
        self,
        questionnaire_id: UUID,
        answers: list[Json],
        actor: Actor | None = None,
        as_of: str = "2025-01",
    ) -> Any:
        """Call `finalize_lender_questionnaire`, as the admin unless an
        actor is given, and return how the call ended."""
        return run_command(
            FINALIZE,
            self.finalize_payload(questionnaire_id, answers, as_of),
            actor or self.admin,
        )


def build_desk(world: World, close_january: bool = True) -> Desk:
    """Build the desk's association through commands, as the admin."""
    admin = world.admin
    books = new_books(admin, OPENING_OPERATING, OPENING_RESERVE)
    association_id = str(books.association_id)
    unit_ids = [
        UUID(
            executed(
                "create_unit",
                {
                    "association_id": association_id,
                    "label": label,
                    "street": f"{label} Desk Way",
                    "city": "Springfield",
                    "postal_code": "00000",
                },
                admin,
            )["unit_id"]
        )
        for label in ("101", "102", "103")
    ]
    person_ids = [
        UUID(
            executed("create_person", {"full_name": f"Desk Person {n}"}, admin)[
                "person_id"
            ]
        )
        for n in (1, 2, 3)
    ]
    start = "2024-01-01"
    for unit, owner, resident in (
        (unit_ids[0], person_ids[0], person_ids[0]),
        (unit_ids[1], person_ids[0], person_ids[1]),
        (unit_ids[2], person_ids[2], None),
    ):
        executed(
            "set_ownership",
            {"unit_id": str(unit), "person_ids": [str(owner)], "start_date": start},
            admin,
        )
        if resident is not None:
            executed(
                "set_residency",
                {
                    "unit_id": str(unit),
                    "person_ids": [str(resident)],
                    "start_date": start,
                },
                admin,
            )
    for unit in unit_ids[:2]:
        executed(
            "bill_assessment",
            {
                "unit_id": str(unit),
                "period_label": "2025-01",
                "due_date": "2025-01-01",
                "amount_cents": ASSESSMENT,
                "reserve_cents": RESERVE_SHARE,
            },
            admin,
        )
    executed(
        "record_owner_payment",
        {
            "unit_id": str(unit_ids[0]),
            "received_date": "2025-01-05",
            "amount_cents": ASSESSMENT,
            "method": "check",
            "reference": "Desk check 1",
        },
        admin,
    )
    executed(
        "adopt_budget",
        {
            "association_id": association_id,
            "first_month": "2025-01",
            "adopted_on": "2025-01-01",
            "lines": [
                {
                    "account_id": books.account_id("operating_assessment_revenue"),
                    "monthly_cents": [BUDGET_OPERATING] * 12,
                },
                {
                    "account_id": books.account_id("reserve_assessment_revenue"),
                    "monthly_cents": [BUDGET_RESERVE] * 12,
                },
            ],
        },
        admin,
    )
    declaration_id = record(
        admin,
        books.association_id,
        kind="declaration",
        title="Declaration of Desk Association",
        effective_date="1990-01-01",
        sections=[
            section("1.1", "Definitions: Terms", "Words have their usual meaning."),
            section("2.2", "The Property: Homes", "There is a total of 3 homes."),
            section(
                "6.2",
                "Use Restrictions: Leasing",
                "No more than 20 percent of the homes may be leased at one time.",
            ),
            section(
                "6.5",
                "Use Restrictions: Animals",
                "This declaration sets no rule on how many animals a home may keep.",
            ),
        ],
    )
    bylaws_id = record(
        admin,
        books.association_id,
        kind="bylaws",
        title="Bylaws of Desk Association",
        effective_date="1990-01-01",
        sections=[
            section(
                "2.3",
                "Meetings of Owners: Quorum",
                "A quorum of 25 percent of the owners is needed.",
            )
        ],
    )
    amendment_id = record(
        admin,
        books.association_id,
        kind="amendment",
        title="First Amendment to Declaration of Desk Association",
        effective_date="2020-01-01",
        amends=declaration_id,
        sections=[
            section(
                "6.2",
                "Use Restrictions: Leasing",
                "Section 6.2 is replaced. No more than 10 percent of the homes "
                "may be leased at one time.",
            )
        ],
    )
    desk = Desk(
        world=world,
        books=books_of(books.association_id),
        unit_ids=(unit_ids[0], unit_ids[1], unit_ids[2]),
        person_ids=(person_ids[0], person_ids[1], person_ids[2]),
        declaration_id=declaration_id,
        bylaws_id=bylaws_id,
        amendment_id=amendment_id,
    )
    if close_january:
        desk.close("2025-01")
    return desk


# --- What a reply is built from ------------------------------------------------------


def section_source(document: str | None, number: str | None) -> SourceRef:
    return SourceRef.model_construct(
        kind="section", document=document, section=number, figure=None
    )


def figure_source(name: str | None) -> SourceRef:
    return SourceRef.model_construct(
        kind="figure", document=None, section=None, figure=name
    )


def answer(
    question: int,
    value: str | None,
    *sources: SourceRef,
    sentence: str | None = None,
) -> DraftAnswer:
    """One answer of a reply, as a model would return it."""
    return DraftAnswer.model_construct(
        question=question,
        answer=sentence if sentence is not None else f"Answer {question}.",
        value=value,
        sources=list(sources),
    )


def nothing(question: int) -> DraftAnswer:
    """An answer that says that nothing given answers the question."""
    return answer(question, None, sentence="Nothing given answers this question.")


def drafted(*answers: DraftAnswer) -> ReplyDraft:
    return ReplyDraft.model_construct(answers=list(answers))


def as_source_payload(source: Json) -> Json:
    """A source of a proposal's payload as a finalize payload takes it."""
    return dict(source)


def not_found(question: int, sentence: str = "Nothing on file answers this.") -> Json:
    """A `not_found` answer of a finalize payload."""
    return {
        "question": question,
        "label": "not_found",
        "answer": sentence,
        "value": None,
        "sources": [],
    }


def found(
    question: int,
    value: str,
    *sources: Json,
    label: str = "supported",
    sentence: str = "An answer.",
) -> Json:
    """An answer of a finalize payload that has a value."""
    return {
        "question": question,
        "label": label,
        "answer": sentence,
        "value": value,
        "sources": list(sources),
    }


def section_of(document_id: UUID, number: str) -> Json:
    return {"kind": "section", "document_id": str(document_id), "section": number}


def figure_of(name: str, value: str) -> Json:
    return {"kind": "figure", "figure": name, "value": value}


# --- A scripted model ----------------------------------------------------------------

Scripted = ReplyDraft | QuestionnaireReply | BaseException
Script = Callable[[QuestionnaireRequest], Scripted]


class ScriptedQuestionnaireModel:
    """A model that answers what a test tells it to, and keeps the requests
    it was given."""

    model_id = "scripted"

    def __init__(self, *answers: Scripted | Script) -> None:
        self._answers = list(answers)
        self.requests: list[QuestionnaireRequest] = []

    def answer(self, request: QuestionnaireRequest) -> QuestionnaireReply:
        self.requests.append(request)
        if not self._answers:
            raise AssertionError("the model was called more often than scripted")
        # The last answer is given again for every further call.
        given = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if callable(given):
            given = given(request)
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, QuestionnaireReply):
            return given
        return QuestionnaireReply(
            draft=given,
            no_draft=None,
            model=self.model_id,
            prompt_version=request.prompt.version,
            input_tokens=11,
            output_tokens=7,
            cache_read_tokens=5,
            cache_write_tokens=3,
        )


def no_draft(kind: Any) -> QuestionnaireReply:
    """A reply that holds no draft: refused, truncated, unparsed or too
    large."""
    return QuestionnaireReply(
        draft=None, no_draft=kind, model="scripted", prompt_version="v-test"
    )
