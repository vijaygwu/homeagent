"""A violation followed from its notice to its closing: what a look gives,
what is proposed and when a look is made
(docs/specs/s3-a-violation-followed.md, "The look", "The proposing" and
"When a look is made").

A violation that has a notice and is not closed is followed. `look` gives
one code for it on a day, the first that holds of ten, from the product's
tables alone: it writes nothing. Where the condition was recorded again on
a round walked after the latest notice's day to put it right, and nothing
else comes first, `propose_notice` proposes the next notice as the
Inspection agent, through the action layer, for a person to read and to
approve or reject. A notice is never made for an agent: where a call of
`make_violation_notice` ends `executed` all the same, the proposing raises
and its transaction is rolled back. Nothing is proposed twice for the same
findings: the key of a proposed notice names the violation and the last of
its findings to be recorded, and a look says `proposed_before` once a
result is stored under it.

This module reads no clock: the day and the moment are handed in. It
imports nothing of Temporal. `agents/violation_course.py` holds the
workflow that looks and waits, and `agents/follow_temporal.py` the two
activities that call `look` and `propose_notice` with the worker's day of
UTC, and the worker that starts a course for each violation `to_follow`
gives.
"""

import datetime
import math
from dataclasses import dataclass
from uuid import UUID

from django.db import transaction

