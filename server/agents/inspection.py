"""The Inspection agent's runner: reads photographs, one model call each,
and proposes closings, with no model
(docs/specs/m4-7-2-photograph-reading.md).

Two entry points. `read_photographs(company_id, photograph_ids, model)`
reads exactly the photographs it is given and no others. For each it sends
the association's rules in force, the day and the picture, checks the
answer, proposes a finding for each thing found, and records what it made
of the photograph. `propose_closings(company_id)` calls no model: it
proposes closing a violation where every later photograph of the home was
read and none shows that kind. Nothing is stored about work to do: a
person, a script or the worker (`server/agents/work.py`) runs both, through
`manage.py read_inspection_photographs` or the seed.

The agent reads and proposes. `record_inspection_finding` and
`close_violation` are never carried out for an agent, whatever level is
set: where a call of one ends `executed` all the same, the runner rolls
everything of that photograph or that violation back and stops.

The model is not trusted. Its answer is checked with no database before
anything is proposed, and nothing in a picture can reach a command except
through the checked kinds and observations and, in the record of a
reading, the digits the model read and the reason it gave for handing the
photograph to a person. Code acts on none of them but to compare the
digits with the home's number, which the model is never told.

The company fence is set per transaction, so the runner works in short
transactions with the company set in each: one to read the photograph and
the rules, none while the model is called, and one to write. The writing
transaction takes the home's lock and reads again what the first read: a
reply that no longer holds is thrown away, and a later run reads the
photograph afresh.

This module joins the files that may build the system actor: the system
records what the agent did, through `log_photograph_reading` and
`log_closing_proposal`, which no agent and no staff member may call.
"""

import datetime
import re
import time
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef

from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level, execute
from actions.models import Agent
from agents.inspection_model import (
    CURRENT_INSPECTION_PROMPT,
    MAX_NUMBER_DIGITS,
    MAX_OBSERVATION_LENGTH,
    MAX_REASON_LENGTH,
    InspectionModel,
    InspectionPrompt,
    InspectionRequest,
    PhotographAnswer,
    PhotographReply,
    Picture,
    RuleSent,
    holds_a_tag,
)
from agents.invoice import RunStopped
from agents.model import (
    STAND_IN_MODEL,
    TOO_LARGE,
    ModelNoAnswer,
    ModelRejected,
    ModelRetryable,
)
from inspections import rules as closing_rules
from inspections import standing
from inspections.house_number import house_number, same_number
from inspections.kinds import RULE_KINDS
from inspections.models import (
    NEEDS_PERSON,
    NOTHING_FOUND,
    PROPOSED,
    READ_FINDINGS,
    READ_NOTHING,
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionPhotographWithdrawal,
    InspectionRound,
    PhotographLook,
    PhotographReading,
    Violation,
    ViolationClosing,
    ViolationClosingProposal,
)
from inspections.status import (
    CLOSING_COMMAND,
    FINDING_COMMAND,
    taken_back,
    waiting_proposals,
)
from ledger.owner import lock_unit
from tenancy.context import set_company
from tenancy.models import Unit

AGENT_NAME = "Inspection agent"

# The first attempt and at most two more, and only after a failure that
# came back as an answer from the API: a rate limit or a server error.
MAX_ATTEMPTS = 3
# How long to wait before the second and the third attempt, in seconds,
# unless the API names a longer wait, which is kept up to the cap.
RETRY_PAUSES = (5.0, 30.0)
RETRY_PAUSE_CAP = 90.0
# The status of a request the provider could not take: a picture it cannot
# read is expected to be answered so. The third in one run stops the run:
# three are more likely a broken request than three broken pictures.
BAD_REQUEST = 400
MOST_REJECTED_PICTURES = 2

# How a photograph can end, beside the two that are a read. Each hands it
# to a person.
DECLINED = "declined"
NO_NUMBER = "no_number"
WRONG_NUMBER = "wrong_number"
INVALID_ANSWER = "invalid_answer"
REJECTED_PICTURE = "rejected_picture"
BLOCKED = "blocked"

