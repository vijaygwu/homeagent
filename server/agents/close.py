"""The close agent's runner: for an association's earliest open month it
works out the steps that close it and proposes each one through the action
layer (docs/specs/m4-5-1-close-desk.md). It is code and calls no model.

Code works the steps out, the agent proposes them, a person approves, and
each command of the ledger still decides for itself. The agent closes
nothing: it calls the ledger's own commands, `match_bank_statement`,
`record_bank_item`, `reconcile_bank_account` and `close_period`, and each
call must end `proposed`. A call that ends any other way, because a level
was changed meanwhile, rolls the month's transaction back with whatever
that call carried out, and the run stops. Nothing here runs one of the four
as the system actor.

One association is one transaction. It locks the association first, as
every command that matches does, so two runs take turns and the second
finds what the first left. Then, the first of these:

1. one of the four commands is at `off` there: the association waits;
2. the month waits, by its sheet: it has not ended, a statement is not in,
   or there is no open month;
3. the month has an open preparation, one with a step whose proposal is
   pending: it is left as it is, also when it is out of date, since the
   agent cannot reject;
4. a person is needed: the month is logged with that reason, unless its
   latest preparation says the same;
5. the month is ready: each step is proposed as the agent "Close agent"
   and the preparation is logged as the system actor.

Only the fourth and the fifth write anything.

`prepare_closes(company_id)` takes every association of a company with a
ledger, by name and then id, and stops before anything is written when one
of the three commands an agent could carry out is at `auto` anywhere.
`manage.py prepare_closes` runs it; `manage.py seed_close_desk` prepares
one named month by the same code, for the merge check and the demo.
Nothing is stored about work to do: a person, a script or the worker
(`server/agents/work.py`) runs them.

This module joins the files that may build the system actor: the system
records what the agent did, through `log_close_preparation`, which no
agent and no staff member may call, and creates the agent.
"""

import datetime
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef

from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level, execute
from actions.models import Agent, AutonomySetting
from agents.close_sheet import (
    CLOSE_COMMAND,
    MATCH_COMMAND,
    NEEDS_PERSON,
    NO_OPEN_MONTH,
    NO_STATEMENT,
    NOT_ENDED,
    RECONCILE_COMMAND,
    STEP_COMMANDS,
    WAITS,
    Sheet,
    close_sheet,
    close_steps,
)
from agents.commands.log_close_preparation import has_open_preparation
from agents.invoice import RunStopped
from agents.models import ClosePreparation
from ledger.commands.approve_vendor_bill import database_date
from ledger.commands.close_period import first_day_of
from ledger.models import Fund, Period
from tenancy.context import set_company
from tenancy.models import Association

AGENT_NAME = "Close agent"
LOG_COMMAND = "log_close_preparation"
# The three commands an agent's call would carry out at the level `auto`.
# `record_bank_item` is not among them: no agent may carry it out, `auto`
# cannot be set for it, and a stored `auto` is read as `suggest`.
CARRIED_OUT_AT_AUTO = (MATCH_COMMAND, RECONCILE_COMMAND, CLOSE_COMMAND)

# What became of an association the runner looked at. `prepared`: its
# month's steps were proposed and the preparation logged. `needs_person`:
# the month was logged as needing a person. `passed`: nothing was written,
# and `why` says why.
PREPARED = "prepared"
LOGGED_NEEDS_PERSON = "needs_person"
PASSED = "passed"

# Why a month waits, by its sheet.
WAIT_TEXT = {
    NO_OPEN_MONTH: "it has no open month",
    NOT_ENDED: "the month has not ended",
    NO_STATEMENT: "a bank statement of the month is not in",
}


def system_actor(company_id: UUID) -> Actor:
    """The system actor for a company: what logs a preparation and creates
    the agent."""
    return Actor.system(company_id)


@dataclass(frozen=True)
class Prepared:
    """What became of one association the runner looked at."""

    association_id: UUID
    association_name: str
    # The association's earliest open month, written YYYY-MM; None when it
    # was not read, or there is none.
    month: str | None
    state: str
    # Why nothing was written, for a month that was passed over.
    why: str | None = None
    # The preparation that was logged, its number, and for a month that
    # needs a person the reason.
    preparation_id: UUID | None = None
    number: int | None = None
    reason: str | None = None
    # How many steps were proposed.
    steps: int = 0


def prepared_line(prepared: Prepared, name: str | None = None) -> str:
    """One association of a run, as a command prints it, under the
    association's own name and its month unless another name is given."""
    if name is None:
        month = "" if prepared.month is None else f" {prepared.month}"
        name = f"{prepared.association_name}{month}"
    if prepared.state == PREPARED:
        return (
            f"{name}: prepared as number {prepared.number}, "
            f"{prepared.steps} steps proposed"
        )
    if prepared.state == LOGGED_NEEDS_PERSON:
        return (
            f"{name}: needs a person ({prepared.reason}), logged as number "
            f"{prepared.number}"
        )
    return f"{name}: not prepared: {prepared.why}"


