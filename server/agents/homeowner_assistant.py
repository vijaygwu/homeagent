"""The homeowner assistant: what a request holds, what of a reply is
usable, and the runner that reads owners' questions, one model call each
(docs/specs/m4-3-homeowner-assistant.md).

`build_request` is the one place that says what a request holds: the
question's day and text, the sections in force of one association's
documents and, where they are handed in, the figures of one home. It reads
no database: whoever calls it hands in what was read.

`check_reply` is the one place that says what of a reply is usable, for
the runner and for the eval. The model is not trusted. A pick stays only
where it names what was sent and, for a section, quotes it in whole
sentences, word for word. A pick that breaks a rule is left out alone, and
of it only its place and the rule are kept, since its quotation may be a
model's own words. What a usable pick holds is what was sent, and never a
text of the reply's.

What is left open is worked out by code and not by the model alone: a
person is needed where the reply gives a code, where a pick was left out
and where none is usable.

What the checks do not hold: that the sentence answers the question, and
that no other section limits it. The eval grades the first, and the owner,
who can ask for a person under every answer, stands behind the second.

`answer_questions(company_id, question_ids, model)` is the runner's one
entry point, for the command and for the request that answers with the
stand-in. It works in short transactions with the company set in each: one
to read the question, the documents and the home's figures, none of its own
while the model is called, and one to look again and write. A reply that no
longer holds is thrown away with nothing written, and a later run takes the
question. `settle_questions` records the questions that need no call, so
that a command can do so before it takes the guard's lock.

The assistant calls `post_assistant_answer` as the agent and no other
command. The system records what became of a question through
`assistant/asking.py`, the one module of the two that builds its actor.

A call that brings no reply never holds up the next question: the question
goes to a person, and the run stops. One the spend guard refuses records
nothing.

Nothing here logs, and no error raised here holds a character of a
question or of a reply.
"""

import dataclasses
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db import transaction

from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level, execute
from actions.models import Agent
from actions.registry import get_command
from agents import papers
from agents.homeowner_assistant_model import (
    CURRENT_HOMEOWNER_PROMPT,
    MAX_REQUEST_BYTES,
    AssistantReply,
    HomeownerModel,
    HomeownerPrompt,
    HomeownerReply,
    HomeownerRequest,
    QuestionSent,
    holds_a_tag,
    system_texts,
    user_text,
)
from agents.invoice import (
    MAX_ATTEMPTS,
    RETRY_PAUSE_CAP,
    RETRY_PAUSES,
    RunStopped,
    wait_between_attempts,
)
from agents.model import (
    STAND_IN_MODEL,
    ModelNoAnswer,
    ModelRejected,
    ModelRetryable,
)

# A document and a section as they were read are the Owner reply agent's
# own, and so is the rule of what is in force.
from agents.owner_reply import DocumentGiven, SectionGiven, in_force
from agents.owner_reply_model import DocumentSent, SectionSent
from agents.quoting import one_spaced, stands_in
from assistant import asking
from assistant.commands import lock_login
from assistant.models import (
    MAX_CODES,
    MAX_PICKS,
    MAX_QUOTATION_LENGTH,
    PERSON_CODES,
    OwnerQuestion,
)
from assistant.status import owner_questions_with_status

# The home's sheet and what an owner owns today are each reached on their
# module at the time they are asked.
from correspondence import sheet as home_sheets
from correspondence.sheet import Figure
from portal import ownership
from tenancy.context import set_company

# The agent's name, as a proposal of it and the Agents page show it.
AGENT_NAME = "Homeowner assistant"

# What became of a question, `READING_DISPOSITIONS` of
# `assistant/models.py`: `usable` where an answer was proposed or posted,
# and every other where a person has the question.
USABLE = "usable"
LEVEL_OFF = "level_off"
NOTHING_TO_SEND = "nothing_to_send"
TAG_IN_TEXT = "tag_in_text"
TOO_LARGE = "too_large"
NOT_THE_ASKERS_HOME = "not_the_askers_home"
NOT_CLEARED = "not_cleared"
CALL_FAILED = "call_failed"
REFUSED = "refused"
TRUNCATED = "truncated"
UNPARSED = "unparsed"
INVALID_ANSWER = "invalid_answer"
NOTHING_USABLE = "nothing_usable"
NOTHING_PICKED = "nothing_picked"
BLOCKED = "blocked"
# What `no_reply` of a reply can name: each is a disposition as it stands.
NO_REPLY = (REFUSED, TRUNCATED, UNPARSED, TOO_LARGE)