# The reasons the system writes for a person, each kept in the reading's
# row and shown as text. None quotes the reply. A photograph the model
# itself handed over keeps the model's own reason, checked, and one whose
# finding the action layer did not take keeps how that call ended.
REASONS = {
    NO_NUMBER: "No number could be read on the home.",
    WRONG_NUMBER: "The number read in the picture is not this home's.",
    INVALID_ANSWER: "The model's reply broke a rule of the answer and was not used.",
    "refused": "The model refused to answer for this photograph.",
    "truncated": "The model's reply was cut off before it was complete.",
    "unparsed": "The model's reply could not be read as an answer.",
    TOO_LARGE: "The request was too large to send.",
    REJECTED_PICTURE: "The picture could not be read by the model.",
}

# The faults of an answer, in the order the check looks for them. The
# check names the one it found first, as a code the eval reads and no row
# keeps.
FAULT_REASON = "reason"
FAULT_KIND_NOT_IN_FORCE = "kind_not_in_force"
FAULT_KIND_TWICE = "kind_twice"
FAULT_OBSERVATION = "observation"
FAULT_NUMBER = "number_seen"

# Why a photograph was passed over: no reading is written for it, and a
# later run takes it up again where it still can be read.
GONE = "gone"
NO_RULE = "no_rule"
LEVEL_OFF = "level_off"
TAG_IN_TEXT = "tag_in_text"
CHANGED = "changed"
READ_MEANWHILE = "read_meanwhile"
PASSED_OVER_WORDS = {
    GONE: "it was withdrawn, or has a reading, a look or a finding already",
    NO_RULE: "no rule is in force for its association",
    LEVEL_OFF: f"agents are switched off for {FINDING_COMMAND}",
    TAG_IN_TEXT: (
        "a rule's section holds a tag as written and cannot be marked as data"
    ),
    CHANGED: (
        "what it was read against changed while the model was called; the "
        "reply was thrown away"
    ),
    READ_MEANWHILE: "another run read it meanwhile",
}

_DIGITS = re.compile(r"[0-9]+")


def system_actor(company_id: UUID) -> Actor:
    """The system actor for a company: what records a reading and a
    proposed closing, and creates the agent."""
    return Actor.system(company_id)


# --- The request ---------------------------------------------------------------------


def build_request(
    rules: Sequence[RuleSent],
    walked_on: datetime.date,
    picture: Picture,
    *,
    purpose: dict[str, str] | None = None,
    prompt: InspectionPrompt = CURRENT_INSPECTION_PROMPT,
) -> InspectionRequest:
    """The request for one photograph: a plain function of the rules in
    force, the day the round was walked and the picture, which reads no
    database. The runner hands it what it read, and the eval what the
    world's files hold. It names what a request holds: the rules, in the
    order of the kinds, the day and the picture, and nothing of the home.
    The rules are sent in the order of `RULE_KINDS`, whatever order they
    were handed in, one for a kind, and so six at most. `prompt` is the
    version of the fixed text in use: the kinds a reply can name are that
    version's.

    Raises ValueError for rules that cannot be sent: none at all, a kind
    twice, or a section that holds a tag as written."""
    by_kind = {rule.kind: rule for rule in rules}
    if not by_kind or len(by_kind) != len(rules):
        raise ValueError("a request holds one rule at least, and one for a kind")
    if any(holds_a_tag(rule) for rule in rules):
        raise ValueError("a section holds a tag as written and cannot be marked")
    return InspectionRequest(
        prompt=prompt,
        rules=tuple(by_kind[kind] for kind in RULE_KINDS if kind in by_kind),
        walked_on=walked_on,
        picture=picture,
        purpose={} if purpose is None else purpose,
    )


# --- Checking an answer, with no database --------------------------------------------


@dataclass(frozen=True)
class Found:
    """One thing a checked answer found: its kind and what is seen."""

    kind: str
    observation: str


@dataclass(frozen=True)
class Checked:
    """What the check made of a reply: how the photograph ends, the reason
    kept where it goes to a person, the digits the model read where it read
    any that can be kept, what it found where it is a read, and, for an
    answer that broke a rule, the fault found first."""

    disposition: str
    reason: str | None = None
    number_seen: str | None = None
    found: tuple[Found, ...] = ()
    fault: str | None = None

    @property
    def outcome(self) -> str:
        """The reading's outcome: nothing found, proposed, or a person."""
        if self.disposition == READ_NOTHING:
            return NOTHING_FOUND
        if self.disposition == READ_FINDINGS:
            return PROPOSED
        return NEEDS_PERSON

    @property
    def is_read(self) -> bool:
        return self.disposition in (READ_NOTHING, READ_FINDINGS)


