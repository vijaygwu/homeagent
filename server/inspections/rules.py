"""What stops a finding, a notice and a closing: one function each,
written here once (docs/specs/m4-7-1-inspections.md, "Commands").

`why_no_finding` and `why_not_to_close` each give the code of the first
thing that stops the command, in the order the spec gives, or None, and
`notice_or_refusal` gives that code for a notice or, where nothing stops
it, the notice's draft: one answer, which a caller asks once and acts on.
The three handlers ask them, under the home's lock, and the reading that
drafts a letter asks `notice_or_refusal` too, so that a page is told what
the command would say.

Since the agent reads the photographs
(docs/specs/m4-7-2-photograph-reading.md) a closing has two refusals
more. A cure is refused while a proposed finding of its kind waits on a
later photograph of the home. And a closing the runner proposed from the
readings of a later round is held, when a person approves it, to what
that proposal rested on, by `why_no_closing_from_readings`, which the
runner asks too before it proposes.

Nothing here writes a row or reads a clock. A day is a round's or one a
person stated.
"""

import datetime
from dataclasses import dataclass
from uuid import UUID

from django.conf import settings

from accounts.models import Company
from actions.actor import Actor
from inspections import standing
from inspections.kinds import TRASH_CONTAINERS
from inspections.letter import Home, Quoted, Seen, notice_letter, notice_sha256
from inspections.models import (
    CURED,
    MAX_LETTER_LENGTH,
    READ_FINDINGS,
    READ_NOTHING,
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographWithdrawal,
    InspectionRule,
    PhotographReading,
    PhotographReadingRule,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.status import (
    CLOSING_COMMAND,
    FINDING_COMMAND,
    HeldAgainst,
    proposals_ever,
    reading_stands,
    taken_back,
    waiting_on,
    waiting_proposals,
)
from tenancy.models import Association, Unit

# --- What the three rules read ---------------------------------------------------


def is_withdrawn(photograph_id: UUID) -> bool:
    """Whether a photograph was withdrawn."""
    return InspectionPhotographWithdrawal.objects.filter(
        photograph_id=photograph_id
    ).exists()


def closing_of(violation_id: UUID) -> ViolationClosing | None:
    """A violation's closing, or None while it is not closed."""
    return ViolationClosing.objects.filter(violation_id=violation_id).first()


def open_violation(unit_id: UUID, kind: str) -> Violation | None:
    """The home's violation of a kind that is not closed. There is one at
    most, which the database holds."""
    closed = ViolationClosing.objects.filter(unit_id=unit_id, kind=kind).values(
        "violation_id"
    )
    return (
        Violation.objects.filter(unit_id=unit_id, kind=kind)
        .exclude(pk__in=closed)
        .first()
    )


def sightings_of(violation_id: UUID) -> list[InspectionFinding]:
    """A violation's findings, in the order of their rounds' days and then
    of their ids, each with its photograph and its round."""
    return list(
        InspectionFinding.objects.filter(violation_id=violation_id)
        .select_related("photograph__round")
        .order_by("photograph__round__walked_on", "id")
    )


def holds_a_finding(photograph_id: UUID, kind: str) -> bool:
    """Whether a photograph holds a finding of a kind that was not taken
    back."""
    violations = list(
        InspectionFinding.objects.filter(
            photograph_id=photograph_id, kind=kind
        ).values_list("violation_id", flat=True)
    )
    if not violations:
        return False
    closed_as = dict(
        ViolationClosing.objects.filter(violation_id__in=violations).values_list(
            "violation_id", "reason"
        )
    )
    return any(not taken_back(closed_as.get(violation)) for violation in violations)


def later_photographs(
    violation: Violation, last_seen: datetime.date
) -> list[InspectionPhotograph]:
    """The photographs of a violation's home in rounds walked after the
    day `last_seen`, the latest first, each with its round. A withdrawn
    photograph is not among them."""
    withdrawn = InspectionPhotographWithdrawal.objects.values("photograph_id")
    return list(
        InspectionPhotograph.objects.filter(
            unit_id=violation.unit_id, round__walked_on__gt=last_seen
        )
        .exclude(pk__in=withdrawn)
        .select_related("round")
        .order_by("-round__walked_on", "-id")
    )


def uploads_off(actor: Actor) -> bool:
    """Whether this copy refuses the actor's adding and withdrawing of a
    photograph: it takes in none from a person unless
    `settings.PHOTOGRAPH_UPLOADS` says so. The system actor is never
    refused, so that the release job can load the world's drawn pictures."""
    return actor.type != "system" and not settings.PHOTOGRAPH_UPLOADS


def collected_then(walked_on: datetime.date, pickup_weekday: int) -> bool:
    """Whether a round was walked on the pickup weekday or on the day
    before it: the two days on which a rule may let containers stand out,
    so that a picture then shows nothing of the others."""
    return walked_on.weekday() in (pickup_weekday, (pickup_weekday - 1) % 7)


# --- A finding -------------------------------------------------------------------


def why_no_finding(photograph: InspectionPhotograph, kind: str) -> str | None:
    """What stops a finding of `kind` on a photograph, or None. The
    photograph comes with its round."""
    if is_withdrawn(photograph.id):
        return "withdrawn"
    if kind not in standing.rules_in_force(photograph.round.association_id):
        return "no_rule"
    if holds_a_finding(photograph.id, kind):
        return "already_recorded"
    if ViolationClosing.objects.filter(photograph_id=photograph.id, kind=kind).exists():
        return "shows_it_put_right"
    # The home's latest cure of the kind, whatever its latest violation is:
    # no finding on an old photograph lands after a cure.
    cure = (
        ViolationClosing.objects.filter(
            unit_id=photograph.unit_id, kind=kind, reason=CURED
        )
        .select_related("photograph__round")
        .order_by("-id")
        .first()
    )
    if (
        cure is not None
        and cure.photograph is not None
        and photograph.round.walked_on <= cure.photograph.round.walked_on
    ):
        return "not_after_cure"
    return None


# --- A notice --------------------------------------------------------------------


@dataclass(frozen=True)
class NoticeDraft:
    """The notice `make_violation_notice` would make for two days."""

    number: int
    letter: str
    # What binds the draft: the digest of the letter and its photograph.
    letter_sha256: str
    # The photograph of the violation's latest sighting.
    photograph_id: UUID
    # The rule line that stands for the kind, whose words the letter quotes.
    rule_id: UUID
    # Every finding the violation holds, in the order the letter reports
    # them.
    finding_ids: tuple[UUID, ...]


def _drafted(
    violation: Violation, notice_date: datetime.date, cure_by: datetime.date
) -> NoticeDraft | str:
    """The notice that would be made, or the code of what stops it."""
    if closing_of(violation.id) is not None:
        return "closed"
    rule = standing.rules_in_force(violation.association_id).get(violation.kind)
    if rule is None:
        return "no_rule"
    sightings = sightings_of(violation.id)
    last = sightings[-1]
    if notice_date < last.photograph.round.walked_on:
        return "before_last_seen"
    notices = list(
        ViolationNotice.objects.filter(violation_id=violation.id)
        .order_by("number")
        .values_list("notice_date", flat=True)
    )
    if notices and notice_date < notices[-1]:
        return "before_last_notice"
    words = standing.rule_text(rule)
    unit = Unit.objects.get(pk=violation.unit_id)
    letter = notice_letter(
        company=Company.objects.get(pk=violation.company_id).name,
        association=Association.objects.get(pk=violation.association_id).name,
        home=Home(
            label=unit.label,
            street=unit.street,
            city=unit.city,
            postal_code=unit.postal_code,
        ),
        number=len(notices) + 1,
        kind=violation.kind,
        notice_date=notice_date,
        cure_by=cure_by,
        sightings=[
            Seen(
                day=finding.photograph.round.walked_on, observation=finding.observation
            )
            for finding in sightings
        ],
        rule=Quoted(
            title=words.title,
            number=words.number,
            heading=words.heading,
            body=words.body,
        ),
    )
    if len(letter) > MAX_LETTER_LENGTH:
        return "letter_too_long"
    return NoticeDraft(
        number=len(notices) + 1,
        letter=letter,
        letter_sha256=notice_sha256(letter, last.photograph_id),
        photograph_id=last.photograph_id,
        rule_id=rule.id,
        finding_ids=tuple(finding.id for finding in sightings),
    )


def notice_or_refusal(
    violation: Violation, notice_date: datetime.date, cure_by: datetime.date
) -> NoticeDraft | str:
    """The notice of a violation that would be made for two days, or the
    code of the first thing that stops it: the two in one answer, read
    once. A caller acts on that one answer and asks nothing a second
    time, so that nothing recorded between two askings can contradict
    what it was told. A draft that has changed is the command's own to
    say: a reading has none."""
    return _drafted(violation, notice_date, cure_by)


class NoNotice(Exception):
    """A draft was asked for where something stops the notice."""


def notice_draft(
    violation: Violation, notice_date: datetime.date, cure_by: datetime.date
) -> NoticeDraft:
    """The notice that would be made for two days. Asked by tests that
    want a draft and nothing else: no file of the product calls it, and
    a test holds that. The product asks `notice_or_refusal`."""
    drafted = _drafted(violation, notice_date, cure_by)
    if not isinstance(drafted, NoticeDraft):
        raise NoNotice(drafted)
    return drafted


# --- A closing -------------------------------------------------------------------


def standing_rule(violation: Violation) -> InspectionRule | None:
    """The rule line that stands for a violation's kind, in force or not."""
    return standing.standing_rules(violation.association_id).get(violation.kind)


def finding_waits_later(violation: Violation, last_seen: datetime.date) -> UUID | None:
    """The photograph of a violation's home, in a round walked after the
    day `last_seen`, on which a proposed finding of the violation's kind
    waits: the latest such photograph, or None where there is none. The
    command asks it to refuse a cure while such a finding waits, and the
    violation's reading to say which photograph to decide first."""
    later = [photograph.id for photograph in later_photographs(violation, last_seen)]
    waits = waiting_on(later, violation.kind)
    return waits[0] if waits else None


def why_not_to_close(
    violation: Violation,
    reason: str,
    photograph: InspectionPhotograph | None,
    from_readings: bool = False,
) -> str | None:
    """What stops a closing of a violation, or None. `photograph` is the
    one that shows it put right, with its round, and is there exactly when
    the reason is `cured`. `from_readings` is the payload's: with it, the
    closing is one the runner proposed from the readings of the home's
    later photographs, and it is held, last, to everything that proposal
    rested on."""
    if closing_of(violation.id) is not None:
        return "already_closed"
    if reason != CURED or photograph is None:
        return None
    if is_withdrawn(photograph.id):
        return "withdrawn"
    if photograph.unit_id != violation.unit_id:
        return "wrong_home"
    # Asked before the next, so that both can be met.
    if holds_a_finding(photograph.id, violation.kind):
        return "still_seen"
    last = sightings_of(violation.id)[-1]
    last_seen = last.photograph.round.walked_on
    # A proposed finding of the kind on a later photograph of the home is
    # decided first: approved, it is a sighting of this very violation.
    if finding_waits_later(violation, last_seen) is not None:
        return "finding_waits"
    if photograph.round.walked_on <= last_seen:
        return "not_later"
    if violation.kind == TRASH_CONTAINERS:
        rule = standing_rule(violation)
        if (
            rule is not None
            and rule.pickup_weekday is not None
            and collected_then(photograph.round.walked_on, rule.pickup_weekday)
        ):
            return "pickup_day"
    if from_readings and why_no_closing_from_readings(violation, photograph):
        return "premise_changed"
    return None


# --- A closing from the readings -------------------------------------------------

# Why a closing cannot rest on the readings of a round, in the order they
# are asked. They are names for the runner's totals and for a test, and no
# page shows one: an approval that meets any of them is refused as
# `premise_changed`.
NOT_LATEST_ROUND = "not_latest_round"
NOT_READ = "not_read"
RULE_CHANGED = "rule_changed"
PROPOSED_BEFORE = "proposed_before"
PICKUP_DAY = "pickup_day"


def latest_later_round(
    violation: Violation, last_seen: datetime.date
) -> list[InspectionPhotograph]:
    """The photographs of a violation's home that are not withdrawn, of
    the latest round walked after the day `last_seen` that holds one, the
    greatest id first, each with its round; none where no later round
    holds one."""
    later = later_photographs(violation, last_seen)
    return [
        photograph for photograph in later if photograph.round_id == later[0].round_id
    ]


def why_no_closing_from_readings(
    violation: Violation, photograph: InspectionPhotograph
) -> str | None:
    """What a proposal to close a violation from the readings of a later
    round rests on, asked again: the first thing that does not hold, or
    None (docs/specs/m4-7-2-photograph-reading.md, "Commands").

    It rests on four things. The photograph's round is still the latest
    round, walked after the round of the violation's last sighting, that
    holds a photograph of the home that is not withdrawn. Every such
    photograph of the home in that round has a reading that read it,
    `read_nothing` or `read_findings`, and that was held against the rule
    line of the violation's kind that stands and is in force, and against
    its words as they stand. None of them has ever had a proposal of a
    finding of that kind, whatever became of it. And for trash containers
    the round was walked neither on the pickup weekday of that line nor on
    the day before it.

    It does not ask whether a closing of the violation waits or was
    proposed from the photograph before: at an approval the proposal
    itself waits and its row is there. `propose_closings` asks this and,
    beside it, that. The photograph comes with its round."""
    last = sightings_of(violation.id)[-1]
    of_round = latest_later_round(violation, last.photograph.round.walked_on)
    if not of_round or photograph.round_id != of_round[0].round_id:
        return NOT_LATEST_ROUND
    in_force = standing.lines_in_force(violation.association_id)
    readings = {
        reading.photograph_id: reading
        for reading in PhotographReading.objects.filter(
            photograph_id__in=[one.id for one in of_round]
        )
    }
    held: dict[UUID, dict[str, HeldAgainst]] = {}
    for row in PhotographReadingRule.objects.filter(
        reading_id__in=[reading.id for reading in readings.values()]
    ):
        held.setdefault(row.reading_id, {})[row.kind] = HeldAgainst(
            kind=row.kind, rule_id=row.rule_id, text_sha256=row.text_sha256
        )
    for one in of_round:
        reading = readings.get(one.id)
        if reading is None or reading.disposition not in (READ_NOTHING, READ_FINDINGS):
            return NOT_READ
        if not reading_stands(held.get(reading.id, {}), in_force, violation.kind):
            return RULE_CHANGED
    for one in of_round:
        if proposals_ever(one.id, violation.kind):
            return PROPOSED_BEFORE
    if violation.kind == TRASH_CONTAINERS:
        # Every reading stands against the line in force, so there is one.
        pickup = in_force[TRASH_CONTAINERS].rule.pickup_weekday
        if pickup is not None and collected_then(of_round[0].round.walked_on, pickup):
            return PICKUP_DAY
    return None


# --- A photograph in use ---------------------------------------------------------


def photograph_in_use(photograph_id: UUID) -> bool:
    """Whether something keeps a photograph from being withdrawn: it holds
    a finding, taken back or not; a notice or a closing names it; or a
    proposal that names it waits, of a finding on it or of a closing from
    it, which would otherwise wait for good on a photograph nobody can
    open. The command and the photograph's reading both ask here."""
    return (
        InspectionFinding.objects.filter(photograph_id=photograph_id).exists()
        or ViolationNotice.objects.filter(photograph_id=photograph_id).exists()
        or ViolationClosing.objects.filter(photograph_id=photograph_id).exists()
        or bool(waiting_proposals(FINDING_COMMAND, photograph_id=photograph_id))
        or bool(waiting_proposals(CLOSING_COMMAND, photograph_id=photograph_id))
    )
