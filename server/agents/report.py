"""The board report agent's runner: drafts the manager's report of a closed
month, one model call each, and proposes that month's board packet with
the report as its note.

Code plans, the model writes, code checks, a person decides. For one month:
the sheet and the plan are built from the books (`agents/report_sheet.py`);
the model is called outside any transaction; its reply is checked with no
database (`agents/report_model.py`); and then, in one transaction, the
packet is proposed as the agent and what became of the month is logged as
the system actor. A reply that fails a check is no draft: the month needs
a person, and nothing of the reply is stored.

The agent only proposes. It calls `make_board_packet`, and if that call
ends anything but `proposed`, because the level was changed to `auto` or to
`off` while the model was being called, the transaction is rolled back,
nothing of the month is stored and the run stops. A month is drafted once:
a rejected draft is not drafted again.

`draft_reports(company_id, months, model)` drafts exactly the months it is
given. `manage.py draft_board_reports` gives it the latest closed month of
each association that has neither a packet nor a draft; `manage.py
seed_board_report` gives it one named month, for the merge check and the
demo. Nothing is stored about work to do: a person, a script or the worker
(`server/agents/work.py`) runs them.

The company fence is set per transaction, so the runner works in short
transactions with the company set in each: one to read the month, none
while the model is called, and one to write.

This module joins the files that may build the system actor: the system
records what the agent did, through `log_board_report_draft`, which no
agent and no staff member may call. The seeding command and the eval get
the actor's company from here.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef

from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level, execute
from actions.models import Agent, AutonomySetting
from agents.invoice import (
    MAX_ATTEMPTS,
    RETRY_PAUSE_CAP,
    RETRY_PAUSES,
    RunStopped,
    wait_between_attempts,
)
from agents.model import ModelNoAnswer, ModelRejected, ModelRetryable
from agents.models import BoardReportDraft
from agents.report_model import (
    CURRENT_REPORT_PROMPT,
    CheckedReport,
    NeedsPerson,
    ReportModel,
    ReportPrompt,
    ReportReply,
    ReportRequest,
    check_reply,
)
from agents.report_sheet import Item, Sheet, report_plan, report_sheet
from ledger.models import Fund, Period
from packets.commands.make_board_packet import first_day_of
from packets.content import PacketContentError
from packets.models import BoardPacket
from tenancy.context import set_company
from tenancy.models import Association
from world.loader import ID_MAP_FILE, LoadError, read_id_map

AGENT_NAME = "Board report agent"
MAKE_COMMAND = "make_board_packet"
LOG_COMMAND = "log_board_report_draft"

# How `log_board_report_draft` ends when the month was drafted while the
# model was being called: the command found the draft (`already_drafted`),
# the unique key did (`duplicate`), or another run logged it under the same
# key with other content (`key_reuse_mismatch`).
ALREADY_DRAFTED_CODES = ("already_drafted", "duplicate", "key_reuse_mismatch")

# What became of a month the runner was given. `drafted`: a draft was
# logged, a report or a month that needs a person. `skipped`: the month has
# a draft or a packet, so nothing is done. `waiting`: the level of
# `make_board_packet` there is `off` or `auto`, so nothing is done until it
# is changed, or the month's sheet cannot be built. `open`: the month is
# not closed, or is no month of the ledger. `left`: the model call failed three times, the month has no draft
# and a later run takes it up again.
DRAFTED = "drafted"
SKIPPED = "skipped"
WAITING = "waiting"
OPEN = "open"
LEFT = "left"

HAS_DRAFT = "it has a draft already"
HAS_PACKET = "a packet of the month was made already"
LEVEL_OFF = f"agents are switched off for {MAKE_COMMAND} there"
LEVEL_AUTO = f"the level of {MAKE_COMMAND} is auto there, and this agent only proposes"
NO_CLOSED_MONTH = "it has no closed month yet"
NO_SHEET = "the month's figures cannot be read"


def system_actor(company_id: UUID) -> Actor:
    """The system actor for a company: what records a draft and creates the
    agent."""
    return Actor.system(company_id)


def month_label(period: Period) -> str:
    """A month of the ledger written YYYY-MM."""
    return period.first_day.isoformat()[:7]


# --- What a run did ------------------------------------------------------------------


@dataclass(frozen=True)
class Drafted:
    """What became of one month the runner was given."""

    association_id: UUID
    # Written YYYY-MM.
    month: str
    state: str
    association_name: str | None = None
    # Why a month was skipped, waits, is open or was left.
    why: str | None = None
    draft_id: UUID | None = None
    # `drafted` or `needs_person`, for a month whose draft was logged.
    outcome: str | None = None
    disposition: str | None = None
    proposal_id: UUID | None = None
    reason: str | None = None
    reply: ReportReply | None = field(default=None, repr=False)

    @property
    def name(self) -> str:
        """The month as a line of a command names it."""
        return f"{self.association_name or self.association_id} {self.month}"


def drafted_line(drafted: Drafted, name: str | None = None) -> str:
    """One month of a run, as a command prints it, under the month's own
    name unless another is given."""
    named = drafted.name if name is None else name
    if drafted.state == SKIPPED:
        return f"{named}: skipped: {drafted.why}"
    if drafted.state in (WAITING, OPEN):
        return f"{named}: not drafted: {drafted.why}"
    if drafted.state == LEFT:
        return f"{named}: left with no draft ({drafted.why})"
    if drafted.outcome == DRAFTED:
        return f"{named}: drafted, proposal {drafted.proposal_id}"
    return f"{named}: needs a person ({drafted.disposition}): {drafted.reason}"


# --- The request ---------------------------------------------------------------------


def build_request(
    association_name: str,
    month: str,
    items: tuple[Item, ...],
    purpose: dict[str, str],
    prompt: ReportPrompt = CURRENT_REPORT_PROMPT,
) -> ReportRequest:
    """The request for one month: the association's name, the month and
    the plan's items."""
    return ReportRequest(
        prompt=prompt,
        association_name=association_name,
        month=month,
        items=items,
        purpose=purpose,
    )


