"""The lender questionnaire agent's runner: drafts answers to
questionnaires, with one model call each when the reply is whole and up to
three when it is not.

`draft_questionnaires(company_id, questionnaire_ids, model)` is the one
entry point. It drafts exactly the questionnaires it is given, and passes
over, saying so, one that has a draft or an answer sheet. Nothing is stored
about work to do: a person, a script or the worker
(`server/agents/work.py`) runs it, through `manage.py
draft_lender_questionnaires`, the seeding of the merge check, or the eval.

The model is not trusted. Its reply is checked before anything is
proposed: a reply that does not answer each question once is no draft, and
an answer that cites what was not sent, cites a replaced section, or has a
value with no source is set aside alone, so that one slip costs one answer
and not ten. Code gives each answer its label from what it cites. Nothing
in a question can reach a command except through the checked fields of an
answer, and outside the stand-in no code reads a question's text for
anything but to store it, send it and show it.

A reply that is not whole is asked for again (`REPLY_CALLS`): one that is
no draft, or a draft that leaves a question out. The same request is sent,
byte for byte, and nothing tells the model that its reply was short. Of
the replies that came, the one that leaves the fewest questions without a
usable answer stands, and of two with the same count the earlier. It is
checked, proposed and logged as one reply always was; nothing of the others
is stored or shown, and no answer of one is joined to another.

The agent only proposes. It calls `finalize_lender_questionnaire`, which
no agent can carry out at any level, and a person signs what a lender is
told.

The company fence is set per transaction, so the runner works in short
transactions with the company set in each: one to read the questionnaire,
the documents and the data sheet, none while the model is called, and one
to write. Between two calls for one questionnaire nothing is read from the
database.

This module joins the files that may build the system actor: the system
records what the agent did, through `log_questionnaire_draft`, which no
agent and no staff member may call. The seeding command and the eval get
the actor from here.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef

from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level, execute
from actions.models import Agent
from agents import papers
from agents.datasheet import data_sheet
from agents.invoice import (
    MAX_ATTEMPTS,
    RETRY_PAUSE_CAP,
    RETRY_PAUSES,
    RunStopped,
    wait_between_attempts,
)
from agents.model import ModelNoAnswer, ModelRejected, ModelRetryable
from agents.models import (
    MAX_ANSWER_LENGTH,
    MAX_REASON_LENGTH,
    MAX_VALUE_LENGTH,
    PLACEHOLDER_ANSWER,
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.questionnaire_model import (
    CURRENT_LENDER_PROMPT,
    DocumentText,
    DraftAnswer,
    LenderPrompt,
    QuestionnaireModel,
    QuestionnaireReply,
    QuestionnaireRequest,
    SectionText,
    SourceRef,
)
from agents.questionnaire_model import QuestionnaireDraft as ReplyDraft
from ledger.models import Period
from tenancy.context import set_company
from tenancy.models import Association, Unit

AGENT_NAME = "Lender questionnaire agent"
FINALIZE_COMMAND = "finalize_lender_questionnaire"
LOG_COMMAND = "log_questionnaire_draft"

# The most calls made for one questionnaire's reply. After a reply that is
# not whole the runner asks again, with the same request, until a reply is
# whole or this many have been asked for.
REPLY_CALLS = 3
# The rule a question is unusable under when the reply has no answer for
# it, and the one disposition that is not asked for again: the same request
# would be too large again.
MISSING_ANSWER = "missing_answer"
TOO_LARGE = "too_large"

# The three labels, which code gives from what an answer cites.
SUPPORTED = "supported"
NEEDS_CONFIRMATION = "needs_confirmation"
NOT_FOUND = "not_found"

# The reasons the system writes for a person. None quotes the reply.
NO_DRAFT_REASONS = {
    "refused": "The model refused to answer for this questionnaire.",
    "truncated": "The model's reply was cut off before it was complete.",
    "unparsed": "The model's reply could not be read as a draft.",
    "too_large": (
        "The documents, the figures and the questions together were too large "
        "to send to the model."
    ),
}
# How many question numbers a reason names before it says how many more.
NUMBERS_NAMED = 10

# How `log_questionnaire_draft` ends when the questionnaire was drafted
# while the model was being called. Another run of this runner logged it
# under the same key with other content (`key_reuse_mismatch`); or it was
# logged under another key, and the command found the draft
# (`already_drafted`) or the unique key did (`duplicate`).
ALREADY_DRAFTED_CODES = ("already_drafted", "duplicate", "key_reuse_mismatch")


def system_actor(company_id: UUID) -> Actor:
    """The system actor for a company: what records a draft, takes in the
    questionnaires of the eval and of the merge check, and creates the
    agent."""
    return Actor.system(company_id)


# --- Checking a reply, with no database ----------------------------------------------


@dataclass(frozen=True)
class CheckedSource:
    """A source of a usable answer, as the command takes it: a section by
    its document's id and its number, or a figure by its name with the
    value the data sheet gave."""

    kind: str
    document_id: UUID | None = None
    section: str | None = None
    figure: str | None = None
    value: str | None = None

    def as_payload(self) -> dict[str, Any]:
        if self.kind == "section":
            return {
                "kind": "section",
                "document_id": str(self.document_id),
                "section": self.section,
            }
        return {"kind": "figure", "figure": self.figure, "value": self.value}


@dataclass(frozen=True)
class CheckedAnswer:
    """The answer to one question as it is proposed: one the checks passed,
    with its label, or the stand-in for one that was set aside."""

    question: int
    label: str
    answer: str
    value: str | None
    sources: tuple[CheckedSource, ...] = ()

    def as_payload(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "label": self.label,
            "answer": self.answer,
            "value": self.value,
            "sources": [source.as_payload() for source in self.sources],
        }


@dataclass(frozen=True)
class CheckedDraft:
    """A reply that is a draft: one answer for each question, in order, and
    the answers that were set aside, each with the rule it broke."""

    answers: tuple[CheckedAnswer, ...]
    unusable: tuple[tuple[int, str], ...]


@dataclass(frozen=True)
class NeedsPerson:
    """A questionnaire handed to a person: how it got there, and why."""

    disposition: str
    reason: str


def _stripped(text: str | None) -> str:
    return "" if text is None else text.strip()


def _has_nul(*texts: str | None) -> bool:
    return any(text is not None and "\x00" in text for text in texts)


def broken_rule(answer: DraftAnswer, request: QuestionnaireRequest) -> str | None:
    """The first rule an answer breaks, in the order of the spec's table,
    or None for an answer that is usable. So an answer that cites both a
    section that does not exist and a replaced one breaks
    `unknown_section`."""
    documents = {document.reference: document for document in request.documents}
    figures = {figure.name for figure in request.figures}
    sections = [source for source in answer.sources if source.kind == "section"]
    cited_figures = [source for source in answer.sources if source.kind == "figure"]

    # A sentence that, once stripped, is empty or too long; a value that,
    # once stripped, is empty or too long; a NUL character in either.
    sentence = _stripped(answer.answer)
    if not 1 <= len(sentence) <= MAX_ANSWER_LENGTH or _has_nul(answer.answer):
        return "text_length"
    if answer.value is not None and (
        not 1 <= len(_stripped(answer.value)) <= MAX_VALUE_LENGTH
        or _has_nul(answer.value)
    ):
        return "text_length"
    # A source that lacks a field of its kind, or holds a NUL character.
    for source in sections:
        if (
            not _stripped(source.document)
            or not _stripped(source.section)
            or _has_nul(source.document, source.section)
        ):
            return "malformed_source"
    for source in cited_figures:
        if not _stripped(source.figure) or _has_nul(source.figure):
            return "malformed_source"
    if len(sections) + len(cited_figures) != len(answer.sources):
        # A kind that is neither: the schema allows none, a scripted reply
        # might hold one.
        return "malformed_source"
    # A document reference that was not sent.
    if any(_stripped(source.document) not in documents for source in sections):
        return "unknown_document"
    # A section number that document does not have.
    found = [_section(documents, source) for source in sections]
    if any(section is None for section in found):
        return "unknown_section"
    # A figure that is not on the sheet that was sent.
    if any(_stripped(source.figure) not in figures for source in cited_figures):
        return "unknown_figure"
    # A section that was sent marked as replaced.
    if any(
        section is not None and section.replaced_by is not None for section in found
    ):
        return "replaced_section"
    if answer.value is not None and not answer.sources:
        return "uncited_value"
    if answer.value is None and answer.sources:
        return "source_without_value"
    return None


def _section(
    documents: dict[str, DocumentText], source: SourceRef
) -> SectionText | None:
    """The section a source cites, in the document its reference names."""
    number = _stripped(source.section)
    return next(
        (
            section
            for section in documents[_stripped(source.document)].sections
            if section.number == number
        ),
        None,
    )


def label_of(answer: DraftAnswer, request: QuestionnaireRequest) -> str:
    """The label of a usable answer, from what it cites and nothing else:
    `not_found` when it has no value and no source, `needs_confirmation`
    when at least one figure it cites is to be confirmed, `supported`
    otherwise. Nothing in a reply sets a label."""
    if answer.value is None and not answer.sources:
        return NOT_FOUND
    to_be_confirmed = {
        figure.name for figure in request.figures if figure.to_be_confirmed
    }
    if any(
        source.kind == "figure" and _stripped(source.figure) in to_be_confirmed
        for source in answer.sources
    ):
        return NEEDS_CONFIRMATION
    return SUPPORTED


def _checked(answer: DraftAnswer, request: QuestionnaireRequest) -> CheckedAnswer:
    """A usable answer as it is proposed: each section source by its
    document's id, each figure source with the value the sheet gave."""
    documents = {document.reference: document for document in request.documents}
    values = {figure.name: figure.value for figure in request.figures}
    sources = []
    for source in answer.sources:
        if source.kind == "section":
            sources.append(
                CheckedSource(
                    kind="section",
                    document_id=documents[_stripped(source.document)].id,
                    section=_stripped(source.section),
                )
            )
        else:
            name = _stripped(source.figure)
            sources.append(
                CheckedSource(kind="figure", figure=name, value=values[name])
            )
    return CheckedAnswer(
        question=answer.question,
        label=label_of(answer, request),
        answer=_stripped(answer.answer),
        value=None if answer.value is None else _stripped(answer.value),
        sources=tuple(sources),
    )