# The four rules a pick can break, `PICK_RULES` of `assistant/models.py`,
# in the order they are tried.
MALFORMED = "malformed"
UNKNOWN_SOURCE = "unknown_source"
FALSE_QUOTATION = "false_quotation"
REPEATED = "repeated"

SECTION = "section"
FIGURES = "figures"
# The code an entry is read as that is none of the five.
OTHER = "other"

# What a request's body holds beside its texts, in bytes, and more: the
# schema, the names of the API's fields, the model's id and the numbers. A
# test holds the estimate to the body a transport is sent.
FRAME_ALLOWANCE_BYTES = 4_000


# --- The request ---------------------------------------------------------------------


def why_not_sent(
    question: QuestionSent,
    documents: Sequence[DocumentGiven],
    figures: Sequence[Figure] | None,
) -> str | None:
    """Why no request is built for a question, or None where one is. The
    first of two that holds: `nothing_to_send`, the association has no
    section in force and no figure is handed in; `tag_in_text`, the
    question's text, or the title of a document that would be sent, or a
    number, a heading or a body of its sections in force, holds one of the
    frame's tags as written."""
    sent = [document for document in documents if in_force(document)]
    # A sheet with no figure is no sheet.
    if not sent and not figures:
        return NOTHING_TO_SEND
    texts = [question.text]
    for document in sent:
        texts.append(document.title)
        for section in in_force(document):
            texts += [section.number, section.heading, section.body]
    return TAG_IN_TEXT if any(holds_a_tag(text) for text in texts) else None


def build_request(
    question: QuestionSent,
    documents: Sequence[DocumentGiven],
    figures: Sequence[Figure] | None,
    *,
    purpose: Mapping[str, str] | None = None,
    prompt: HomeownerPrompt = CURRENT_HOMEOWNER_PROMPT,
) -> HomeownerRequest:
    """The request for one question: a plain function of the question's day
    and text, the association's documents as they were read and the figures
    of the home, or None, which reads no database.

    It names what a request holds. Of the question: the day and the text.
    Of the documents: each one that has a section in force, in the order
    handed in, under the reference `D` and its place among those that are
    sent, counted from 1, with its kind, its title and its sections in
    force. Of the account: the figures handed in, which are sent by their
    groups, or none. Nothing else: no name, no address, no home's label, no
    other home, no earlier question and no earlier answer.

    Raises ValueError where `why_not_sent` gives a reason. A request that is
    too large is built, and `is_too_large` tells it."""
    reason = why_not_sent(question, documents, figures)
    if reason is not None:
        raise ValueError(f"no request is built for this question: {reason}")
    sent: list[DocumentSent] = []
    for document in documents:
        sections = in_force(document)
        if not sections:
            continue
        sent.append(
            DocumentSent(
                reference=f"D{len(sent) + 1}",
                id=document.id,
                kind=document.kind,
                title=document.title,
                sections=tuple(
                    SectionSent(section.number, section.heading, section.body)
                    for section in sections
                ),
            )
        )
    return HomeownerRequest(
        prompt=prompt,
        documents=tuple(sent),
        figures=tuple(figures) if figures else None,
        question=question,
        purpose={} if purpose is None else purpose,
    )


def request_bytes(request: HomeownerRequest) -> int:
    """At least how many bytes the body of a request takes, worked out with
    no client: its three texts as JSON writes them, and a fixed allowance
    for everything else."""
    texts = [*system_texts(request), user_text(request)]
    return FRAME_ALLOWANCE_BYTES + sum(
        len(json.dumps(text, ensure_ascii=False).encode("utf-8")) for text in texts
    )


def is_too_large(request: HomeownerRequest) -> bool:
    """Whether a request is over the most bytes that are sent, by the
    estimate. The client measures the body itself and refuses it as well."""
    return request_bytes(request) > MAX_REQUEST_BYTES


# --- Checking a reply, with no database ----------------------------------------------