def _handed_over(disposition: str, number_seen: str | None = None) -> Checked:
    return Checked(disposition, REASONS[disposition], number_seen)


def _invalid(fault: str) -> Checked:
    return Checked(INVALID_ANSWER, REASONS[INVALID_ANSWER], fault=fault)


def _stripped(text: object) -> str:
    """A text with the white space at its two ends removed, as a command's
    payload removes it, so that the eval and a command agree. Anything
    that is no text is empty."""
    return text.strip() if isinstance(text, str) else ""


# The two classes of character a reply's text may not hold: the control
# characters, a line break and the NUL character among them, and the
# surrogates, which are no characters by themselves.
_NOT_STORED = ("Cc", "Cs")


def _can_be_stored(text: str) -> bool:
    """Whether a text of a reply can be stored and shown as it is. The
    database takes no NUL character in a text or in a payload, a text with
    half of a surrogate pair cannot be written as UTF-8 at all, and a
    control character is no part of a sentence. A call that stores such a
    text fails outside any handler, after the model was paid for, so a
    reply that holds one is refused here, where every other rule of an
    answer is."""
    return not any(unicodedata.category(character) in _NOT_STORED for character in text)


def _one_line(text: str, most: int) -> bool:
    """Whether a text is 1 to `most` characters on one line, each of which
    can be stored. A line break is a control character."""
    return 1 <= len(text) <= most and _can_be_stored(text)


def check_answer(
    answer: PhotographAnswer, request: InspectionRequest, number: str | None
) -> Checked:
    """What can be checked from an answer, the rules that were sent and the
    home's own number, with no database. The schema cannot say which
    fields go with which outcome, so this does, and the model is not
    trusted.

    An answer that breaks a rule is `invalid_answer`, with the fault found
    first, in this order: a `needs_person` answer whose reason is not 1 to
    500 characters on one line; a kind that was not sent as in force; a
    kind that stands twice; an observation that is not 1 to 300 characters
    on one line; a `number_seen` that holds anything but 1 to 20 of the
    digits 0 to 9. A reason or an observation that holds a control
    character or half of a surrogate pair is not on one line of text the
    database can take, and is the same fault: nothing of such a reply is
    stored. What a `needs_person` answer holds in `found` is
    ignored, and so is a reason on a `read`. A `number_seen` that is none,
    empty or white space alone is none. `words_seen` is not looked at.

    Then: a valid `needs_person` answer is `declined`, with the model's
    own reason; a `read` with no number is `no_number`; a `read` whose
    number is not the home's, as whole numbers, is `wrong_number`; and
    what is left is `read_nothing` or `read_findings`. A photograph whose
    number is missing or wrong goes to a person and nothing it found is
    kept, whatever it found.
    """
    declined = answer.outcome == "needs_person"
    reason = _stripped(answer.reason)
    if declined and not _one_line(reason, MAX_REASON_LENGTH):
        return _invalid(FAULT_REASON)
    found: list[Found] = []
    if not declined:
        sent = [rule.kind for rule in request.rules]
        kinds = [entry.kind for entry in answer.found]
        if any(kind not in sent for kind in kinds):
            return _invalid(FAULT_KIND_NOT_IN_FORCE)
        if len(kinds) != len(dict.fromkeys(kinds)):
            return _invalid(FAULT_KIND_TWICE)
        for entry in answer.found:
            observation = _stripped(entry.observation)
            if not _one_line(observation, MAX_OBSERVATION_LENGTH):
                return _invalid(FAULT_OBSERVATION)
            found.append(Found(entry.kind, observation))
    number_seen = _stripped(answer.number_seen) or None
    if number_seen is not None and (
        len(number_seen) > MAX_NUMBER_DIGITS or not _DIGITS.fullmatch(number_seen)
    ):
        return _invalid(FAULT_NUMBER)

    if declined:
        return Checked(DECLINED, reason, number_seen)
    if number_seen is None:
        return _handed_over(NO_NUMBER)
    if number is None or not same_number(number_seen, number):
        return _handed_over(WRONG_NUMBER, number_seen)
    # In the order of the kinds, whatever order the answer had.
    in_order = tuple(
        entry for kind in RULE_KINDS for entry in found if entry.kind == kind
    )
    return Checked(
        READ_FINDINGS if in_order else READ_NOTHING,
        number_seen=number_seen,
        found=in_order,
    )


