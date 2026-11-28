"""Read endpoints for the invoice inbox: the emails that were taken in, and
one email with what the agent made of it; and for the runs of an agent: the
list of them, and one run with its steps and its trail. Nothing here
changes a row.

An email's status is worked out, not stored: `new` with no coding,
`needs_person`, or the status of its proposal, `proposed` while that is
pending, then `approved` or `rejected`.

And read endpoints for the lender questionnaires: the questionnaires that
were taken in, one questionnaire with its draft and its answer sheet, and
what the form that takes one in offers for an association. A
questionnaire's status is worked out too: `finalized` with an answer
sheet; otherwise `new` with no draft, `drafted` while its draft's proposal
is pending, and `needs_person` in every other case.

And one read endpoint for the board report agent: what it made of an
association's closed months, each draft with its statements and what they
rest on, the status of its proposal, whether the month has a packet by
now, and whether the month's figures have changed since the draft.
"""

import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from django.db.models import Exists, OuterRef, Q
from ninja import Field, Query, Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from actions.api import ProposedByOut
from actions.models import Agent, Proposal
from agents import papers
from agents.datasheet import FIGURE_TEXTS, data_sheet, sheet_values
from agents.models import (
    BoardReportDraft,
    InboundEmail,
    InvoiceCoding,
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.report_sheet import report_sheet
from audit.api import Outcome, actor_labels, iso_utc, page_newest_first
from audit.models import AuditEntry
from documents.models import Document
from ledger.api import AssociationRef, DetailOut
from ledger.models import Account, Fund, Period
from packets.content import PacketContentError
from packets.models import BoardPacket
from tenancy.models import Association, Unit, Vendor

router = Router()

_NOT_FOUND = {"detail": "not found"}

EmailStatus = Literal["new", "proposed", "needs_person", "approved", "rejected"]

# A proposal's status as an email's: a pending proposal reads `proposed`.
_PROPOSAL_STATUS = {
    "pending": "proposed",
    "approved": "approved",
    "rejected": "rejected",
}


class InvoiceEmailListParams(Schema):
    status: EmailStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class InvoiceEmailOut(Schema):
    id: UUID
    received_date: datetime.date
    from_address: str
    subject: str
    status: EmailStatus


class InvoiceEmailPage(Schema):
    items: list[InvoiceEmailOut]
    next_cursor: str | None


class InvoiceNamedOut(Schema):
    """An association or a vendor, by id and name."""

    id: UUID
    name: str


class InvoiceCodedOut(Schema):
    """An account or a fund, by code and name."""

    code: str
    name: str


class InvoiceProposalOut(Schema):
    id: UUID
    status: Literal["pending", "approved", "rejected"]
    proposed_by: ProposedByOut
    association: InvoiceNamedOut
    vendor: InvoiceNamedOut
    account: InvoiceCodedOut
    fund: InvoiceCodedOut
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int
    description: str


class InvoiceCodingOut(Schema):
    outcome: Literal["proposed", "needs_person"]
    reason: str | None
    model: str
    # ISO 8601 in UTC with six microsecond digits.
    coded_at: str
    proposal: InvoiceProposalOut | None


class InvoiceEmailDetailOut(Schema):
    id: UUID
    received_date: datetime.date
    from_address: str
    subject: str
    body: str
    status: EmailStatus
    coding: InvoiceCodingOut | None


def email_status(coding_outcome: str | None, proposal_status: str | None) -> str:
    """An email's status, from the outcome of its coding, or None when it
    has none, and the status of that coding's proposal, or None when it has
    none: `new` with no coding, `needs_person`, or the status of its
    proposal. The inbox, the runs of the invoice agent and the work items
    of docs/specs/m2-2-work-in-view.md all read an email's status from
    here."""
    if coding_outcome is None:
        return "new"
    if coding_outcome == "needs_person" or proposal_status is None:
        return "needs_person"
    return _PROPOSAL_STATUS[proposal_status]


def emails_with_status(status: str) -> Q:
    """The same rule as a condition on an email, for where a page of
    emails is filtered by a status or the emails of one are counted.
    `work/tests/test_one_rule.py` holds it to `email_status` for emails in
    every state."""
    codings = InvoiceCoding.objects.filter(email_id=OuterRef("pk"))
    if status == "new":
        # No coding at all.
        return ~Q(Exists(codings))
    if status == "needs_person":
        return Q(Exists(codings.filter(outcome="needs_person")))
    of_proposal = next(
        key for key, value in _PROPOSAL_STATUS.items() if value == status
    )
    return Q(Exists(codings.filter(proposal__status=of_proposal)))


@router.get("/invoice-emails", auth=StaffSessionAuth(), response=InvoiceEmailPage)
def list_invoice_emails(
    request: StaffRequest, params: Query[InvoiceEmailListParams]
) -> dict[str, Any]:
    """The company's invoice emails, newest first, one page at a time."""
    emails = InboundEmail.objects.all()
    if params.status is not None:
        emails = emails.filter(emails_with_status(params.status))
    page, next_cursor = page_newest_first(
        emails, "created_at", params.cursor, params.limit
    )
    # The status of each email of the page, from its coding and that
    # coding's proposal, each read by id. A page that was filtered by a
    # status holds emails of that status.
    codings = {
        email_id: (outcome, proposal_id)
        for email_id, outcome, proposal_id in InvoiceCoding.objects.filter(
            email_id__in=[email.id for email in page]
        ).values_list("email_id", "outcome", "proposal_id")
    }
    proposals = dict(
        Proposal.objects.filter(
            pk__in=[proposal_id for _, proposal_id in codings.values() if proposal_id]
        ).values_list("id", "status")
    )
    items = []
    for email in page:
        outcome, proposal_id = codings.get(email.id, (None, None))
        proposal_status = None if proposal_id is None else proposals.get(proposal_id)
        items.append(
            {
                "id": email.id,
                "received_date": email.received_date,
                "from_address": email.from_address,
                "subject": email.subject,
                "status": params.status or email_status(outcome, proposal_status),
            }
        )
    return {"items": items, "next_cursor": next_cursor}


def _proposal_out(proposal: Proposal) -> dict[str, Any]:
    """A proposal to record an invoice, with its payload turned into names.
    Each row is read by its id."""
    payload = proposal.payload
    association = Association.objects.values("id", "name").get(
        pk=payload["association_id"]
    )
    vendor = Vendor.objects.values("id", "name").get(pk=payload["vendor_id"])
    account = Account.objects.values("code", "name", "fund_id").get(
        pk=payload["expense_account_id"]
    )
    fund = Fund.objects.values("code", "name").get(pk=account["fund_id"])
    agent = Agent.objects.values("id", "name").get(pk=proposal.proposed_by_agent_id)
    return {
        "id": proposal.id,
        "status": proposal.status,
        "proposed_by": {"agent_id": agent["id"], "name": agent["name"]},
        "association": association,
        "vendor": vendor,
        "account": {"code": account["code"], "name": account["name"]},
        "fund": fund,
        "invoice_number": payload["invoice_number"],
        "invoice_date": payload["invoice_date"],
        "amount_cents": payload["amount_cents"],
        "description": payload["description"],
    }


@router.get(
    "/invoice-emails/{email_id}",
    auth=StaffSessionAuth(),
    response={200: InvoiceEmailDetailOut, 404: DetailOut},
)
def get_invoice_email(request: StaffRequest, email_id: UUID) -> Status[dict[str, Any]]:
    """One email and its coding. An email of another company and an id that
    is no email's both answer 404."""
    email = InboundEmail.objects.filter(pk=email_id).first()
    if email is None:
        return Status(404, _NOT_FOUND)
    coding = InvoiceCoding.objects.filter(email_id=email.id).first()
    proposal = (
        None
        if coding is None or coding.proposal_id is None
        else Proposal.objects.get(pk=coding.proposal_id)
    )
    return Status(
        200,
        {
            "id": email.id,
            "received_date": email.received_date,
            "from_address": email.from_address,
            "subject": email.subject,
            "body": email.body,
            "status": email_status(
                None if coding is None else coding.outcome,
                None if proposal is None else proposal.status,
            ),
            "coding": None
            if coding is None
            else {
                "outcome": coding.outcome,
                "reason": coding.reason,
                "model": coding.model,
                "coded_at": iso_utc(coding.created_at),
                "proposal": None if proposal is None else _proposal_out(proposal),
            },
        },
    )


# --- Lender questionnaires -------------------------------------------------------

QuestionnaireStatus = Literal["new", "drafted", "needs_person", "finalized"]
AnswerLabelOut = Literal["supported", "needs_confirmation", "not_found"]


class QuestionnaireListParams(Schema):
    status: QuestionnaireStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class QuestionnaireUnitOut(Schema):
    """A home, by id and label."""

    id: UUID
    label: str


class QuestionnaireItemOut(Schema):
    id: UUID
    received_date: datetime.date
    lender_name: str
    association: AssociationRef
    unit: QuestionnaireUnitOut
    question_count: int
    status: QuestionnaireStatus


class QuestionnairePage(Schema):
    items: list[QuestionnaireItemOut]
    next_cursor: str | None


class QuestionnaireMonthOut(Schema):
    """A month, by its label and its last day."""

    label: str
    last_day: datetime.date


class DraftSectionSourceOut(Schema):
    """A section an answer of a draft cites, with whether an amendment has
    replaced it by now."""

    kind: Literal["section"]
    document_id: UUID
    title: str
    number: str
    heading: str
    replaced: bool


class DraftFigureSourceOut(Schema):
    """A figure an answer of a draft cites: the value is the one the
    answer was drafted from, and `changed` says whether the data sheet
    gives another now for that home and month."""

    kind: Literal["figure"]
    figure: str
    text: str
    value: str
    changed: bool


class SheetSectionSourceOut(Schema):
    """A section an answer of a finalized sheet cites. It was in force
    when the sheet was finalized."""

    kind: Literal["section"]
    document_id: UUID
    title: str
    number: str
    heading: str


class SheetFigureSourceOut(Schema):
    """A figure an answer of a finalized sheet cites, with the text and
    the value stored when the sheet was finalized."""

    kind: Literal["figure"]
    figure: str
    text: str
    value: str


class DraftAnswerOut(Schema):
    question: int
    label: AnswerLabelOut
    answer: str
    value: str | None
    sources: list[
        Annotated[
            DraftSectionSourceOut | DraftFigureSourceOut, Field(discriminator="kind")
        ]
    ]


class SheetAnswerOut(Schema):
    question: int
    label: AnswerLabelOut
    answer: str
    value: str | None
    sources: list[
        Annotated[
            SheetSectionSourceOut | SheetFigureSourceOut, Field(discriminator="kind")
        ]
    ]


class UnusableAnswerOut(Schema):
    question: int
    rule: str


class QuestionnaireProposalOut(Schema):
    id: UUID
    status: Literal["pending", "approved", "rejected"]
    answers: list[DraftAnswerOut]


class QuestionnaireDraftOut(Schema):
    outcome: Literal["proposed", "needs_person"]
    disposition: str
    reason: str | None
    # The answers that were set aside, in question order.
    unusable: list[UnusableAnswerOut]
    model: str
    # ISO 8601 in UTC with six microsecond digits.
    drafted_at: str
    # The closed month the data sheet was for.
    as_of: QuestionnaireMonthOut
    # Whether any document of the association was recorded after the draft
    # was logged.
    documents_recorded_since: bool
    proposal: QuestionnaireProposalOut | None


class FinalizedByOut(Schema):
    type: Literal["staff", "agent", "system"]
    # The staff member's; null for the system actor.
    id: UUID | None
    email: str | None


class QuestionnaireSheetOut(Schema):
    id: UUID
    finalized_at: str
    finalized_by: FinalizedByOut
    as_of: QuestionnaireMonthOut
    answers: list[SheetAnswerOut]


class QuestionnaireDetailOut(Schema):
    id: UUID
    received_date: datetime.date
    lender_name: str
    association: AssociationRef
    unit: QuestionnaireUnitOut
    questions: list[str]
    status: QuestionnaireStatus
    draft: QuestionnaireDraftOut | None
    answer_sheet: QuestionnaireSheetOut | None


class QuestionnaireOptionsOut(Schema):
    association: AssociationRef
    # Every unit of the association, by label and then by id.
    units: list[QuestionnaireUnitOut]
    # Its closed months, newest first.
    closed_months: list[QuestionnaireMonthOut]


def questionnaire_status(
    finalized: bool, draft_outcome: str | None, proposal_status: str | None
) -> str:
    """A questionnaire's status: `finalized` with an answer sheet;
    otherwise `new` with no draft, `drafted` when its draft's outcome is
    `proposed` and that proposal is pending, and `needs_person` in every
    other case, which is a draft that needs a person or one whose proposal
    was rejected."""
    if finalized:
        return "finalized"
    if draft_outcome is None:
        return "new"
    if draft_outcome == "proposed" and proposal_status == "pending":
        return "drafted"
    return "needs_person"


def _of_status(status: str) -> Q:
    """The same rule as a condition on a questionnaire, so that a page can
    be filtered by it."""
    sheets = QuestionnaireAnswerSheet.objects.filter(questionnaire_id=OuterRef("pk"))
    drafts = QuestionnaireDraft.objects.filter(questionnaire_id=OuterRef("pk"))
    pending = drafts.filter(outcome="proposed", proposal__status="pending")
    if status == "finalized":
        return Q(Exists(sheets))
    if status == "new":
        return ~Q(Exists(sheets)) & ~Q(Exists(drafts))
    if status == "drafted":
        return ~Q(Exists(sheets)) & Q(Exists(pending))
    return ~Q(Exists(sheets)) & Q(Exists(drafts)) & ~Q(Exists(pending))


def _month(period: Period) -> dict[str, Any]:
    return {"label": period.first_day.isoformat()[:7], "last_day": period.last_day}


@router.get(
    "/lender-questionnaires", auth=StaffSessionAuth(), response=QuestionnairePage
)
def list_lender_questionnaires(
    request: StaffRequest, params: Query[QuestionnaireListParams]
) -> dict[str, Any]:
    """The company's lender questionnaires, newest first, one page at a
    time."""
    questionnaires = LenderQuestionnaire.objects.all()
    if params.status is not None:
        questionnaires = questionnaires.filter(_of_status(params.status))
    page, next_cursor = page_newest_first(
        questionnaires, "created_at", params.cursor, params.limit
    )
    ids = [questionnaire.id for questionnaire in page]
    finalized = set(
        QuestionnaireAnswerSheet.objects.filter(questionnaire_id__in=ids).values_list(
            "questionnaire_id", flat=True
        )
    )
    drafts = {
        questionnaire_id: (outcome, proposal_id)
        for questionnaire_id, outcome, proposal_id in QuestionnaireDraft.objects.filter(
            questionnaire_id__in=ids
        ).values_list("questionnaire_id", "outcome", "proposal_id")
    }
    proposals = dict(
        Proposal.objects.filter(
            pk__in=[proposal_id for _, proposal_id in drafts.values() if proposal_id]
        ).values_list("id", "status")
    )
    associations = dict(
        Association.objects.filter(
            pk__in={questionnaire.association_id for questionnaire in page}
        ).values_list("id", "name")
    )
    units = dict(
        Unit.objects.filter(
            pk__in={questionnaire.unit_id for questionnaire in page}
        ).values_list("id", "label")
    )
    items = []
    for questionnaire in page:
        outcome, proposal_id = drafts.get(questionnaire.id, (None, None))
        items.append(
            {
                "id": questionnaire.id,
                "received_date": questionnaire.received_date,
                "lender_name": questionnaire.lender_name,
                "association": {
                    "id": questionnaire.association_id,
                    "name": associations[questionnaire.association_id],
                },
                "unit": {
                    "id": questionnaire.unit_id,
                    "label": units[questionnaire.unit_id],
                },
                "question_count": len(questionnaire.questions),
                "status": questionnaire_status(
                    questionnaire.id in finalized,
                    outcome,
                    None if proposal_id is None else proposals.get(proposal_id),
                ),
            }
        )
    return {"items": items, "next_cursor": next_cursor}


class _Sources:
    """Turns the sources of an answer into what a person can follow. A
    document is read once, through the documents piece's own function, so
    a section is marked as replaced exactly when the documents page marks
    it."""

    def __init__(self) -> None:
        self._documents: dict[str, papers.DocumentRead | None] = {}

    def section(self, source: dict[str, Any], *, in_draft: bool) -> dict[str, Any]:
        document_id = str(source["document_id"])
        if document_id not in self._documents:
            self._documents[document_id] = papers.read(UUID(document_id))
        document = self._documents[document_id]
        section = None if document is None else document.section(source["section"])
        out: dict[str, Any] = {
            "kind": "section",
            "document_id": document_id,
            "title": "" if document is None else document.title,
            "number": source["section"],
            "heading": "" if section is None else section.heading,
        }
        if in_draft:
            # A section that is gone could not be cited any more either.
            out["replaced"] = section is None or section.is_replaced
        return out


def _draft_answers(
    answers: list[dict[str, Any]], sheet: dict[str, Any], sources: _Sources
) -> list[dict[str, Any]]:
    """The answers of a draft's proposal: a figure with the value the
    answer was drafted from and whether the data sheet gives another now,
    a section with whether it is replaced now."""
    out = []
    for answer in answers:
        turned = []
        for source in answer["sources"]:
            if source["kind"] == "section":
                turned.append(sources.section(source, in_draft=True))
                continue
            now = sheet.get(source["figure"])
            turned.append(
                {
                    "kind": "figure",
                    "figure": source["figure"],
                    "text": FIGURE_TEXTS.get(source["figure"], source["figure"]),
                    "value": source["value"],
                    # A figure that is left out of the sheet now has changed
                    # as well.
                    "changed": now is None or now.value != source["value"],
                }
            )
        out.append({**answer, "sources": turned})
    return out


def _sheet_answers(
    answers: list[dict[str, Any]], sources: _Sources
) -> list[dict[str, Any]]:
    """The answers of a finalized sheet: a figure with the text and the
    value stored with it, a section with its document's title and its
    heading."""
    return [
        {
            **answer,
            "sources": [
                sources.section(source, in_draft=False)
                if source["kind"] == "section"
                else source
                for source in answer["sources"]
            ],
        }
        for answer in answers
    ]


@router.get(
    "/lender-questionnaires/{questionnaire_id}",
    auth=StaffSessionAuth(),
    response={200: QuestionnaireDetailOut, 404: DetailOut},
)
def get_lender_questionnaire(
    request: StaffRequest, questionnaire_id: UUID
) -> Status[dict[str, Any]]:
    """One questionnaire with its draft and its answer sheet. A
    questionnaire of another company and an id that is no questionnaire's
    both answer 404."""
    questionnaire = LenderQuestionnaire.objects.filter(pk=questionnaire_id).first()
    if questionnaire is None:
        return Status(404, _NOT_FOUND)
    association = Association.objects.values("id", "name").get(
        pk=questionnaire.association_id
    )
    unit = Unit.objects.values("id", "label").get(pk=questionnaire.unit_id)
    sources = _Sources()

    draft = (
        QuestionnaireDraft.objects.filter(questionnaire_id=questionnaire.id)
        .select_related("as_of_period")
        .first()
    )
    proposal = (
        None
        if draft is None or draft.proposal_id is None
        else Proposal.objects.get(pk=draft.proposal_id)
    )
    draft_out: dict[str, Any] | None = None
    if draft is not None:
        proposal_out = None
        if proposal is not None:
            answers = proposal.payload["answers"]
            # The data sheet as it is now, for that home and the draft's
            # month: read only for a draft that cites a figure.
            cites_a_figure = any(
                source["kind"] == "figure"
                for answer in answers
                for source in answer["sources"]
            )
            sheet = (
                sheet_values(
                    data_sheet(
                        questionnaire.association_id,
                        questionnaire.unit_id,
                        draft.as_of_period,
                    )
                )
                if cites_a_figure
                else {}
            )
            proposal_out = {
                "id": proposal.id,
                "status": proposal.status,
                "answers": _draft_answers(answers, sheet, sources),
            }
        draft_out = {
            "outcome": draft.outcome,
            "disposition": draft.disposition,
            "reason": draft.reason,
            "unusable": draft.unusable,
            "model": draft.model,
            "drafted_at": iso_utc(draft.created_at),
            "as_of": _month(draft.as_of_period),
            # A document recorded after the draft was logged: later by the
            # time it was recorded, and of two recorded at one time, by id.
            "documents_recorded_since": Document.objects.filter(
                Q(created_at__gt=draft.created_at)
                | Q(created_at=draft.created_at, id__gt=draft.id),
                association_id=questionnaire.association_id,
            ).exists(),
            "proposal": proposal_out,
        }

    answer_sheet = (
        QuestionnaireAnswerSheet.objects.filter(questionnaire_id=questionnaire.id)
        .select_related("as_of_period")
        .first()
    )
    sheet_out: dict[str, Any] | None = None
    if answer_sheet is not None:
        staff = (
            StaffUser.objects.filter(pk=answer_sheet.finalized_by_id)
            .values("id", "email")
            .first()
            if answer_sheet.finalized_by_type == "staff"
            and answer_sheet.finalized_by_id is not None
            else None
        )
        sheet_out = {
            "id": answer_sheet.id,
            "finalized_at": iso_utc(answer_sheet.created_at),
            "finalized_by": {
                "type": answer_sheet.finalized_by_type,
                "id": None if staff is None else staff["id"],
                "email": None if staff is None else staff["email"],
            },
            "as_of": _month(answer_sheet.as_of_period),
            "answers": _sheet_answers(answer_sheet.answers, sources),
        }

    return Status(
        200,
        {
            "id": questionnaire.id,
            "received_date": questionnaire.received_date,
            "lender_name": questionnaire.lender_name,
            "association": association,
            "unit": unit,
            "questions": questionnaire.questions,
            "status": questionnaire_status(
                answer_sheet is not None,
                None if draft is None else draft.outcome,
                None if proposal is None else proposal.status,
            ),
            "draft": draft_out,
            "answer_sheet": sheet_out,
        },
    )


@router.get(
    "/associations/{association_id}/questionnaire-options",
    auth=StaffSessionAuth(),
    response={200: QuestionnaireOptionsOut, 404: DetailOut},
)
def questionnaire_options(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """What the form that takes a questionnaire in offers for an
    association: every unit, by label by code point and then by id, and the
    closed months, newest first, which are none for an association with no
    ledger. Not paged: an association has a few hundred units at most."""
    association = Association.objects.values("id", "name").filter(pk=association_id)
    found = association.first()
    if found is None:
        return Status(404, _NOT_FOUND)
    units = sorted(
        Unit.objects.filter(association_id=association_id).values("id", "label"),
        key=lambda unit: (unit["label"], str(unit["id"])),
    )
    months = Period.objects.filter(
        association_id=association_id, status="closed"
    ).order_by("-first_day")
    return Status(
        200,
        {
            "association": found,
            "units": units,
            "closed_months": [_month(period) for period in months],
        },
    )


# --- The runs of an agent ----------------------------------------------------------

# A run is one piece of work one agent did on one thing. Nothing is stored
# for it: it is read from what the agent's own tables hold. This names the
# kinds of run there are, so that the next agent's runs are one entry more.
# An `invoice_coding` is one InvoiceCoding. A run's id is its kind, written
# with hyphens, a colon and the id of the row it is read from:
# `invoice-coding:` and the coding's id.
RUN_KINDS = ("invoice_coding",)

RunKind = Literal["invoice_coding"]
# The status of a coded email: every status but `new`.
RunOutcome = Literal["proposed", "needs_person", "approved", "rejected"]
RunTask = Literal[
    "read_email",
    "find_association",
    "find_vendor",
    "choose_account",
    "read_invoice",
    "propose_bill",
    "code_invoice",
]


class AgentRunListParams(Schema):
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class RunAgentOut(Schema):
    id: UUID
    name: str


class AgentRunOut(Schema):
    # The run's kind, a colon and the id of the row it is read from.
    id: str
    kind: RunKind
    agent: RunAgentOut
    # The email's subject; null when it has none.
    subject: str | None
    outcome: RunOutcome
    # ISO 8601 in UTC with six microsecond digits.
    started_at: str


class AgentRunPage(Schema):
    items: list[AgentRunOut]
    next_cursor: str | None


class RunTriggerOut(Schema):
    kind: Literal["invoice_email"]
    from_address: str
    # The email's subject; null when it has none.
    subject: str | None
    received_date: datetime.date


class RunStepOut(Schema):
    # A name the page words.
    task: RunTask
    # Null, one value, or values in the order fixed for the task.
    result: str | list[str | int] | None
    state: Literal["done", "waiting", "flagged"]


class RunTrailEntryOut(Schema):
    # ISO 8601 in UTC with six microsecond digits.
    occurred_at: str
    actor_label: str
    command_name: str
    outcome: Outcome


class AgentRunDetailOut(Schema):
    id: str
    kind: RunKind
    agent: RunAgentOut
    outcome: RunOutcome
    trigger: RunTriggerOut
    model: str
    prompt_version: str
    started_at: str
    # What the record shows was established, in a fixed order. Not a log of
    # what the model did, which is not stored.
    steps: list[RunStepOut]
    # The audit entries of the run, oldest first.
    trail: list[RunTrailEntryOut]


def _run_id(kind: str, row_id: UUID) -> str:
    return f"{kind.replace('_', '-')}:{row_id}"


def _row_of_run(run_id: str) -> tuple[str, UUID] | None:
    """The kind of the run an id names and the id of the row it is read
    from, or None for an id of another shape: one that begins with no kind
    of `RUN_KINDS`, or whose rest is not an id as this server writes one."""
    try:
        row_id = UUID(run_id.partition(":")[2])
    except ValueError:
        return None
    for kind in RUN_KINDS:
        # One run has one id: only the form the list gives is answered.
        if run_id == _run_id(kind, row_id):
            return kind, row_id
    return None


@router.get("/agent-runs", auth=StaffSessionAuth(), response=AgentRunPage)
def list_agent_runs(
    request: StaffRequest, params: Query[AgentRunListParams]
) -> dict[str, Any]:
    """The runs of the company's agents, newest first, one page at a time."""
    page, next_cursor = page_newest_first(
        InvoiceCoding.objects.all(), "created_at", params.cursor, params.limit
    )
    # What each run of the page is shown with, each read by id.
    subjects = dict(
        InboundEmail.objects.filter(
            pk__in=[coding.email_id for coding in page]
        ).values_list("id", "subject")
    )
    agents = dict(
        Agent.objects.filter(pk__in={coding.agent_id for coding in page}).values_list(
            "id", "name"
        )
    )
    proposals = dict(
        Proposal.objects.filter(
            pk__in=[coding.proposal_id for coding in page if coding.proposal_id]
        ).values_list("id", "status")
    )
    items = [
        {
            "id": _run_id("invoice_coding", coding.id),
            "kind": "invoice_coding",
            "agent": {"id": coding.agent_id, "name": agents[coding.agent_id]},
            "subject": subjects[coding.email_id] or None,
            "outcome": email_status(
                coding.outcome,
                None
                if coding.proposal_id is None
                else proposals.get(coding.proposal_id),
            ),
            "started_at": iso_utc(coding.created_at),
        }
        for coding in page
    ]
    return {"items": items, "next_cursor": next_cursor}


def _decision(proposal: Proposal) -> list[str | int] | None:
    """Who decided a proposal and on which day, as two values; None where
    the record does not say."""
    if proposal.decided_by_staff_id is None or proposal.decided_at is None:
        return None
    email = (
        StaffUser.objects.filter(pk=proposal.decided_by_staff_id)
        .values_list("email", flat=True)
        .first()
    )
    if email is None:
        return None
    day = proposal.decided_at.astimezone(datetime.UTC).date()
    return [email, day.isoformat()]


def _invoice_coding_steps(
    coding: InvoiceCoding, email: InboundEmail, proposal: Proposal | None
) -> list[dict[str, Any]]:
    """The steps of one coding, in their fixed order: what the record shows
    was established, and nothing about how the model got there."""
    steps: list[dict[str, Any]] = [
        {"task": "read_email", "result": email.subject or None, "state": "done"}
    ]
    if proposal is not None:
        # The four that come with a proposal are what the inbox shows of it.
        shown = _proposal_out(proposal)
        steps += [
            {
                "task": "find_association",
                "result": shown["association"]["name"],
                "state": "done",
            },
            {
                "task": "find_vendor",
                "result": shown["vendor"]["name"],
                "state": "done",
            },
            {
                "task": "choose_account",
                "result": [
                    shown["account"]["code"],
                    shown["account"]["name"],
                    shown["fund"]["name"],
                ],
                "state": "done",
            },
            {
                "task": "read_invoice",
                "result": [
                    shown["invoice_number"],
                    shown["invoice_date"],
                    shown["amount_cents"],
                ],
                "state": "done",
            },
        ]
        if proposal.status == "pending":
            steps.append({"task": "propose_bill", "result": None, "state": "waiting"})
        else:
            steps.append(
                {
                    "task": "propose_bill",
                    "result": _decision(proposal),
                    "state": "done" if proposal.status == "approved" else "flagged",
                }
            )
    if coding.outcome == "needs_person":
        steps.append(
            {"task": "code_invoice", "result": coding.reason, "state": "flagged"}
        )
    return steps


def _trail(coding: InvoiceCoding) -> list[dict[str, Any]]:
    """Every audit entry of one coding, oldest first, each once: the two
    calls the runner made for the email, found by the idempotency keys it
    gives them (`agents/invoice.py`), and every entry that names the
    coding's proposal."""
    of_run = Q(
        idempotency_key__in=[
            f"invoice-agent:log:{coding.email_id}",
            f"invoice-agent:{coding.email_id}",
        ]
    )
    if coding.proposal_id is not None:
        of_run |= Q(proposal_id=coding.proposal_id)
    entries = list(AuditEntry.objects.filter(of_run).order_by("occurred_at", "id"))
    labels = actor_labels(entries)
    return [
        {
            "occurred_at": iso_utc(entry.occurred_at),
            "actor_label": labels[entry.id],
            "command_name": entry.command_name,
            "outcome": entry.outcome,
        }
        for entry in entries
    ]


@router.get(
    "/agent-runs/{run_id}",
    auth=StaffSessionAuth(),
    response={200: AgentRunDetailOut, 404: DetailOut},
)
def get_agent_run(request: StaffRequest, run_id: str) -> Status[dict[str, Any]]:
    """One run, with its steps and its trail. An id of another shape, a run
    of another company and an id that is no run's all answer 404."""
    named = _row_of_run(run_id)
    # Every kind there is today is read from a coding. Another company's is
    # outside the fence, and is not found.
    coding = (
        None if named is None else InvoiceCoding.objects.filter(pk=named[1]).first()
    )
    if coding is None:
        return Status(404, _NOT_FOUND)
    email = InboundEmail.objects.get(pk=coding.email_id)
    agent = Agent.objects.values("id", "name").get(pk=coding.agent_id)
    proposal = (
        None
        if coding.proposal_id is None
        else Proposal.objects.get(pk=coding.proposal_id)
    )
    return Status(
        200,
        {
            "id": _run_id("invoice_coding", coding.id),
            "kind": "invoice_coding",
            "agent": agent,
            "outcome": email_status(
                coding.outcome, None if proposal is None else proposal.status
            ),
            "trigger": {
                "kind": "invoice_email",
                "from_address": email.from_address,
                "subject": email.subject or None,
                "received_date": email.received_date,
            },
            "model": coding.model,
            "prompt_version": coding.prompt_version,
            "started_at": iso_utc(coding.created_at),
            "steps": _invoice_coding_steps(coding, email, proposal),
            "trail": _trail(coding),
        },
    )


# --- The board report agent ---------------------------------------------------------


class ReportFigureOut(Schema):
    """One figure a statement rests on, as the month's sheet gave it."""

    name: str
    text: str
    value: str


class ReportBillOut(Schema):
    """One bill a statement rests on."""

    vendor: str
    invoice_number: str
    invoice_date: datetime.date
    amount: str


class ReportStatementOut(Schema):
    kind: Literal["cash", "result", "over_budget", "owners", "bills_waiting"]
    text: str
    figures: list[ReportFigureOut]
    bills: list[ReportBillOut]


class ReportMonthOut(Schema):
    # Written YYYY-MM.
    label: str
    first_day: datetime.date


class BoardReportDraftOut(Schema):
    id: UUID
    period: ReportMonthOut
    outcome: Literal["drafted", "needs_person"]
    disposition: (
        Literal["invalid_report", "too_large", "refused", "truncated", "unparsed"]
        | None
    )
    reason: str | None
    # ISO 8601 in UTC with six microsecond digits.
    drafted_at: str
    model: str
    prompt_version: str
    note: str | None
    statements: list[ReportStatementOut]
    proposal_id: UUID | None
    # The proposal's status; null for a month that needs a person.
    status: Literal["pending", "approved", "rejected"] | None
    # Whether the month has a packet now, however it was made.
    packet_made: bool
    # For a pending draft, whether the month's sheet built now is another
    # than the one the draft was made from. False for any other draft.
    figures_changed: bool


class BoardReportDraftList(Schema):
    association: AssociationRef
    items: list[BoardReportDraftOut]


def _figures_changed(draft: BoardReportDraft) -> bool:
    """Whether the sheet of a draft's month, built now, has another hash
    than the draft keeps. A sheet that can no longer be built has changed."""
    try:
        now = report_sheet(draft.association_id, draft.period).figures_sha256
    except PacketContentError:
        return True
    return now != draft.figures_sha256


@router.get(
    "/associations/{association_id}/board-report-drafts",
    auth=StaffSessionAuth(),
    response={200: BoardReportDraftList, 404: DetailOut},
)
def list_board_report_drafts(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """What the board report agent made of an association's closed months,
    the newest month first. An association that is not the company's, or
    has no ledger, answers 404. Nothing is written."""
    association = Association.objects.values("id", "name").filter(pk=association_id)
    found = association.first()
    if found is None or not Fund.objects.filter(association_id=association_id).exists():
        return Status(404, _NOT_FOUND)
    drafts = list(
        BoardReportDraft.objects.filter(association_id=association_id)
        .select_related("period", "proposal")
        .order_by("-period__first_day")
    )
    with_packet = set(
        BoardPacket.objects.filter(
            association_id=association_id,
            period_id__in=[draft.period_id for draft in drafts],
        ).values_list("period_id", flat=True)
    )
    items = []
    for draft in drafts:
        status = None if draft.proposal is None else draft.proposal.status
        items.append(
            {
                "id": draft.id,
                "period": {
                    "label": draft.period.first_day.isoformat()[:7],
                    "first_day": draft.period.first_day,
                },
                "outcome": draft.outcome,
                "disposition": draft.disposition,
                "reason": draft.reason,
                "drafted_at": iso_utc(draft.created_at),
                "model": draft.model,
                "prompt_version": draft.prompt_version,
                "note": draft.note,
                "statements": draft.statements,
                "proposal_id": draft.proposal_id,
                "status": status,
                "packet_made": draft.period_id in with_packet,
                "figures_changed": status == "pending" and _figures_changed(draft),
            }
        )
    return Status(200, {"association": found, "items": items})