@dataclass(frozen=True)
class SectionPick:
    """A usable quotation: the id its document was handed in under, the
    section's number, and the quotation with each run of white space made
    one space, which is then letter for letter the section's."""

    document_id: str
    section_number: str
    quotation: str

    def as_payload(self) -> dict[str, Any]:
        """The pick as `post_assistant_answer` takes it."""
        return {
            "kind": SECTION,
            "document_id": self.document_id,
            "section_number": self.section_number,
            "quotation": self.quotation,
        }


@dataclass(frozen=True)
class FiguresPick:
    """A usable group of figures: its name and its two values as sent, in
    the group's order."""

    group: str
    values: tuple[str, str]

    def as_payload(self) -> dict[str, Any]:
        """The pick as `post_assistant_answer` takes it."""
        return {"kind": FIGURES, "group": self.group, "values": list(self.values)}


UsablePick = SectionPick | FiguresPick


@dataclass(frozen=True)
class Checked:
    """What the check made of a reply. `usable` holds the picks that
    passed, in the reply's order; `left_out` the place, counted from 1, and
    the rule of each that did not; `codes` what the reply leaves to a
    person, each once; and `invalid` says that the reply held more than one
    may and is no answer at all, so that the other three are empty."""

    usable: tuple[UsablePick, ...] = ()
    left_out: tuple[tuple[int, str], ...] = ()
    codes: tuple[str, ...] = ()
    invalid: bool = False

    @property
    def disposition(self) -> str:
        """What the reply came to, as a reading records it."""
        if self.invalid:
            return INVALID_ANSWER
        if self.usable:
            return USABLE
        return NOTHING_USABLE if self.left_out else NOTHING_PICKED

    @property
    def needs_person(self) -> bool:
        """Whether something is left open: the reply gave a code, a pick
        was left out, or none is usable. An answer can be shown and a
        person still be needed for the rest."""
        return bool(self.codes) or bool(self.left_out) or not self.usable


def _named(text: object) -> str:
    """A field of a pick with the white space at its ends removed. A field
    that is null, or that holds no text, is empty."""
    return text.strip() if isinstance(text, str) else ""


def _checked(pick: Any, request: HomeownerRequest) -> UsablePick | str:
    """A pick as it is used, held to what was sent, or the first of the
    first three rules it breaks."""
    kind = getattr(pick, "kind", None)
    reference = _named(getattr(pick, "document", None))
    number = _named(getattr(pick, "section", None))
    quotation = _named(getattr(pick, "quotation", None))
    name = _named(getattr(pick, "group", None))
    if kind == SECTION:
        if not (reference and number and quotation) or name:
            return MALFORMED
        if len(quotation) > MAX_QUOTATION_LENGTH:
            return MALFORMED
        document = request.document(reference)
        section = None if document is None else document.section(number)
        if document is None or section is None:
            return UNKNOWN_SOURCE
        if not stands_in(quotation, section.body):
            return FALSE_QUOTATION
        return SectionPick(document.id, section.number, one_spaced(quotation))
    if kind == FIGURES:
        if not name or reference or number or quotation:
            return MALFORMED
        group = request.group(name)
        if group is None:
            return UNKNOWN_SOURCE
        first, second = group
        return FiguresPick(name, (first.value, second.value))
    return MALFORMED


def check_reply(reply: AssistantReply, request: HomeownerRequest) -> Checked:
    """What the runner and the eval make of a reply that is one.

    The reply as a whole: one with more than six picks, or more than five
    codes, is no answer, and nothing of it is kept.

    Each pick: one that breaks a rule is left out and listed by its place
    and the first rule it broke. `repeated` is a pick that is the same as a
    usable one before it.

    The codes are kept once each, in the reply's order."""
    picks, codes = list(reply.answers), list(reply.for_a_person)
    if len(picks) > MAX_PICKS or len(codes) > MAX_CODES:
        return Checked(invalid=True)
    usable: list[UsablePick] = []
    left_out: list[tuple[int, str]] = []
    for place, pick in enumerate(picks, start=1):
        made = _checked(pick, request)
        if isinstance(made, str):
            left_out.append((place, made))
        elif made in usable:
            left_out.append((place, REPEATED))
        else:
            usable.append(made)
    known = [code if code in PERSON_CODES else OTHER for code in codes]
    return Checked(
        usable=tuple(usable),
        left_out=tuple(left_out),
        codes=tuple(dict.fromkeys(known)),
    )