def ask(
    model: ReportModel, request: ReportRequest, pause: Callable[[float], None]
) -> ReportReply | str:
    """The model's reply, or why there is none after the last attempt. A
    failure with no answer, and a request the API refused outright, stop
    the run."""
    failure = ""
    for attempt in range(MAX_ATTEMPTS):
        try:
            return model.write(request)
        except ModelRetryable as exc:
            failure = exc.reason
            if attempt + 1 < MAX_ATTEMPTS:
                wait = max(RETRY_PAUSES[attempt], exc.retry_after or 0.0)
                pause(min(wait, RETRY_PAUSE_CAP))
        except (ModelNoAnswer, ModelRejected) as exc:
            raise RunStopped(exc.reason) from None
    return failure


def statements_of(
    items: tuple[Item, ...], checked: CheckedReport
) -> list[dict[str, Any]]:
    """A report's statements as a draft keeps them: each with its kind, its
    text, its figures as name, text and value, and its bills as vendor,
    invoice number, invoice date and amount."""
    return [
        {
            "kind": item.kind,
            "text": text,
            "figures": [figure.as_json() for figure in item.figures],
            "bills": [
                {
                    "vendor": bill.vendor,
                    "invoice_number": bill.invoice_number,
                    "invoice_date": bill.invoice_date,
                    "amount": bill.amount,
                }
                for bill in item.bills
            ],
        }
        for item, text in zip(items, checked.texts, strict=True)
    ]


# --- The run -------------------------------------------------------------------------