def check_reply(
    reply: PhotographReply, request: InspectionRequest, number: str | None
) -> Checked:
    """What the runner makes of a reply: a read, or a photograph for a
    person. A refusal, a reply cut off for length, a reply that does not
    parse and a request that was too large to send are not answers."""
    if reply.answer is None:
        return _handed_over(reply.no_answer or "unparsed")
    return check_answer(reply.answer, request, number)


# --- What a run did -------------------------------------------------------------------


@dataclass(frozen=True)
class Read:
    """What became of one photograph the runner was given."""

    photograph_id: UUID
    # `read`: a reading was logged. `passed_over`: no reading was written,
    # and `why` says which of the reasons it was. `left`: the model call
    # failed three times, the photograph has no reading and a later run
    # takes it up again.
    state: str
    reading_id: UUID | None = None
    outcome: str | None = None
    disposition: str | None = None
    proposal_ids: tuple[UUID, ...] = ()
    reason: str | None = None
    reply: PhotographReply | None = None
    why: str | None = None


@dataclass(frozen=True)
class ClosingProposed:
    """What became of one violation `propose_closings` took up."""

    violation_id: UUID
    # `proposed`: a closing was proposed and logged. `passed_over`: none
    # was, and `why` says what did not hold.
    state: str
    photograph_id: UUID | None = None
    proposal_id: UUID | None = None
    why: str | None = None


# --- The run --------------------------------------------------------------------------


def _agent(company_id: UUID) -> Agent:
    """The company's agent named "Inspection agent", created as the system
    actor if there is none. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is not None:
        return agent
    outcome = execute(
        "create_agent",
        {"name": AGENT_NAME},
        "inspection-agent:create_agent",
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


def wait_between_attempts(seconds: float) -> None:
    """Wait before another attempt of a call the API answered with a rate
    limit or a server error."""
    time.sleep(seconds)


class Asking:
    """How a run asks its model: one call for a photograph, at most two
    more after an answer that was a rate limit or a server error, none
    after a call with no answer, and no other model tried. It counts the
    requests the provider refused as bad requests, which is how a picture
    it cannot read is expected to be answered: such a photograph goes to a
    person and the run goes on, and the third in one run stops it. The
    runner and the eval both ask through one of these, one for a run."""

    def __init__(self, model: InspectionModel, pause: Callable[[float], None]) -> None:
        self.model = model
        self.pause = pause
        self.rejected = 0

    def ask(self, request: InspectionRequest) -> PhotographReply | str | None:
        """The model's reply; or why there is none after the last attempt,
        as a text; or None for a picture the provider could not read. A
        failure with no answer, a request the API refused for anything
        but a bad request, and a third bad request stop the run."""
        failure = ""
        for attempt in range(MAX_ATTEMPTS):
            try:
                return self.model.answer(request)
            except ModelRetryable as exc:
                failure = exc.reason
                if attempt + 1 < MAX_ATTEMPTS:
                    wait = max(RETRY_PAUSES[attempt], exc.retry_after or 0.0)
                    self.pause(min(wait, RETRY_PAUSE_CAP))
            except ModelRejected as exc:
                if exc.status != BAD_REQUEST:
                    raise RunStopped(exc.reason) from None
                self.rejected += 1
                if self.rejected > MOST_REJECTED_PICTURES:
                    raise RunStopped(
                        f"{exc.reason} for the third time in this run: three "
                        "are more likely a broken request than three broken "
                        "pictures"
                    ) from None
                return None
            except ModelNoAnswer as exc:
                raise RunStopped(exc.reason) from None
        return failure


def answer_for(
    asking: Asking, request: InspectionRequest, number: str | None
) -> tuple[Checked | None, PhotographReply | None, str | None]:
    """What a run makes of one request, for the runner and for the eval
    alike: what the check gives, the reply itself where one came, and, for
    a call that failed after its last attempt, why. `number` is the home's
    own number. A home whose street begins with no digit has no number to
    hold a picture to: its photograph is not sent and goes to a person. A
    picture the provider could not read goes to a person too. Raises what
    `Asking.ask` raises when the run cannot go on."""
    if number is None:
        return _handed_over(NO_NUMBER), None, None
    # The call. No transaction of the runner is open.
    asked = asking.ask(request)
    if isinstance(asked, str):
        return None, None, asked
    if asked is None:
        return _handed_over(REJECTED_PICTURE), None, None
    # What can be checked with no database.
    return check_reply(asked, request, number), asked, None


@dataclass(frozen=True)
class _Line:
    """One rule line in force a request was built from: its kind, the
    line's id and the digest of its words as they stood."""

    kind: str
    rule_id: UUID
    text_sha256: str