from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level, execute
from actions.models import Agent, CommandResult
from agents.inspection import AGENT_NAME
from inspections import rules
from inspections.models import (
    InspectionFinding,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.status import CLOSING_COMMAND, NOTICE_COMMAND, waiting_proposals
from ledger.owner import lock_unit
from tenancy.context import set_company

# --- The codes --------------------------------------------------------------------

NOT_FOUND = "not_found"
CLOSED = "closed"
NO_NOTICE = "no_notice"
BEFORE_DAY = "before_day"
CLOSING_WAITS = "closing_waits"
NOTICE_WAITS = "notice_waits"
LATER_ROUND = "later_round"
NOT_SEEN_SINCE = "not_seen_since"
PROPOSED_BEFORE = "proposed_before"
SEEN_AGAIN = "seen_again"
# The ten codes of a look, in the order in which the first that holds is
# given.
LOOK_CODES: tuple[str, ...] = (
    NOT_FOUND,
    CLOSED,
    NO_NOTICE,
    BEFORE_DAY,
    CLOSING_WAITS,
    NOTICE_WAITS,
    LATER_ROUND,
    NOT_SEEN_SINCE,
    PROPOSED_BEFORE,
    SEEN_AGAIN,
)
# The three that end a course: nothing is left to follow.
ENDS: tuple[str, ...] = (NOT_FOUND, CLOSED, NO_NOTICE)

LEVEL_OFF = "level_off"
NO_AGENT = "no_agent"
STOPPED = "stopped"
PROPOSED = "proposed"
# The proposing was not asked, since a notice carries the day it was
# proposed and the hour is one at which that day is another day somewhere
# in the fifty states: the activity's own code.
NOT_NOW = "not_now"
# A look or a proposing whose function failed, or returned what is no
# code: the activity's own code, and the workflow's for an activity that
# failed.
LOST = "lost"
# The codes a proposing can end with: those of a look that is not
# `seen_again`, asked again under the home's lock, and its own.
PROPOSING_CODES: tuple[str, ...] = (
    *(code for code in LOOK_CODES if code != SEEN_AGAIN),
    LEVEL_OFF,
    NO_AGENT,
    STOPPED,
    PROPOSED,
)

# --- When a look is made ----------------------------------------------------------

# The longest wait between two looks, in seconds: seven days. A course
# whose notice's day is far off so looks once a week, and learns of a
# later notice or a closing within one.
LONGEST_WAIT = 604_800
# A look is made at 15:00 UTC, an hour at which the day of UTC is the day
# in each of the fifty states.
LOOK_HOUR = 15
# A notice carries the day it was proposed, so none is proposed before
# 10:00 UTC, when the day of UTC is still tomorrow in some of them.
FIRST_HOUR_TO_PROPOSE = 10

_A_DAY = datetime.timedelta(days=1)


def seconds_to_wait(
    code: str,
    cure_by: datetime.date | None,
    now: datetime.datetime,
    look_every: int | None,
) -> int:
    """How long a course waits after a look, a whole number of seconds
    from 1 to `LONGEST_WAIT`.

    A look moment is 15:00 UTC of a day. After `before_day` the wait is to
    the first look moment that is after `now` and on a day after
    `cure_by`, the latest notice's day to put it right; after every other
    code that waits, to the first look moment after `now`; each rounded
    up and cut to `LONGEST_WAIT`. Where `look_every` is given, for a
    demonstration and for the gate, every wait is that number. For a code
    that ends a course it is 1, which nothing waits."""
    if code in ENDS:
        return 1
    if look_every is not None:
        return max(1, min(look_every, LONGEST_WAIT))
    now = now.astimezone(datetime.UTC)
    day = now.date()
    if code == BEFORE_DAY and cure_by is not None and cure_by >= day:
        if (cure_by - day).days >= LONGEST_WAIT // 86_400:
            # The day after it is more than the longest wait away.
            return LONGEST_WAIT
        day = cure_by + _A_DAY
    moment = datetime.datetime.combine(
        day, datetime.time(LOOK_HOUR), tzinfo=datetime.UTC
    )
    if moment <= now:
        moment += _A_DAY
    seconds = math.ceil((moment - now).total_seconds())
    return max(1, min(seconds, LONGEST_WAIT))


def may_propose(now: datetime.datetime, look_every: int | None) -> bool:
    """Whether a notice may be proposed at a moment: from 10:00 to 24:00
    UTC, and at every hour where `look_every` is given."""
    if look_every is not None:
        return True
    return now.astimezone(datetime.UTC).hour >= FIRST_HOUR_TO_PROPOSE


# --- Which violations are followed ------------------------------------------------


def to_follow(company_id: UUID) -> list[UUID]:
    """The ids of the company's violations that have a notice and no
    closing, in the order of their ids, read in a transaction of its own
    with the company set."""
    with transaction.atomic():
        set_company(company_id)
        closed = ViolationClosing.objects.values("violation_id")
        noticed = ViolationNotice.objects.values("violation_id")
        return list(
            Violation.objects.filter(pk__in=noticed)
            .exclude(pk__in=closed)
            .order_by("id")
            .values_list("id", flat=True)
        )


# --- The look ---------------------------------------------------------------------


def id_of(handed: object) -> UUID | None:
    """The id that what a course was handed is the text of, or None where
    it is no text of an id: an id is written in thirty-two small
    hexadecimal digits in five groups, as the database writes one, and
    nothing else is taken for one."""
    if not isinstance(handed, str):
        return None
    try:
        found = UUID(handed)
    except ValueError:
        return None
    return found if str(found) == handed else None


@dataclass(frozen=True)
class Look:
    """What a look gives: one code of `LOOK_CODES` and, with `before_day`
    alone, the latest notice's day to put it right by."""

    code: str
    cure_by: datetime.date | None = None


def notice_key(violation_id: UUID) -> str:
    """The key of a proposed notice for a violation as it stands: it
    names the violation and the finding with the greatest id among the
    violation's findings, which is the last to be recorded. The one place
    that gives it, for the look and for the proposing. The company must
    be set."""
    last = (
        InspectionFinding.objects.filter(violation_id=violation_id)
        .order_by("-id")
        .values_list("id", flat=True)
        .first()
    )
    return f"inspection-agent:notice:{violation_id}:{last}"


def _latest_notice(violation_id: UUID) -> ViolationNotice | None:
    """A violation's notice with the greatest number, or None."""
    return (
        ViolationNotice.objects.filter(violation_id=violation_id)
        .order_by("-number")
        .first()
    )


def _look_at(violation: Violation, today: datetime.date) -> Look:
    """The look at a violation the company holds: the first that holds,
    in the table's order. The company must be set."""
    if rules.closing_of(violation.id) is not None:
        return Look(CLOSED)
    latest = _latest_notice(violation.id)
    if latest is None:
        return Look(NO_NOTICE)
    if today <= latest.cure_by:
        return Look(BEFORE_DAY, latest.cure_by)
    if waiting_proposals(CLOSING_COMMAND, violation_id=violation.id):
        return Look(CLOSING_WAITS)
    if waiting_proposals(NOTICE_COMMAND, violation_id=violation.id):
        return Look(NOTICE_WAITS)
    # The day of the round of the violation's last sighting.
    last_seen = rules.sightings_of(violation.id)[-1].photograph.round.walked_on
    if rules.latest_later_round(violation, last_seen):
        # A later round holds the home, and what it shows comes first: a
        # closing or a finding.
        return Look(LATER_ROUND)
    if last_seen <= latest.cure_by:
        return Look(NOT_SEEN_SINCE)
    # Whatever the command of the stored call: a key is a text a caller
    # chooses, and a call a person sent under it must not be met by
    # `execute` at every look.
    if CommandResult.objects.filter(idempotency_key=notice_key(violation.id)).exists():
        return Look(PROPOSED_BEFORE)
    return Look(SEEN_AGAIN)


def look(company_id: UUID, violation_id: object, today: datetime.date) -> Look:
    """One code for a violation on a day, and with `before_day` the day
    to put right by. `violation_id` is whatever a course was handed, and
    `today` the day the look is made on. It runs in a transaction of its
    own with the company set, reads, and writes nothing.

    The first that holds, in this order: `not_found`, where what was
    handed is no text of an id or the company has no violation of that
    id; `closed`; `no_notice`; `before_day`, where `today` is not after
    the day to put right by of the notice with the greatest number;
    `closing_waits`; `notice_waits`; `later_round`, where a round walked
    after the last sighting's holds a photograph of the home;
    `not_seen_since`, where the last sighting's round was not walked
    after that day; `proposed_before`, where a result is stored under the
    key of a proposed notice for the violation as it stands; and
    `seen_again`. The first three end a course."""
    with transaction.atomic():
        set_company(company_id)
        found = id_of(violation_id)
        violation = (
            None if found is None else Violation.objects.filter(pk=found).first()
        )
        if violation is None:
            return Look(NOT_FOUND)
        return _look_at(violation, today)


# --- The proposing ----------------------------------------------------------------


@dataclass(frozen=True)
class Proposing:
    """What a proposing came to: one code of `PROPOSING_CODES` and, where
    there is something to say, one line for the worker to print."""

    code: str
    line: str | None = None


class NoticeCarriedOut(Exception):
    """A call of `make_violation_notice` ended `executed` for the agent,
    which may only propose. Raising it rolls the proposing's transaction
    back, the notice with it."""


def _ended(outcome: CommandOutcome) -> str:
    """How a call ended, for a line: the outcome, and its error's code
    where that says more."""
    code = outcome.error_code
    if code is None or code == outcome.outcome:
        return outcome.outcome
    return f"{outcome.outcome} ({code})"


def propose_notice(
    company_id: UUID, violation_id: object, today: datetime.date
) -> Proposing:
    """Propose the next notice of one violation, as the Inspection agent,
    or say why not: a code and, where there is one, a line for the worker
    to print. One transaction with the company set.

    The home's lock is taken before anything else of the violation is
    read, and the look is asked again under it: where its code is not
    `seen_again`, that code is given and nothing is proposed. Then, the
    first that holds: `level_off`, where `make_violation_notice` is at
    `off` for the association, and `execute` is not called, so that no
    audit entry is written each day; `no_agent`, where the company has no
    active agent of the Inspection agent's name, and none is made here;
    `stopped`, where `notice_or_refusal` gives a code for the two days.
    Otherwise the notice is proposed, dated `today`, to put right by
    `today` plus the days the latest notice gave, with the digest of the
    letter as it would be made now: `proposed`, or `proposed_before`
    where the call was a replay, or `stopped` with the outcome's own code.

    Raises `NoticeCarriedOut` where the call ended `executed`."""
    with transaction.atomic():
        set_company(company_id)
        found = id_of(violation_id)
        if found is None:
            return Proposing(NOT_FOUND)
        # The violation's home, and nothing else of it yet.
        unit_id = (
            Violation.objects.filter(pk=found).values_list("unit_id", flat=True).first()
        )
        if unit_id is None:
            return Proposing(NOT_FOUND)
        lock_unit(unit_id)
        violation = Violation.objects.get(pk=found)
        looked = _look_at(violation, today)
        if looked.code != SEEN_AGAIN:
            return Proposing(looked.code)
        if autonomy_level(violation.association_id, NOTICE_COMMAND) == "off":
            return Proposing(LEVEL_OFF)
        agent = Agent.objects.filter(name=AGENT_NAME, is_active=True).first()
        if agent is None:
            return Proposing(NO_AGENT)
        latest = _latest_notice(violation.id)
        if latest is None:
            # The look said `seen_again`, which a violation with no notice
            # is never given.
            raise RuntimeError("a violation that was seen again has a notice")
        notice_date = today
        cure_by = today + (latest.cure_by - latest.notice_date)
        # One asking: the draft, or the code of what stops the notice.
        draft = rules.notice_or_refusal(violation, notice_date, cure_by)
        if isinstance(draft, str):
            return Proposing(STOPPED, f"notice not proposed: {draft}")
        outcome = execute(
            NOTICE_COMMAND,
            {
                "violation_id": str(violation.id),
                "notice_date": notice_date.isoformat(),
                "cure_by": cure_by.isoformat(),
                "letter_sha256": draft.letter_sha256,
            },
            notice_key(violation.id),
            Actor.for_agent(agent),
        )
        if outcome.outcome == "executed":
            raise NoticeCarriedOut(
                f"{NOTICE_COMMAND} was carried out for violation {violation.id}: "
                "the Inspection agent may only propose; the notice was not made"
            )
        if outcome.outcome != "proposed" or outcome.result is None:
            return Proposing(STOPPED, f"notice not proposed: {_ended(outcome)}")
        if outcome.replayed:
            return Proposing(PROPOSED_BEFORE)
        return Proposing(
            PROPOSED,
            f"notice {draft.number} proposed for {notice_date.isoformat()}, "
            f"to put right by {cure_by.isoformat()}, "
            f"proposal {outcome.result['proposal_id']}",
        )