def _agent(company_id: UUID) -> Agent:
    """The company's agent named "Board report agent", created as the
    system actor if there is none. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is not None:
        return agent
    outcome = execute(
        "create_agent",
        {"name": AGENT_NAME},
        "report-agent:create_agent",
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


def stop_if_auto() -> None:
    """Stop the run if the level of `make_board_packet` for agents is
    `auto`, for the company or for any association: this agent only
    proposes. The company must be set."""
    if AutonomySetting.objects.filter(command_name=MAKE_COMMAND, level="auto").exists():
        raise RunStopped(
            f"the level of {MAKE_COMMAND} is auto, for the company or for an "
            "association; the board report agent only proposes, so nothing "
            "is drafted"
        )


def _has_draft(association_id: UUID, period_id: UUID) -> bool:
    return BoardReportDraft.objects.filter(
        association_id=association_id, period_id=period_id
    ).exists()


def _has_packet(association_id: UUID, period_id: UUID) -> bool:
    return BoardPacket.objects.filter(
        association_id=association_id, period_id=period_id
    ).exists()


def why_not(association_id: UUID, period: Period) -> tuple[str, str] | None:
    """Why a closed month is not drafted, as a state and a reason, in the
    order they are looked at: it has a draft; it has a packet; the level of
    `make_board_packet` there is `off`, or `auto`. None for a month to
    draft. The company must be set."""
    if _has_draft(association_id, period.id):
        return SKIPPED, HAS_DRAFT
    if _has_packet(association_id, period.id):
        return SKIPPED, HAS_PACKET
    level = autonomy_level(association_id, MAKE_COMMAND)
    if level == "off":
        return WAITING, LEVEL_OFF
    if level == "auto":
        return WAITING, LEVEL_AUTO
    return None


def draft_reports(
    company_id: UUID,
    months: Iterable[tuple[UUID, str]],
    model: ReportModel,
    *,
    purpose_of: Callable[[UUID, str], dict[str, str]] | None = None,
    on_drafted: Callable[[Drafted], None] | None = None,
    pause: Callable[[float], None] | None = None,
    prompt: ReportPrompt = CURRENT_REPORT_PROMPT,
) -> list[Drafted]:
    """Draft exactly the months given, each an association's id and a month
    written YYYY-MM, one model call at a time, and return what became of
    each. `on_drafted` is called as each month is done. `pause` waits
    between two attempts of one call; left out, it sleeps.

    Raises RunStopped, or the spend guard's own error, when the run cannot
    go on; the months not yet reached get no draft.
    """
    wait = wait_between_attempts if pause is None else pause
    done = []
    for association_id, month in months:
        drafted = _draft_one(
            company_id, association_id, month, model, purpose_of, wait, prompt
        )
        done.append(drafted)
        if on_drafted is not None:
            on_drafted(drafted)
    return done


def _draft_one(
    company_id: UUID,
    association_id: UUID,
    month: str,
    model: ReportModel,
    purpose_of: Callable[[UUID, str], dict[str, str]] | None,
    pause: Callable[[float], None],
    prompt: ReportPrompt,
) -> Drafted:
    # The reading: one transaction with the company set.
    with transaction.atomic():
        set_company(company_id)
        association = Association.objects.filter(pk=association_id).first()
        if association is None:
            raise RunStopped(f"{association_id} is not an association of this company")
        name = association.name
        period = Period.objects.filter(
            association_id=association_id, first_day=first_day_of(month)
        ).first()
        if period is None:
            return Drafted(
                association_id, month, OPEN, name, why="its ledger has no such month"
            )
        if period.status != "closed":
            return Drafted(
                association_id, month, OPEN, name, why="the month is not closed"
            )
        refused = why_not(association_id, period)
        if refused is not None:
            return Drafted(association_id, month, refused[0], name, why=refused[1])
        try:
            sheet = report_sheet(association_id, period)
        except PacketContentError as exc:
            # A month no packet could be made of: nothing to draft from.
            return Drafted(
                association_id, month, WAITING, name, why=f"{NO_SHEET} ({exc})"
            )
        # Only now, so that a month that is passed over executes nothing.
        agent = _agent(company_id)
        items = report_plan(sheet)
        purpose = (
            {"association": str(association_id), "month": month}
            if purpose_of is None
            else purpose_of(association_id, month)
        )
        request = build_request(name, month, items, purpose, prompt)

    # The call. No transaction of this function is open.
    reply = ask(model, request, pause)
    if isinstance(reply, str):
        return Drafted(association_id, month, LEFT, name, why=reply)

    # What can be checked with no database.
    checked = check_reply(reply, items)

    # Everything that is written, in one transaction, inside the fence.
    try:
        with transaction.atomic():
            set_company(company_id)
            return _write(
                company_id, association, agent, period, sheet, items, reply, checked
            )
    except _LeftAlone as left:
        return Drafted(association_id, month, SKIPPED, name, why=left.why)


class _LeftAlone(Exception):
    """Raised inside the writing transaction to roll it back: the month has
    a draft or a packet by now."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


def _write(
    company_id: UUID,
    association: Association,
    agent: Agent,
    period: Period,
    sheet: Sheet,
    items: tuple[Item, ...],
    reply: ReportReply,
    checked: CheckedReport | NeedsPerson,
) -> Drafted:
    """Propose the packet as the agent, if there is a report, and log what
    became of the month as the system actor. The company must be set,
    inside the transaction that both belong to: a draft that cannot be
    logged leaves no proposal behind."""
    association_id, month = association.id, month_label(period)
    # Whoever makes a packet takes this lock first, and so does another run
    # of this runner: a packet or a draft that is under way is waited for
    # and then seen.
    Association.objects.select_for_update(no_key=True).get(pk=association_id)
    if _has_draft(association_id, period.id):
        raise _LeftAlone(HAS_DRAFT)
    if _has_packet(association_id, period.id):
        raise _LeftAlone(HAS_PACKET)

    payload: dict[str, Any] = {
        "association_id": str(association_id),
        "period": month,
        "figures_sha256": sheet.figures_sha256,
        "model": reply.model,
        "prompt_version": reply.prompt_version,
        "input_tokens": reply.input_tokens,
        "output_tokens": reply.output_tokens,
        "cache_read_tokens": reply.cache_read_tokens,
        "cache_write_tokens": reply.cache_write_tokens,
    }
    proposal_id: str | None = None
    if isinstance(checked, CheckedReport):
        proposal_id = _propose(association, agent, month, checked.note)
        payload |= {
            "outcome": "drafted",
            "proposal_id": proposal_id,
            "note": checked.note,
            "statements": statements_of(items, checked),
        }
    else:
        payload |= {
            "outcome": "needs_person",
            "disposition": checked.disposition,
            "reason": checked.reason,
            "statements": [],
        }
    logged = execute(
        LOG_COMMAND,
        payload,
        f"report-agent:log:{association_id}:{month}",
        system_actor(company_id),
    )
    if logged.outcome != "executed" or logged.result is None:
        if logged.error_code in ALREADY_DRAFTED_CODES:
            # Another run drafted the month meanwhile. Nothing of this one
            # is kept, its proposal included.
            raise _LeftAlone(HAS_DRAFT)
        raise RunStopped(
            f"{LOG_COMMAND}: {association.name} {month} {_ended(logged)}; "
            "nothing of the month is kept"
        )
    return Drafted(
        association_id=association_id,
        month=month,
        state=DRAFTED,
        association_name=association.name,
        draft_id=UUID(logged.result["draft_id"]),
        outcome=payload["outcome"],
        disposition=payload.get("disposition"),
        proposal_id=None if proposal_id is None else UUID(proposal_id),
        reason=payload.get("reason"),
        reply=reply,
    )