@dataclass(frozen=True)
class _Ground:
    """What the runner read of a photograph before the model was called,
    and reads again under the home's lock before it writes."""

    photograph: InspectionPhotograph
    # The home's own number, or None for a home whose street begins with
    # no digit.
    number: str | None
    rules: tuple[RuleSent, ...]
    lines: tuple[_Line, ...]


def _holds_a_finding(photograph_id: UUID) -> bool:
    """Whether a photograph holds a finding that was not taken back."""
    violations = list(
        InspectionFinding.objects.filter(photograph_id=photograph_id).values_list(
            "violation_id", flat=True
        )
    )
    if not violations:
        return False
    closed_as = dict(
        ViolationClosing.objects.filter(violation_id__in=violations).values_list(
            "violation_id", "reason"
        )
    )
    return any(not taken_back(closed_as.get(violation)) for violation in violations)


def _ground(photograph_id: UUID) -> _Ground | str:
    """What a photograph is read against, or why it is passed over: it was
    withdrawn or has a reading, a look or a finding already; no rule is in
    force; agents are switched off for the finding's command; or a section
    holds a tag. The company must be set."""
    photograph = (
        InspectionPhotograph.objects.select_related("round")
        .filter(pk=photograph_id)
        .first()
    )
    if photograph is None:
        raise RunStopped(f"{photograph_id} is not a photograph of this company")
    if (
        closing_rules.is_withdrawn(photograph.id)
        or PhotographReading.objects.filter(photograph_id=photograph.id).exists()
        or PhotographLook.objects.filter(photograph_id=photograph.id).exists()
        or _holds_a_finding(photograph.id)
    ):
        return GONE
    association_id = photograph.round.association_id
    in_force = standing.rules_in_force(association_id)
    if not in_force:
        # There is nothing to hold a picture against.
        return NO_RULE
    if autonomy_level(association_id, FINDING_COMMAND) == "off":
        # Nothing could be proposed, and the call would be paid for nothing.
        return LEVEL_OFF
    rules = []
    lines = []
    for kind in RULE_KINDS:
        if kind not in in_force:
            continue
        words = standing.rule_text(in_force[kind])
        rules.append(
            RuleSent(
                kind=kind,
                number=words.number,
                heading=words.heading,
                body=words.body,
                pickup_weekday=in_force[kind].pickup_weekday,
            )
        )
        lines.append(
            _Line(
                kind=kind,
                rule_id=in_force[kind].id,
                text_sha256=standing.words_sha256(
                    words.number, words.heading, words.body
                ),
            )
        )
    if any(holds_a_tag(rule) for rule in rules):
        return TAG_IN_TEXT
    unit = Unit.objects.get(pk=photograph.unit_id)
    return _Ground(
        photograph=photograph,
        number=house_number(unit.street),
        rules=tuple(rules),
        lines=tuple(lines),
    )


def read_photographs(
    company_id: UUID,
    photograph_ids: Iterable[UUID],
    model: InspectionModel,
    *,
    purpose_of: Callable[[UUID], dict[str, str]] | None = None,
    on_read: Callable[[Read], None] | None = None,
    pause: Callable[[float], None] | None = None,
    prompt: InspectionPrompt = CURRENT_INSPECTION_PROMPT,
) -> list[Read]:
    """Read exactly the photographs given, one model call at a time, and
    return what became of each. A photograph that cannot be read now is
    passed over and the model is not called for it. `on_read` is called as
    each photograph is done. `pause` waits between two attempts of one
    call; left out, it sleeps.

    Raises RunStopped, or the spend guard's own error, when the run cannot
    go on; the photographs not yet reached get no reading.
    """
    asking = Asking(model, wait_between_attempts if pause is None else pause)
    done = []
    for photograph_id in photograph_ids:
        read = _read_one(company_id, photograph_id, asking, purpose_of, prompt)
        done.append(read)
        if on_read is not None:
            on_read(read)
    return done