# --- What became of a question -------------------------------------------------------

POST_COMMAND = "post_assistant_answer"

# The outcomes of a reading, `READING_OUTCOMES` of `assistant/models.py`.
ANSWERED = "answered"
PROPOSED = "proposed"
NEEDS_PERSON = "needs_person"

# The states of a question a run was given. `recorded`: a reading was
# logged. `passed_over`: the question was no longer new before any call.
# `thrown_away`: what the reply was made from had moved when it was to be
# written; nothing was written, and a later run takes the question.
# `skipped`: the question was read or finished in the moment the reading was
# logged; nothing of this run was kept, its proposal included.
RECORDED = "recorded"
PASSED_OVER = "passed_over"
THROWN_AWAY = "thrown_away"
SKIPPED = "skipped"

# Why a question is passed over or a reply is thrown away, beside the
# dispositions of a question that needs no call and the endings below: the
# question is no longer new; or the level, the documents or a figure is not
# what the request was made with.
GONE = "gone"
CHANGED = "changed"

# The endings of `post_assistant_answer` that say something moved after the
# second look. Every other that is no answer makes the reading `blocked`.
MOVED_ENDINGS = (
    "blocked_off",
    "figure_changed",
    "replaced_source",
    "not_the_askers_home",
    "already_answered",
    "already_finished",
)
# How `log_assistant_reading` ends where the question was read or finished
# meanwhile: by the command's own look, by the table's unique key, or by
# another run's call under the same key with other content.
ALREADY_CODES = (
    "already_read",
    "already_finished",
    "duplicate",
    "key_reuse_mismatch",
)


@dataclass(frozen=True)
class Answered:
    """What became of one question the runner was given. It holds ids and
    codes, and no text of a question or of a reply."""

    question_id: UUID
    # One of the four states.
    state: str
    # Why it was passed over, thrown away or skipped.
    why: str | None = None
    # Whether a model was called for it, which is what a run's limit counts.
    called: bool = False
    # What the reading holds, for a question that was recorded.
    reading_id: UUID | None = None
    outcome: str | None = None
    disposition: str | None = None
    codes: tuple[str, ...] = ()
    left_out: tuple[tuple[int, str], ...] = ()
    proposal_id: UUID | None = None
    answer_id: UUID | None = None
    # Why the call brought no reply, where the run stops for it.
    stopped: str | None = None


# --- The run -------------------------------------------------------------------------


def questions_to_answer(company_id: UUID) -> list[UUID]:
    """The company's questions a run takes: those whose status is `new`, by
    the one rule of `assistant/status.py`, oldest first."""
    with transaction.atomic():
        set_company(company_id)
        return list(
            OwnerQuestion.objects.filter(owner_questions_with_status("new"))
            .order_by("created_at", "id")
            .values_list("id", flat=True)
        )


def answer_key(question_id: UUID) -> str:
    """The key the agent's call for a question is stored under."""
    return f"homeowner-assistant:{question_id}"


def _ended(outcome: CommandOutcome) -> str:
    """How a call ended: its error code, or the outcome where it has
    none."""
    return outcome.error_code or outcome.outcome