def _ended(outcome: CommandOutcome) -> str:
    """How a call ended, as a reason: the outcome, and its error code when
    that says more."""
    code = outcome.error_code
    if code is None or code == outcome.outcome:
        return outcome.outcome
    return f"{outcome.outcome} ({code})"


def _agent(company_id: UUID) -> Agent:
    """The company's agent named "Close agent", created as the system actor
    if there is none. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is not None:
        return agent
    outcome = execute(
        "create_agent",
        {"name": AGENT_NAME},
        "close-agent:create_agent",
        system_actor(company_id),
    )
    if outcome.outcome != "executed" or outcome.result is None:
        raise RunStopped(f"create_agent: {AGENT_NAME} {_ended(outcome)}")
    return Agent.objects.get(pk=outcome.result["agent_id"])


def command_at_auto() -> str | None:
    """One of the three commands whose level for agents is `auto`, for the
    company or for any association, or None. The company must be set."""
    command: str | None = (
        AutonomySetting.objects.filter(
            command_name__in=CARRIED_OUT_AT_AUTO, level="auto"
        )
        .order_by("command_name")
        .values_list("command_name", flat=True)
        .first()
    )
    return command


def auto_text(command: str) -> str:
    """Why nothing is prepared while a command is at `auto`."""
    return (
        f"the level of {command} is auto, for the company or for an "
        "association; the close agent only proposes, so nothing is prepared"
    )


def command_switched_off(association_id: UUID) -> str | None:
    """One of the four commands that is at `off` for an association, by
    its own row or the company's, or None. The company must be set."""
    for command in STEP_COMMANDS:
        if autonomy_level(association_id, command) == "off":
            return command
    return None


def month_exists(company_id: UUID, association_id: UUID, month: str) -> bool:
    """Whether an association's ledger has a month, written YYYY-MM."""
    with transaction.atomic():
        set_company(company_id)
        return Period.objects.filter(
            association_id=association_id, first_day=first_day_of(month)
        ).exists()


def prepare_month(
    company_id: UUID,
    association_id: UUID,
    *,
    only_month: str | None = None,
    stop_at_auto: bool = True,
    today: datetime.date | None = None,
) -> Prepared:
    """Prepare the earliest open month of one association, in one
    transaction, and return what became of it.

    `only_month` names the month that is meant, written YYYY-MM: when the
    earliest open month is another, nothing is written. Where one of the
    three commands is at `auto` anywhere, the run stops, or with
    `stop_at_auto` false nothing is written and the reason is returned.
    `today` is the day the month must have ended before; left out, it is
    the database's date.

    Raises RunStopped when a call as the agent ends anything but
    `proposed`, or the log is refused. The transaction is then rolled back
    with everything of the month, whatever a call carried out included.
    """
    with transaction.atomic():
        set_company(company_id)
        # The lock of every command that matches, and of another run of
        # this runner: what is under way is waited for and then seen.
        association = (
            Association.objects.select_for_update(no_key=True)
            .filter(pk=association_id)
            .first()
        )
        if association is None:
            raise RunStopped(f"{association_id} is not an association of this company")
        name = association.name

        def passed(why: str, month: str | None = None) -> Prepared:
            return Prepared(association_id, name, month, PASSED, why=why)

        auto = command_at_auto()
        if auto is not None:
            if stop_at_auto:
                raise RunStopped(auto_text(auto))
            return passed(auto_text(auto))

        # 1. Switched off for one of the four: the association waits, and
        # nothing is written, also where its month needs a person.
        off = command_switched_off(association_id)
        if off is not None:
            return passed(f"agents are switched off for {off} there")

        sheet = close_sheet(association_id, database_date() if today is None else today)
        month = sheet.month
        if only_month is not None and month != only_month:
            return passed(f"{only_month} is not its earliest open month", month)

        # 2. The month waits. A sheet with no month has no open month.
        period = sheet.period
        if period is None or month is None or sheet.readiness in WAITS:
            return passed(
                WAIT_TEXT.get(sheet.readiness, WAIT_TEXT[NO_OPEN_MONTH]), month
            )

        # 3. An open preparation is left as it is.
        if has_open_preparation(association_id, period.id):
            return passed("it has a preparation whose steps wait for a person", month)

        latest = (
            ClosePreparation.objects.filter(
                association_id=association_id, period_id=period.id
            )
            .order_by("-number")
            .first()
        )
        number = 1 if latest is None else latest.number + 1

        # 4. A person is needed: logged once for a reason.
        if sheet.readiness in NEEDS_PERSON:
            if (
                latest is not None
                and latest.outcome == "needs_person"
                and latest.reason == sheet.readiness
            ):
                return passed(
                    f"it needs a person ({sheet.readiness}), as preparation "
                    f"{latest.number} says",
                    month,
                )
            preparation_id = _log(
                company_id,
                name,
                month,
                {
                    "association_id": str(association_id),
                    "period": month,
                    "number": number,
                    "outcome": "needs_person",
                    "reason": sheet.readiness,
                    "steps": [],
                },
            )
            return Prepared(
                association_id,
                name,
                month,
                LOGGED_NEEDS_PERSON,
                preparation_id=preparation_id,
                number=number,
                reason=sheet.readiness,
            )

        # 5. Ready: each step is proposed, and the preparation logged.
        steps = _propose(company_id, association, sheet, month, number)
        preparation_id = _log(
            company_id,
            name,
            month,
            {
                "association_id": str(association_id),
                "period": month,
                "number": number,
                "outcome": "prepared",
                "steps": steps,
                "sheet": sheet.hashed,
                "figures_sha256": sheet.figures_sha256,
            },
        )
        return Prepared(
            association_id,
            name,
            month,
            PREPARED,
            preparation_id=preparation_id,
            number=number,
            steps=len(steps),
        )