def _numbers(numbers: list[int]) -> str:
    """Question numbers as a reason names them: the first few, and how many
    more there are."""
    named = ", ".join(str(number) for number in numbers[:NUMBERS_NAMED])
    more = len(numbers) - NUMBERS_NAMED
    return named if more <= 0 else f"{named} and {more} more"


def check_draft(
    draft: ReplyDraft, request: QuestionnaireRequest
) -> CheckedDraft | NeedsPerson:
    """What can be checked from a reply and from what was sent.

    The draft as a whole: a reply that holds a question's number twice, or
    a number that is no question's, is not a draft, and the reason kept
    for the person names the numbers and holds no text of the reply. A
    question the reply has no answer for is unusable, and the rest stands.

    Each answer: an answer that breaks a rule is not passed on. In its
    place the draft holds a `not_found` answer with a sentence no finalized
    sheet may hold, and lists the question with the rule.
    """
    asked = len(request.questions)
    given: dict[int, DraftAnswer] = {}
    twice: list[int] = []
    no_question: list[int] = []
    for answer in draft.answers:
        number = answer.question
        if isinstance(number, bool) or not isinstance(number, int):
            no_question.append(0)
        elif not 1 <= number <= asked:
            if number not in no_question:
                no_question.append(number)
        elif number in given:
            if number not in twice:
                twice.append(number)
        else:
            given[number] = answer
    if twice or no_question:
        problems = []
        if twice:
            problems.append(f"it answers question {_numbers(sorted(twice))} twice")
        if no_question:
            problems.append(
                f"it answers number {_numbers(sorted(no_question))}, which is no "
                f"question of the {asked} asked"
            )
        reason = f"The model's reply was not a draft: {' and '.join(problems)}."
        return NeedsPerson("invalid_answer", reason[:MAX_REASON_LENGTH])

    answers: list[CheckedAnswer] = []
    unusable: list[tuple[int, str]] = []
    for number in range(1, asked + 1):
        answer_given = given.get(number)
        rule = (
            "missing_answer"
            if answer_given is None
            else broken_rule(answer_given, request)
        )
        if answer_given is None or rule is not None:
            unusable.append((number, str(rule)))
            answers.append(
                CheckedAnswer(
                    question=number,
                    label=NOT_FOUND,
                    answer=PLACEHOLDER_ANSWER,
                    value=None,
                )
            )
        else:
            answers.append(_checked(answer_given, request))
    return CheckedDraft(answers=tuple(answers), unusable=tuple(unusable))