def _agent(company_id: UUID) -> Agent:
    """The company's agent of this name, created as the system if there is
    none. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is not None:
        return agent
    outcome = asking.create_the_agent(company_id, AGENT_NAME)
    if outcome.outcome != "executed" or outcome.result is None:
        raise RunStopped(f"create_agent: {AGENT_NAME} {_ended(outcome)}")
    return Agent.objects.get(pk=outcome.result["agent_id"])


@dataclass(frozen=True)
class _Ground:
    """What a question is answered from, read before the call and again
    before the writing: the level the agent has, and the request, which
    holds the question, the documents and the figures."""

    question: OwnerQuestion
    level: str
    request: HomeownerRequest


def _question(question_id: UUID) -> OwnerQuestion:
    question = (
        OwnerQuestion.objects.select_related("portal_user")
        .filter(pk=question_id)
        .first()
    )
    if question is None:
        raise RunStopped(f"{question_id} is not an owner's question of this company")
    return question


def _is_new(question_id: UUID) -> bool:
    return OwnerQuestion.objects.filter(
        owner_questions_with_status("new"), pk=question_id
    ).exists()


def _documents(association_id: UUID) -> tuple[DocumentGiven, ...]:
    return tuple(
        DocumentGiven(
            id=str(document.id),
            kind=document.kind,
            title=document.title,
            sections=tuple(
                SectionGiven(
                    section.number, section.heading, section.body, section.is_replaced
                )
                for section in document.sections
            ),
        )
        for document in papers.documents_of(association_id)
    )


def _ground(question_id: UUID, prompt: HomeownerPrompt) -> _Ground | str:
    """What a question is answered from, or why no call is made for it:
    `gone`, or the disposition it is recorded with. The company must be set.

    Whose home it is comes from the stored question and the ownership of
    today: nothing of the question's text is read for it."""
    question = _question(question_id)
    if not _is_new(question_id):
        return GONE
    level = autonomy_level(question.association_id, POST_COMMAND)
    if level == "off":
        return LEVEL_OFF
    owned = ownership.units_owned_today(question.portal_user.person_id)
    if question.unit_id not in owned:
        return NOT_THE_ASKERS_HOME
    figures = home_sheets.home_sheet(
        question.unit_id, owned[question.unit_id], ownership.database_date()
    )
    documents = _documents(question.association_id)
    sent = QuestionSent(question.asked_on, question.text)
    reason = why_not_sent(sent, documents, figures)
    if reason is not None:
        return reason
    request = build_request(
        sent,
        documents,
        figures,
        purpose={"question": str(question_id)},
        prompt=prompt,
    )
    if is_too_large(request):
        return TOO_LARGE
    return _Ground(question, level, request)


def ask_model(
    model: HomeownerModel, request: HomeownerRequest, pause: Callable[[float], None]
) -> HomeownerReply | str:
    """The model's reply, or why there is none after the last attempt. A
    failure with no answer, and a request the API refused outright, raise
    RunStopped. The runner and the eval both ask it, so that a call that can
    be tried again is tried the same way by both."""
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


class _NothingKept(Exception):
    """Raised inside a transaction of the runner to roll it back, a
    proposal with it."""

    def __init__(self, state: str, why: str) -> None:
        super().__init__(why)
        self.state = state
        self.why = why


def answer_questions(
    company_id: UUID,
    question_ids: Iterable[UUID],
    model: HomeownerModel,
    *,
    limit: int | None = None,
    on_answered: Callable[[Answered], None] | None = None,
    pause: Callable[[float], None] | None = None,
    prompt: HomeownerPrompt = CURRENT_HOMEOWNER_PROMPT,
) -> list[Answered]:
    """Answer the questions given, in their order, one model call at a
    time, and return what became of each one reached. One that needs no call
    is recorded with none. The run ends once a model was called for as many
    questions as `limit` says. `on_answered` is called as each is done.
    `pause` waits between two attempts of one call; left out, it sleeps.

    Raises RunStopped where a call brought no reply, once its question is
    recorded as needing a person, and the spend guard's own error, with
    nothing recorded, where the guard refuses a call. The questions not yet
    reached stay new."""
    wait = wait_between_attempts if pause is None else pause
    done: list[Answered] = []
    calls = 0
    for question_id in question_ids:
        if limit is not None and calls >= limit:
            break
        answered = _answer_one(company_id, question_id, model, wait, prompt)
        done.append(answered)
        calls += answered.called
        if on_answered is not None:
            on_answered(answered)
        if answered.stopped is not None:
            raise RunStopped(answered.stopped)
    return done


def settle_questions(
    company_id: UUID,
    question_ids: Iterable[UUID],
    model_id: str,
    *,
    on_answered: Callable[[Answered], None] | None = None,
    prompt: HomeownerPrompt = CURRENT_HOMEOWNER_PROMPT,
) -> list[UUID]:
    """Record each of the questions that needs a person with no call, and
    return the others that are still new, in their order: those a model has
    to be called for. `model_id` is the model the run is made with, which a
    reading names also where nothing was called."""
    left: list[UUID] = []
    for question_id in question_ids:
        looked = _look(company_id, question_id, model_id, prompt)
        if isinstance(looked, Answered):
            if on_answered is not None:
                on_answered(looked)
        else:
            left.append(question_id)
    return left