def _propose(
    company_id: UUID, association: Association, sheet: Sheet, month: str, number: int
) -> list[dict[str, str]]:
    """Call each step's command as the agent, in order, and return the
    steps as the log keeps them: the command and the proposal of it. The
    company must be set. The agent only proposes: a call that ends any
    other way stops the run, and raising here rolls the month's whole
    transaction back, whatever the call carried out included."""
    # Only now, so that an association that is passed over executes
    # nothing, not even `create_agent`.
    actor = Actor.for_agent(_agent(company_id))
    proposed: list[dict[str, str]] = []
    for step_number, step in enumerate(close_steps(sheet), start=1):
        outcome = execute(
            step.command,
            step.payload,
            f"close-agent:{association.id}:{month}:{number}:{step_number}",
            actor,
        )
        if outcome.outcome != "proposed" or outcome.result is None:
            raise RunStopped(
                f"{step.command} for {association.name} {month} ended "
                f"{_ended(outcome)} for the agent, which only proposes; "
                "nothing of the month is kept"
            )
        proposed.append(
            {"command": step.command, "proposal_id": outcome.result["proposal_id"]}
        )
    return proposed


def _log(company_id: UUID, name: str, month: str, payload: dict[str, object]) -> UUID:
    """Log a preparation as the system actor and return its id. The company
    must be set."""
    logged = execute(
        LOG_COMMAND,
        payload,
        f"close-agent:log:{payload['association_id']}:{month}:{payload['number']}",
        system_actor(company_id),
    )
    if logged.outcome != "executed" or logged.result is None:
        raise RunStopped(
            f"{LOG_COMMAND}: {name} {month} {_ended(logged)}; nothing of the "
            "month is kept"
        )
    return UUID(logged.result["preparation_id"])


def associations_with_a_ledger(company_id: UUID) -> list[tuple[UUID, str]]:
    """The associations of a company that have a ledger, by name by code
    point and then by id. Stops the run when one of the three commands is
    at `auto` anywhere."""
    with transaction.atomic():
        set_company(company_id)
        auto = command_at_auto()
        if auto is not None:
            raise RunStopped(auto_text(auto))
        return sorted(
            Association.objects.filter(
                Exists(Fund.objects.filter(association_id=OuterRef("pk")))
            ).values_list("id", "name"),
            key=lambda row: (row[1], str(row[0])),
        )


def prepare_closes(
    company_id: UUID,
    limit: int | None = None,
    *,
    on_done: Callable[[Prepared], None] | None = None,
    today: datetime.date | None = None,
) -> list[Prepared]:
    """Prepare the earliest open month of each association of a company
    with a ledger, by name and then id, and return what became of each one
    looked at. `limit` counts only the months prepared, so that an
    association that waits, or whose month needs a person, never keeps a
    later one from being prepared. `on_done` is called as each association
    is done.

    Raises RunStopped when the run cannot go on: one of the three commands
    is at `auto` anywhere, before anything is written; or a call ended
    anything but `proposed`, with nothing of that month kept. The
    associations not yet reached are not looked at.
    """
    done: list[Prepared] = []
    prepared = 0
    for association_id, _ in associations_with_a_ledger(company_id):
        if limit is not None and prepared >= limit:
            break
        result = prepare_month(company_id, association_id, today=today)
        done.append(result)
        if result.state == PREPARED:
            prepared += 1
        if on_done is not None:
            on_done(result)
    return done