def check_reply(
    reply: QuestionnaireReply, request: QuestionnaireRequest
) -> CheckedDraft | NeedsPerson:
    """What the runner makes of a reply: a draft to propose, or a
    questionnaire for a person. A refusal, a reply cut off for length, a
    reply that does not parse and a request that was too large to send are
    no drafts."""
    if reply.draft is None:
        kind = reply.no_draft or "unparsed"
        return NeedsPerson(kind, NO_DRAFT_REASONS[kind])
    return check_draft(reply.draft, request)


def reply_answers(
    reply: QuestionnaireReply, request: QuestionnaireRequest
) -> list[dict[str, Any]] | None:
    """The reply's answers as the model returned them, before any check,
    each section source with the id of the document its reference named, or
    None when the reference was not one that was sent. None when there was
    no reply that parsed. Nothing stores them but the eval."""
    if reply.draft is None:
        return None
    ids = {document.reference: document.id for document in request.documents}
    return [
        {
            "question": answer.question,
            "answer": answer.answer,
            "value": answer.value,
            "sources": [
                {
                    "kind": source.kind,
                    "document": source.document,
                    "document_id": ids.get(_stripped(source.document)),
                    "section": source.section,
                    "figure": source.figure,
                }
                for source in answer.sources
            ],
        }
        for answer in reply.draft.answers
    ]