def _look(
    company_id: UUID, question_id: UUID, model_id: str, prompt: HomeownerPrompt
) -> tuple[Agent, _Ground] | Answered:
    """The first look at a question, in one transaction: the agent and what
    the question is answered from, or what became of one that needs no
    call."""
    try:
        with transaction.atomic():
            set_company(company_id)
            agent = _agent(company_id)
            ground = _ground(question_id, prompt)
            if isinstance(ground, str) and ground != GONE:
                # A row is to be written: the asker's lock first, as in the
                # third step, and then what stands is asked again. Taken
                # after the reading's key, it could wait for a run that
                # holds the lock and waits for the key.
                lock_login(_question(question_id).portal_user_id)
                ground = _ground(question_id, prompt)
            if isinstance(ground, _Ground):
                return agent, ground
            if ground == GONE:
                return Answered(question_id, PASSED_OVER, why=GONE)
            return _log(
                company_id,
                agent,
                question_id,
                NEEDS_PERSON,
                ground,
                model_id=model_id,
                prompt=prompt,
            )
    except _NothingKept as kept:
        return Answered(question_id, kept.state, why=kept.why)


def _answer_one(
    company_id: UUID,
    question_id: UUID,
    model: HomeownerModel,
    pause: Callable[[float], None],
    prompt: HomeownerPrompt,
) -> Answered:
    # 1. What the question is answered from, in one transaction.
    looked = _look(company_id, question_id, model.model_id, prompt)
    if isinstance(looked, Answered):
        return looked
    agent, ground = looked

    # 2. The call, with no transaction of this module open.
    reply: HomeownerReply | None = None
    stopped: str | None = None
    try:
        asked = ask_model(model, ground.request, pause)
    except RunStopped as exc:
        stopped = exc.reason
    else:
        if isinstance(asked, str):
            stopped = asked
        else:
            reply = asked

    # 3. The second look and the writing, in another.
    try:
        with transaction.atomic():
            set_company(company_id)
            # Every command of this question takes the asker's lock first,
            # so what is looked at here stands until this commits.
            lock_login(ground.question.portal_user_id)
            if reply is None:
                answered = _write_no_reply(company_id, agent, ground, model, prompt)
            else:
                answered = _write(company_id, agent, ground, reply, model, prompt)
    except _NothingKept as kept:
        answered = Answered(question_id, kept.state, why=kept.why)
    return dataclasses.replace(answered, called=True, stopped=stopped)


def _write_no_reply(
    company_id: UUID,
    agent: Agent,
    ground: _Ground,
    model: HomeownerModel,
    prompt: HomeownerPrompt,
) -> Answered:
    """Give a question whose call brought no reply to a person. Nothing was
    made from what it was sent, so of the second look only the question's
    status is asked."""
    if not _is_new(ground.question.id):
        raise _NothingKept(SKIPPED, GONE)
    return _log(
        company_id,
        agent,
        ground.question.id,
        NEEDS_PERSON,
        CALL_FAILED,
        model_id=model.model_id,
        prompt=prompt,
        sections_sent=ground.request.sections_sent,
    )


def _write(
    company_id: UUID,
    agent: Agent,
    ground: _Ground,
    reply: HomeownerReply,
    model: HomeownerModel,
    prompt: HomeownerPrompt,
) -> Answered:
    """Look again, post what is usable as the agent and record the reading
    as the system. The company must be set and the asker's lock taken."""
    question = ground.question
    again = _ground(question.id, prompt)
    if isinstance(again, str):
        raise _NothingKept(THROWN_AWAY, again)
    # The request built again is the one that was sent: the same sections in
    # force, letter for letter, and the same figures.
    if again.level != ground.level or again.request != ground.request:
        raise _NothingKept(THROWN_AWAY, CHANGED)

    if reply.reply is None:
        checked = Checked()
        disposition: str = reply.no_reply or UNPARSED
    else:
        checked = check_reply(reply.reply, ground.request)
        disposition = checked.disposition
    outcome, posted_id = NEEDS_PERSON, None
    if disposition == USABLE:
        outcome, posted_id = _post(question, checked, agent)
        if posted_id is None:
            disposition = BLOCKED
    return _log(
        company_id,
        agent,
        question.id,
        outcome,
        disposition,
        model_id=model.model_id,
        prompt=prompt,
        codes=checked.codes,
        left_out=checked.left_out,
        proposal_id=posted_id if outcome == PROPOSED else None,
        answer_id=posted_id if outcome == ANSWERED else None,
        # The client refuses a request that is too large: it was not sent.
        sections_sent=(0 if disposition == TOO_LARGE else ground.request.sections_sent),
        reply=reply,
    )