def _read_one(
    company_id: UUID,
    photograph_id: UUID,
    asking: Asking,
    purpose_of: Callable[[UUID], dict[str, str]] | None,
    prompt: InspectionPrompt,
) -> Read:
    # 1 and 2: the agent, and what the photograph is read against, in one
    # transaction with the company set.
    with transaction.atomic():
        set_company(company_id)
        agent = _agent(company_id)
        ground = _ground(photograph_id)
        if isinstance(ground, str):
            return Read(photograph_id, "passed_over", why=ground)
        content = bytes(
            InspectionPhotographImage.objects.values_list("content", flat=True).get(
                photograph_id=photograph_id
            )
        )
        purpose = (
            {"photograph": str(photograph_id)}
            if purpose_of is None
            else purpose_of(photograph_id)
        )
        request = build_request(
            ground.rules,
            ground.photograph.round.walked_on,
            Picture(ground.photograph.content_type, content),
            purpose=purpose,
            prompt=prompt,
        )

    # 3 and 4. The call, with no transaction of this function open, and
    # what can be checked with no database.
    checked, reply, failure = answer_for(asking, request, ground.number)
    if checked is None:
        return Read(photograph_id, "left", why=failure)

    # 5. Everything that needs the database, inside the fence.
    try:
        with transaction.atomic():
            set_company(company_id)
            return _write(
                company_id, agent, ground, checked, reply, asking.model, prompt
            )
    except _PassedOver as passed:
        return Read(photograph_id, "passed_over", why=passed.why)


class _PassedOver(Exception):
    """Raised inside the writing transaction to roll it back."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


def _write(
    company_id: UUID,
    agent: Agent,
    ground: _Ground,
    checked: Checked,
    reply: PhotographReply | None,
    model: InspectionModel,
    prompt: InspectionPrompt,
) -> Read:
    """Propose each thing found as the agent, and log what became of the
    photograph as the system actor. The company must be set, inside the
    transaction that all of it belongs to."""
    photograph = ground.photograph
    # First the home's lock, and then again what was read before the call.
    # Where it no longer holds, the reply is thrown away: nothing is
    # written, for a reply that found nothing as for any other.
    lock_unit(photograph.unit_id)
    again = _ground(photograph.id)
    if isinstance(again, str):
        raise _PassedOver(GONE if again == GONE else CHANGED)
    if again.lines != ground.lines or again.rules != ground.rules:
        raise _PassedOver(CHANGED)

    proposals: list[tuple[str, str]] = []
    for found in checked.found:
        outcome = execute(
            FINDING_COMMAND,
            {
                "photograph_id": str(photograph.id),
                "kind": found.kind,
                "observation": found.observation,
            },
            f"inspection-agent:{photograph.id}:{found.kind}",
            Actor.for_agent(agent),
        )
        if outcome.outcome == "proposed" and outcome.result is not None:
            proposals.append((found.kind, outcome.result["proposal_id"]))
            continue
        if outcome.outcome == "executed":
            # Raising rolls the whole transaction back, finding included.
            raise RunStopped(
                f"{FINDING_COMMAND} was carried out for photograph "
                f"{photograph.id}: the Inspection agent may only propose; the "
                "finding was not recorded and nothing of this photograph is kept"
            )
        # A refusal as not valid, or a level set in the moment since the
        # check above. The proposals already made stay and are named in
        # the reading, and nothing more is called for the photograph.
        checked = Checked(
            BLOCKED, _ended(outcome)[:MAX_REASON_LENGTH], checked.number_seen
        )
        break

    logged = execute(
        "log_photograph_reading",
        {
            "photograph_id": str(photograph.id),
            "agent_id": str(agent.id),
            "outcome": checked.outcome,
            "disposition": checked.disposition,
            "rules_sent": len(ground.lines),
            "number_seen": checked.number_seen,
            "reason": checked.reason,
            "model": model.model_id if reply is None else reply.model,
            "prompt_version": (
                _version(model, prompt) if reply is None else reply.prompt_version
            ),
            "input_tokens": 0 if reply is None else reply.input_tokens,
            "output_tokens": 0 if reply is None else reply.output_tokens,
            "cache_read_tokens": 0 if reply is None else reply.cache_read_tokens,
            "cache_write_tokens": 0 if reply is None else reply.cache_write_tokens,
            "rules": [
                {
                    "kind": line.kind,
                    "rule_id": str(line.rule_id),
                    "text_sha256": line.text_sha256,
                }
                for line in ground.lines
            ],
            "proposals": [
                {"kind": kind, "proposal_id": proposal_id}
                for kind, proposal_id in proposals
            ],
        },
        f"inspection-agent:log:{photograph.id}",
        system_actor(company_id),
    )
    if logged.outcome != "executed" or logged.result is None:
        # Whatever the reason: `already_read` and a key that another run's
        # call holds are the two ways it is expected to. Nothing of this
        # one is kept, its proposals included.
        raise _PassedOver(READ_MEANWHILE)
    return Read(
        photograph.id,
        "read",
        reading_id=UUID(logged.result["reading_id"]),
        outcome=checked.outcome,
        disposition=checked.disposition,
        proposal_ids=tuple(UUID(proposal_id) for _, proposal_id in proposals),
        reason=checked.reason,
        reply=reply,
    )


def _version(model: InspectionModel, prompt: InspectionPrompt) -> str:
    """The name of the fixed text a reading holds where no reply came: the
    stand-in's own name for the stand-in, which is sent none, and the
    prompt's version otherwise."""
    return STAND_IN_MODEL if model.model_id == STAND_IN_MODEL else prompt.version