# --- A reply that is not whole, and which reply stands -------------------------------


def is_whole(checked: CheckedDraft | NeedsPerson) -> bool:
    """A reply is whole when it is a draft and no question of it is
    unusable under `missing_answer`. An answer that breaks a rule does not
    make a reply less than whole."""
    return isinstance(checked, CheckedDraft) and all(
        rule != MISSING_ANSWER for _, rule in checked.unusable
    )


def asked_again(checked: CheckedDraft | NeedsPerson) -> bool:
    """Whether the runner asks again after a reply. It does after a draft
    that leaves a question out and after a reply that is no draft, a
    refusal, a reply cut off, one that does not parse and one that does not
    answer each question once; and not after a request that was too large
    to send, which would be too large again, nor after a whole draft, with
    or without answers that break a rule."""
    if isinstance(checked, NeedsPerson):
        return checked.disposition != TOO_LARGE
    return not is_whole(checked)


def unusable_count(
    checked: CheckedDraft | NeedsPerson, request: QuestionnaireRequest
) -> int:
    """How many questions a reply leaves without a usable answer: for a
    draft, the length of its `unusable`; for a reply that is no draft, the
    number of questions asked."""
    if isinstance(checked, CheckedDraft):
        return len(checked.unusable)
    return len(request.questions)


@dataclass(frozen=True)
class ReplyTaken:
    """One reply that came for a questionnaire, and what the checks made of
    it."""

    reply: QuestionnaireReply
    checked: CheckedDraft | NeedsPerson
    # How many questions it leaves without a usable answer.
    unusable_count: int
    # Its answers as the model returned them, for the eval.
    answers: list[dict[str, Any]] | None = field(default=None, repr=False)


def standing(came: list[ReplyTaken]) -> int:
    """The place, from 0, of the reply that stands: the one with the fewest
    questions without a usable answer, and of two with the same count the
    earlier."""
    return min(range(len(came)), key=lambda place: (came[place].unusable_count, place))


# --- What a run did ------------------------------------------------------------------