def _post(
    question: OwnerQuestion, checked: Checked, agent: Agent
) -> tuple[str, UUID | None]:
    """Call `post_assistant_answer` as the agent: the outcome of the reading
    and the proposal's or the answer's id, or `needs_person` and None where
    the call was not taken. Raises `_NothingKept` where something moved
    after the second look."""
    outcome = execute(
        POST_COMMAND,
        {
            "question_id": str(question.id),
            "unit_id": str(question.unit_id),
            "association_id": str(question.association_id),
            "picks": [pick.as_payload() for pick in checked.usable],
        },
        answer_key(question.id),
        Actor.for_agent(agent),
    )
    if outcome.outcome == "proposed" and outcome.result is not None:
        return PROPOSED, UUID(outcome.result["proposal_id"])
    if outcome.outcome == "executed" and outcome.result is not None:
        if not get_command(POST_COMMAND).agent_may_execute:
            # Raising rolls the whole transaction back, the answer included.
            raise RunStopped(
                f"{POST_COMMAND} was carried out for question {question.id} by "
                "the agent, which may only propose it; nothing of it is kept"
            )
        return ANSWERED, UUID(outcome.result["answer_id"])
    if _ended(outcome) in MOVED_ENDINGS:
        raise _NothingKept(THROWN_AWAY, _ended(outcome))
    return NEEDS_PERSON, None


def _log(
    company_id: UUID,
    agent: Agent,
    question_id: UUID,
    outcome: str,
    disposition: str,
    *,
    model_id: str,
    prompt: HomeownerPrompt,
    codes: tuple[str, ...] = (),
    left_out: tuple[tuple[int, str], ...] = (),
    proposal_id: UUID | None = None,
    answer_id: UUID | None = None,
    sections_sent: int = 0,
    reply: HomeownerReply | None = None,
) -> Answered:
    """Record what became of a question. Of a pick that was left out only
    its place and its rule are handed on."""
    logged = asking.log_reading(
        company_id,
        {
            "question_id": str(question_id),
            "agent_id": str(agent.id),
            "outcome": outcome,
            "disposition": disposition,
            "codes": list(codes),
            "left_out": [{"pick": place, "rule": rule} for place, rule in left_out],
            "proposal_id": None if proposal_id is None else str(proposal_id),
            "answer_id": None if answer_id is None else str(answer_id),
            "sections_sent": sections_sent,
            "model": model_id,
            # The stand-in is sent no fixed text and goes by its own name.
            "prompt_version": (
                STAND_IN_MODEL if model_id == STAND_IN_MODEL else prompt.version
            ),
            "input_tokens": 0 if reply is None else reply.input_tokens,
            "output_tokens": 0 if reply is None else reply.output_tokens,
            "cache_read_tokens": 0 if reply is None else reply.cache_read_tokens,
            "cache_write_tokens": 0 if reply is None else reply.cache_write_tokens,
        },
    )
    if logged.outcome != "executed" or logged.result is None:
        if logged.error_code in ALREADY_CODES:
            raise _NothingKept(SKIPPED, str(logged.error_code))
        raise RunStopped(f"log_assistant_reading: {question_id} {_ended(logged)}")
    return Answered(
        question_id=question_id,
        state=RECORDED,
        reading_id=UUID(logged.result["reading_id"]),
        outcome=outcome,
        disposition=disposition,
        codes=codes,
        left_out=left_out,
        proposal_id=proposal_id,
        answer_id=answer_id,
    )