# --- Closings, proposed by code ------------------------------------------------------

# Why no closing was proposed for a violation, beside the names
# `why_no_closing_from_readings` gives.
CLOSED = "closed"
CLOSING_OFF = "level_off"
NO_LATER_PHOTOGRAPH = "no_later_photograph"
CLOSING_WAITS = "closing_waits"
PROPOSED_FROM_IT = "proposed_from_it"


def propose_closings(company_id: UUID) -> list[ClosingProposed]:
    """Propose closing each violation of the company that the readings of
    a later round show put right, and return what became of each violation
    that is not closed. It calls no model.

    A violation is taken in a transaction of its own, under its home's
    lock, which is taken before anything of the violation is read, so that
    two runs cannot each propose and no finding is recorded between the
    reading and the proposal. A closing is proposed where all four of
    these hold: every photograph of the home in the latest later round was
    read and held against the rule line that stands; none of them has ever
    had a proposal of a finding of the kind; for trash containers the
    round was walked neither on the pickup weekday nor on the day before
    it; and no closing of the violation waits and none was proposed from
    that photograph before. The first three are
    `why_no_closing_from_readings`, which an approval asks again.

    Raises RunStopped where `close_violation` is carried out for the
    agent."""
    with transaction.atomic():
        set_company(company_id)
        agent = _agent(company_id)
        closed = ViolationClosing.objects.values("violation_id")
        open_ones = list(
            Violation.objects.exclude(pk__in=closed)
            .order_by("id")
            .values_list("id", "unit_id")
        )
    done = []
    for violation_id, unit_id in open_ones:
        try:
            with transaction.atomic():
                set_company(company_id)
                done.append(_propose_closing(company_id, agent, violation_id, unit_id))
        except _PassedOver as passed:
            done.append(ClosingProposed(violation_id, "passed_over", why=passed.why))
    return done