@dataclass(frozen=True)
class Drafted:
    """What became of one questionnaire the runner was given."""

    questionnaire_id: UUID
    # `drafted`: a draft was logged. `skipped`: the questionnaire already
    # had a draft or an answer sheet, so the model was not called.
    # `waiting`: its association has no closed month, or agents are
    # switched off for the command there: no model was called and nothing
    # was logged, so that it is drafted once that changes. `left`: the
    # model call failed three times, the questionnaire has no draft and a
    # later run takes it up again. `finalized`: a person finalized it while
    # the model was being called, so nothing of this run was kept.
    state: str
    # Why a questionnaire was skipped, is waiting or was left.
    why: str | None = None
    draft_id: UUID | None = None
    outcome: str | None = None
    disposition: str | None = None
    proposal_id: UUID | None = None
    reason: str | None = None
    # The answers that were set aside, each with the rule it broke.
    unusable: tuple[tuple[int, str], ...] = ()
    # The reply that stands, or stood until the write found nothing could
    # be kept.
    reply: QuestionnaireReply | None = None
    # That reply's answers as the model returned them, for the eval.
    reply_answers: list[dict[str, Any]] | None = field(default=None, repr=False)
    # How many replies the runner asked for, whether or not the last came:
    # 0 when the model was not called for the questionnaire.
    calls: int = 0
    # Which of the replies that came stands, counted from 1. None when none
    # came, or when nothing of the run was kept.
    stood: int | None = None
    # Every reply that came, in the order of the calls, for the eval.
    # Nothing of one that does not stand is stored in the database.
    replies: tuple[ReplyTaken, ...] = field(default=(), repr=False)


# --- The request ---------------------------------------------------------------------


def build_request(
    questionnaire: LenderQuestionnaire,
    period: Period,
    purpose: dict[str, str],
    prompt: LenderPrompt = CURRENT_LENDER_PROMPT,
) -> QuestionnaireRequest:
    """The request for one questionnaire, from the company that is set: the
    association's documents in the order of the documents piece, each with
    the reference `D` and its place from 1, the data sheet for the home and
    the month, and the questionnaire."""
    read = papers.documents_of(questionnaire.association_id)
    references = {document.id: f"D{place}" for place, document in enumerate(read, 1)}
    documents = tuple(
        DocumentText(
            reference=references[document.id],
            id=document.id,
            kind=document.kind,
            title=document.title,
            effective_date=document.effective_date.isoformat(),
            sections=tuple(
                SectionText(
                    number=section.number,
                    heading=section.heading,
                    body=section.body,
                    replaced_by=(
                        None
                        if section.replaced_by_id is None
                        else references.get(section.replaced_by_id)
                    ),
                    replaced_by_title=section.replaced_by_title,
                )
                for section in document.sections
            ),
        )
        for document in read
    )
    unit_label = Unit.objects.values_list("label", flat=True).get(
        pk=questionnaire.unit_id
    )
    return QuestionnaireRequest(
        prompt=prompt,
        documents=documents,
        figures=tuple(
            data_sheet(questionnaire.association_id, questionnaire.unit_id, period)
        ),
        lender_name=questionnaire.lender_name,
        unit_label=unit_label,
        questions=tuple(questionnaire.questions),
        purpose=purpose,
    )


# --- The run -------------------------------------------------------------------------