def _propose(association: Association, agent: Agent, month: str, note: str) -> str:
    """Call `make_board_packet` as the agent, with the report as the note,
    and return the proposal's id. The company must be set. The agent only
    proposes: a call that ends any other way, because the level was changed
    while the model was being called, stops the run, and raising here rolls
    the whole transaction back, a packet the call made included."""
    outcome = execute(
        MAKE_COMMAND,
        {"association_id": str(association.id), "period": month, "note": note},
        f"report-agent:{association.id}:{month}",
        Actor.for_agent(agent),
    )
    if outcome.outcome == "proposed" and outcome.result is not None:
        proposal_id: str = outcome.result["proposal_id"]
        return proposal_id
    raise RunStopped(
        f"{MAKE_COMMAND} for {association.name} {month} ended "
        f"{_ended(outcome)} for the agent, which only proposes; nothing of "
        "the month is kept"
    )


# --- For the commands ----------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    """An association with a ledger, as `draft_board_reports` looks at it:
    the month it would be drafted for, or why it waits."""

    association_id: UUID
    association_name: str
    # Written YYYY-MM; None when the association has no closed month.
    month: str | None
    # Why it waits; None for a month to draft.
    why: str | None = None


def latest_closed_month(association_id: UUID) -> Period | None:
    """The association's latest closed month, or None when it has none.
    The company must be set."""
    return (
        Period.objects.filter(association_id=association_id, status="closed")
        .order_by("-first_day")
        .first()
    )


def months_to_draft(
    company_id: UUID, limit: int | None = None
) -> tuple[list[Candidate], list[Candidate]]:
    """What a run would draft, and what waits. For each association of the
    company with a ledger, by name by code point and then by id: its latest
    closed month, when that month has no packet and no draft. An
    association with no closed month, or where the level of
    `make_board_packet` is `off`, waits. The limit counts only the months
    to draft, so that an association that waits never keeps a later one
    from being drafted. Stops the run when the level is `auto` anywhere."""
    with transaction.atomic():
        set_company(company_id)
        stop_if_auto()
        associations = sorted(
            Association.objects.filter(
                Exists(Fund.objects.filter(association_id=OuterRef("pk")))
            ).values_list("id", "name"),
            key=lambda row: (row[1], str(row[0])),
        )
        ready: list[Candidate] = []
        waiting: list[Candidate] = []
        for association_id, name in associations:
            if limit is not None and len(ready) >= limit:
                break
            period = latest_closed_month(association_id)
            if period is None:
                waiting.append(Candidate(association_id, name, None, NO_CLOSED_MONTH))
                continue
            month = month_label(period)
            refused = why_not(association_id, period)
            if refused is None:
                ready.append(Candidate(association_id, name, month))
            elif refused[0] == WAITING:
                waiting.append(Candidate(association_id, name, month, refused[1]))
        return ready, waiting


def company_of_world(folder: Path) -> tuple[UUID, dict[str, str]]:
    """The company a loaded world's folder names in its id-map.json, and
    the ids of its associations by their keys. Raises RunStopped when the
    folder holds no such file."""
    try:
        id_map = read_id_map(folder)
    except LoadError as exc:
        raise RunStopped(exc.reason) from exc
    if id_map is None:
        raise RunStopped(f"{folder} holds no {ID_MAP_FILE}; run load_world first")
    return UUID(id_map["company"]), dict(id_map.get("associations", {}))