def _propose_closing(
    company_id: UUID, agent: Agent, violation_id: UUID, unit_id: UUID
) -> ClosingProposed:
    """Propose closing one violation, or say what did not hold. The
    company must be set, inside the violation's own transaction."""
    lock_unit(unit_id)
    violation = Violation.objects.get(pk=violation_id)

    def passed_over(why: str) -> ClosingProposed:
        return ClosingProposed(violation_id, "passed_over", why=why)

    if closing_rules.closing_of(violation.id) is not None:
        return passed_over(CLOSED)
    if autonomy_level(violation.association_id, CLOSING_COMMAND) == "off":
        return passed_over(CLOSING_OFF)
    last = closing_rules.sightings_of(violation.id)[-1]
    of_round = closing_rules.latest_later_round(
        violation, last.photograph.round.walked_on
    )
    if not of_round:
        return passed_over(NO_LATER_PHOTOGRAPH)
    # The one of them with the greatest id.
    photograph = of_round[0]
    why = closing_rules.why_no_closing_from_readings(violation, photograph)
    if why is not None:
        return passed_over(why)
    if waiting_proposals(CLOSING_COMMAND, violation_id=violation.id):
        return passed_over(CLOSING_WAITS)
    if ViolationClosingProposal.objects.filter(
        violation_id=violation.id, photograph_id=photograph.id
    ).exists():
        return passed_over(PROPOSED_FROM_IT)

    outcome = execute(
        CLOSING_COMMAND,
        {
            "violation_id": str(violation.id),
            "reason": "cured",
            "photograph_id": str(photograph.id),
            "note": "",
            "from_readings": True,
        },
        f"inspection-agent:close:{violation.id}:{photograph.id}",
        Actor.for_agent(agent),
    )
    if outcome.outcome == "executed":
        # Raising rolls the violation's transaction back, closing included.
        raise RunStopped(
            f"{CLOSING_COMMAND} was carried out for violation {violation.id}: "
            "the Inspection agent may only propose; the violation was not "
            "closed"
        )
    if outcome.outcome != "proposed" or outcome.result is None:
        # No row is written, and it is counted in the totals.
        return passed_over(_ended(outcome))
    proposal_id: str = outcome.result["proposal_id"]
    logged = execute(
        "log_closing_proposal",
        {
            "violation_id": str(violation.id),
            "photograph_id": str(photograph.id),
            "agent_id": str(agent.id),
            "proposal_id": proposal_id,
        },
        f"inspection-agent:log-close:{violation.id}:{photograph.id}",
        system_actor(company_id),
    )
    if logged.outcome != "executed":
        # The violation's transaction is rolled back, its proposal with it.
        raise _PassedOver(_ended(logged))
    return ClosingProposed(
        violation_id,
        "proposed",
        photograph_id=photograph.id,
        proposal_id=UUID(proposal_id),
    )


# --- For the commands -----------------------------------------------------------------


def _not_read(rounds: Iterable[UUID]) -> list[UUID]:
    """The photographs of some rounds that the runner takes up, by their
    round's association, the home's label and then their id: those that
    are not withdrawn and have no reading, no look and no finding that was
    not taken back. The company must be set."""
    photographs = (
        InspectionPhotograph.objects.filter(
            ~Exists(
                InspectionPhotographWithdrawal.objects.filter(
                    photograph_id=OuterRef("pk")
                )
            ),
            ~Exists(PhotographReading.objects.filter(photograph_id=OuterRef("pk"))),
            ~Exists(PhotographLook.objects.filter(photograph_id=OuterRef("pk"))),
            round_id__in=list(rounds),
        )
        .order_by("round__association_id", "unit__label", "id")
        .values_list("id", flat=True)
    )
    return [
        photograph_id
        for photograph_id in photographs
        if not _holds_a_finding(photograph_id)
    ]


def photographs_to_read(
    company_id: UUID, round_id: UUID | None = None, limit: int | None = None
) -> list[UUID]:
    """The photographs a run takes up: those of the round named, or, with
    no round named, of the latest round of each association, that are not
    withdrawn and have no reading, no look and no finding that was not
    taken back, by the home's label. The limit counts what is left."""
    with transaction.atomic():
        set_company(company_id)
        if round_id is not None:
            if not InspectionRound.objects.filter(pk=round_id).exists():
                raise RunStopped(f"{round_id} is not a round of this company")
            rounds = [round_id]
        else:
            latest: dict[UUID, UUID] = {}
            for walked_id, association_id in InspectionRound.objects.order_by(
                "association_id", "walked_on"
            ).values_list("id", "association_id"):
                latest[association_id] = walked_id
            rounds = list(latest.values())
        left = _not_read(rounds)
        return left if limit is None else left[:limit]