def _agent(company_id: UUID) -> Agent:
    """The company's agent named "Lender questionnaire agent", created as
    the system actor if there is none. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is not None:
        return agent
    outcome = execute(
        "create_agent",
        {"name": AGENT_NAME},
        "lender-agent:create_agent",
        system_actor(company_id),
    )
    if outcome.outcome != "executed" or outcome.result is None:
        raise RunStopped(f"create_agent: {AGENT_NAME} {_ended(outcome)}")
    return Agent.objects.get(pk=outcome.result["agent_id"])


def _ended(outcome: CommandOutcome) -> str:
    """How a call ended, as a reason: the outcome, and its error code when
    that says more."""
    code = outcome.error_code
    if code is None or code == outcome.outcome:
        return outcome.outcome
    return f"{outcome.outcome} ({code})"


def latest_closed_month(association_id: UUID) -> Period | None:
    """The association's latest closed month, or None when it has none.
    The company must be set."""
    return (
        Period.objects.filter(association_id=association_id, status="closed")
        .order_by("-first_day")
        .first()
    )


def why_it_waits(association_id: UUID) -> tuple[Period | None, str | None]:
    """The month a questionnaire of an association would be drafted from,
    or why it must wait: its association has no closed month, or the level
    that agents have there for `finalize_lender_questionnaire` is `off`.
    The company must be set."""
    period = latest_closed_month(association_id)
    if period is None:
        return None, "its association has no closed month yet"
    if autonomy_level(association_id, FINALIZE_COMMAND) == "off":
        return None, f"agents are switched off for {FINALIZE_COMMAND} there"
    return period, None


def _ask(
    model: QuestionnaireModel,
    request: QuestionnaireRequest,
    pause: Callable[[float], None],
) -> QuestionnaireReply | str:
    """The model's reply, or why there is none after the last attempt. A
    failure with no answer, and a request the API refused outright, stop
    the run."""
    failure = ""
    for attempt in range(MAX_ATTEMPTS):
        try:
            return model.answer(request)
        except ModelRetryable as exc:
            failure = exc.reason
            if attempt + 1 < MAX_ATTEMPTS:
                wait = max(RETRY_PAUSES[attempt], exc.retry_after or 0.0)
                pause(min(wait, RETRY_PAUSE_CAP))
        except (ModelNoAnswer, ModelRejected) as exc:
            raise RunStopped(exc.reason) from None
    return failure


def draft_questionnaires(
    company_id: UUID,
    questionnaire_ids: Iterable[UUID],
    model: QuestionnaireModel,
    *,
    purpose_of: Callable[[UUID], dict[str, str]] | None = None,
    on_drafted: Callable[[Drafted], None] | None = None,
    pause: Callable[[float], None] | None = None,
    prompt: LenderPrompt = CURRENT_LENDER_PROMPT,
) -> list[Drafted]:
    """Draft exactly the questionnaires given, one model call at a time,
    and return what became of each. One that has a draft or an answer sheet
    is passed over, and one whose association has no closed month, or where
    agents are switched off for the command, waits: the model is called for
    neither. `on_drafted` is called as each questionnaire is done. `pause`
    waits between two attempts of one call; left out, it sleeps.

    Raises RunStopped, or the spend guard's own error, when the run cannot
    go on; the questionnaires not yet reached get no draft.
    """
    wait = wait_between_attempts if pause is None else pause
    done = []
    for questionnaire_id in questionnaire_ids:
        drafted = _draft_one(
            company_id, questionnaire_id, model, purpose_of, wait, prompt
        )
        done.append(drafted)
        if on_drafted is not None:
            on_drafted(drafted)
    return done


def _draft_one(
    company_id: UUID,
    questionnaire_id: UUID,
    model: QuestionnaireModel,
    purpose_of: Callable[[UUID], dict[str, str]] | None,
    pause: Callable[[float], None],
    prompt: LenderPrompt,
) -> Drafted:
    # 1 and 2, and the reading: one transaction with the company set.
    with transaction.atomic():
        set_company(company_id)
        agent = _agent(company_id)
        questionnaire = LenderQuestionnaire.objects.filter(pk=questionnaire_id).first()
        if questionnaire is None:
            raise RunStopped(
                f"{questionnaire_id} is not a questionnaire of this company"
            )
        if QuestionnaireAnswerSheet.objects.filter(
            questionnaire_id=questionnaire_id
        ).exists():
            return Drafted(questionnaire_id, "skipped", why="it is finalized already")
        if QuestionnaireDraft.objects.filter(
            questionnaire_id=questionnaire_id
        ).exists():
            return Drafted(questionnaire_id, "skipped", why="it has a draft already")
        period, why = why_it_waits(questionnaire.association_id)
        if period is None:
            # No model is called and nothing is logged, so that it is
            # drafted once a month has closed or the level is changed.
            return Drafted(questionnaire_id, "waiting", why=why)
        purpose = (
            {"questionnaire": str(questionnaire_id)}
            if purpose_of is None
            else purpose_of(questionnaire_id)
        )
        # 3. The documents and the data sheet, and the request.
        request = build_request(questionnaire, period, purpose, prompt)

    # The calls, up to `REPLY_CALLS` of them, each the same request through
    # the same `_ask`, so each has its own attempts and goes through the
    # guard under the same purpose. No transaction of this function is
    # open, and between two calls nothing is read from the database: a
    # questionnaire that a person finalized meanwhile is found by the
    # write. A call that stops the run raises here, before anything is
    # written, so the questionnaire has no draft and a later run takes it
    # up.
    calls = 0
    came: list[ReplyTaken] = []
    failure = ""
    while calls < REPLY_CALLS:
        calls += 1
        reply = _ask(model, request, pause)
        if isinstance(reply, str):
            # No reply after its attempts: no further call is made, and the
            # best of the replies that came stands.
            failure = reply
            break
        # 4. What can be checked with no database.
        checked = check_reply(reply, request)
        came.append(
            ReplyTaken(
                reply=reply,
                checked=checked,
                unusable_count=unusable_count(checked, request),
                answers=reply_answers(reply, request),
            )
        )
        if not asked_again(checked):
            break
    if not came:
        return Drafted(questionnaire_id, "left", why=failure, calls=calls)
    replies = tuple(came)
    place = standing(came)
    stands = came[place]

    # 5. Everything that needs the database, inside the fence.
    try:
        with transaction.atomic():
            set_company(company_id)
            return _write(
                company_id, questionnaire, agent, period, replies, place, calls
            )
    except _Finalized:
        return Drafted(
            questionnaire_id,
            "finalized",
            why="a person finalized it while the model was being called",
            reply=stands.reply,
            reply_answers=stands.answers,
            calls=calls,
            replies=replies,
        )
    except _AlreadyDrafted:
        return Drafted(
            questionnaire_id,
            "skipped",
            why="it has a draft already",
            calls=calls,
            replies=replies,
        )


class _Finalized(Exception):
    """Raised inside the writing transaction to roll it back: a person has
    finalized the questionnaire."""


class _AlreadyDrafted(Exception):
    """Raised inside the writing transaction to roll it back: another run
    drafted the questionnaire."""


def _write(
    company_id: UUID,
    questionnaire: LenderQuestionnaire,
    agent: Agent,
    period: Period,
    replies: tuple[ReplyTaken, ...],
    place: int,
    calls: int,
) -> Drafted:
    """Propose the draft of the reply that stands as the agent, if it is
    one, and log what became of the questionnaire as the system actor. The
    company must be set, inside the transaction that both belong to: a
    draft that cannot be logged leaves no proposal behind.

    `replies` are the replies that came, `place` the place of the one that
    stands, and `calls` how many were asked for. What is logged is the
    standing reply's, but for the four token counts, which are the sums
    over the replies that came, and `calls`."""
    questionnaire_id = questionnaire.id
    stands = replies[place]
    reply = stands.reply
    checked: CheckedDraft | NeedsPerson = stands.checked
    # Whoever finalizes takes this lock first, so a finalize that is under
    # way is waited for and then seen. A finalized questionnaire gets
    # neither a proposal nor a draft.
    Association.objects.select_for_update(no_key=True).get(
        pk=questionnaire.association_id
    )
    if QuestionnaireAnswerSheet.objects.filter(
        questionnaire_id=questionnaire_id
    ).exists():
        raise _Finalized

    proposal_id: str | None = None
    unusable: tuple[tuple[int, str], ...] = ()
    if isinstance(checked, CheckedDraft):
        proposed = _propose(checked, questionnaire_id, agent, period)
        if isinstance(proposed, NeedsPerson):
            checked = proposed
        else:
            proposal_id = proposed
            unusable = checked.unusable
    if isinstance(checked, NeedsPerson):
        outcome, disposition, reason = (
            "needs_person",
            checked.disposition,
            checked.reason,
        )
    else:
        outcome, disposition, reason = "proposed", "drafted", None
    logged = execute(
        LOG_COMMAND,
        {
            "questionnaire_id": str(questionnaire_id),
            "agent_id": str(agent.id),
            "as_of_period_id": str(period.id),
            "outcome": outcome,
            "disposition": disposition,
            "proposal_id": proposal_id,
            "reason": reason,
            "unusable": [
                {"question": question, "rule": rule} for question, rule in unusable
            ],
            "model": reply.model,
            "prompt_version": reply.prompt_version,
            "input_tokens": sum(one.reply.input_tokens for one in replies),
            "output_tokens": sum(one.reply.output_tokens for one in replies),
            "cache_read_tokens": sum(one.reply.cache_read_tokens for one in replies),
            "cache_write_tokens": sum(one.reply.cache_write_tokens for one in replies),
            "calls": calls,
        },
        f"lender-agent:log:{questionnaire_id}",
        system_actor(company_id),
    )
    if logged.outcome != "executed" or logged.result is None:
        if logged.error_code in ALREADY_DRAFTED_CODES:
            # Another run drafted the questionnaire meanwhile. Nothing of
            # this one is kept, its proposal included.
            raise _AlreadyDrafted
        raise RunStopped(f"{LOG_COMMAND}: {questionnaire_id} {_ended(logged)}")
    return Drafted(
        questionnaire_id=questionnaire_id,
        state="drafted",
        draft_id=UUID(logged.result["draft_id"]),
        outcome=outcome,
        disposition=disposition,
        proposal_id=None if proposal_id is None else UUID(proposal_id),
        reason=reason,
        unusable=unusable,
        reply=reply,
        reply_answers=stands.answers,
        calls=calls,
        stood=place + 1,
        replies=replies,
    )


def _propose(
    checked: CheckedDraft, questionnaire_id: UUID, agent: Agent, period: Period
) -> str | NeedsPerson:
    """Call `finalize_lender_questionnaire` as the agent, with the draft's
    answers and its month, and return the proposal's id, or why the
    questionnaire goes to a person. The company must be set."""
    payload = {
        "questionnaire_id": str(questionnaire_id),
        "as_of": period.first_day.isoformat()[:7],
        "answers": [answer.as_payload() for answer in checked.answers],
    }
    outcome = execute(
        FINALIZE_COMMAND,
        payload,
        f"lender-agent:{questionnaire_id}",
        Actor.for_agent(agent),
    )
    if outcome.outcome == "proposed" and outcome.result is not None:
        proposal_id: str = outcome.result["proposal_id"]
        return proposal_id
    if outcome.outcome == "executed":
        # The command can never be carried out for an agent. If it was,
        # raising rolls the whole transaction back, the sheet included.
        raise RunStopped(
            f"{FINALIZE_COMMAND} was carried out for questionnaire "
            f"{questionnaire_id} by the agent, which may only propose it; "
            "nothing of this questionnaire is kept"
        )
    # blocked_off, which can only mean that the level was changed while the
    # model was being called, or any refusal.
    return NeedsPerson("blocked", _ended(outcome)[:MAX_REASON_LENGTH])


# --- For the commands ----------------------------------------------------------------


def questionnaires_to_draft(company_id: UUID, limit: int | None = None) -> list[UUID]:
    """The company's questionnaires that have neither a draft nor an answer
    sheet, whose association has a closed month and where the level is not
    `off`, oldest first. The limit counts only those, so that a
    questionnaire that must wait for a month to close never keeps a later
    one from being drafted."""
    with transaction.atomic():
        set_company(company_id)
        waiting = (
            LenderQuestionnaire.objects.filter(
                ~Exists(
                    QuestionnaireDraft.objects.filter(questionnaire_id=OuterRef("pk"))
                ),
                ~Exists(
                    QuestionnaireAnswerSheet.objects.filter(
                        questionnaire_id=OuterRef("pk")
                    )
                ),
            )
            .order_by("created_at", "id")
            .values_list("id", "association_id")
        )
        ready: dict[UUID, bool] = {}
        chosen: list[UUID] = []
        for questionnaire_id, association_id in waiting:
            if association_id not in ready:
                ready[association_id] = why_it_waits(association_id)[0] is not None
            if ready[association_id]:
                chosen.append(questionnaire_id)
                if limit is not None and len(chosen) >= limit:
                    break
        return chosen


def take_in_questionnaire(
    company_id: UUID, payload: dict[str, Any], idempotency_key: str
) -> CommandOutcome:
    """Run `receive_lender_questionnaire` as the system actor, in a
    transaction of its own."""
    with transaction.atomic():
        set_company(company_id)
        return execute(
            "receive_lender_questionnaire",
            payload,
            idempotency_key,
            system_actor(company_id),
        )
