"""What stops a finding, a notice and a closing: one function each,
written here once (docs/specs/m4-7-1-inspections.md, "Commands").

`why_no_finding`, `why_no_notice` and `why_not_to_close` each give the
code of the first thing that stops the command, in the order the spec
gives, or None. The three handlers ask them, under the home's lock, and
the reading that drafts a letter asks `why_no_notice` too, so that a page
is told what the command would say.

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
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographWithdrawal,
    InspectionRule,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.status import taken_back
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


def why_no_notice(
    violation: Violation, notice_date: datetime.date, cure_by: datetime.date
) -> str | None:
    """What stops a notice of a violation for two days, or None. A draft
    that has changed is the command's own to say: a reading has none."""
    drafted = _drafted(violation, notice_date, cure_by)
    return drafted if isinstance(drafted, str) else None


class NoNotice(Exception):
    """A draft was asked for where something stops the notice."""


def notice_draft(
    violation: Violation, notice_date: datetime.date, cure_by: datetime.date
) -> NoticeDraft:
    """The notice that would be made for two days. Asked only where
    `why_no_notice` gives None for them."""
    drafted = _drafted(violation, notice_date, cure_by)
    if not isinstance(drafted, NoticeDraft):
        raise NoNotice(drafted)
    return drafted


# --- A closing -------------------------------------------------------------------


def standing_rule(violation: Violation) -> InspectionRule | None:
    """The rule line that stands for a violation's kind, in force or not."""
    return standing.standing_rules(violation.association_id).get(violation.kind)


def why_not_to_close(
    violation: Violation, reason: str, photograph: InspectionPhotograph | None
) -> str | None:
    """What stops a closing of a violation, or None. `photograph` is the
    one that shows it put right, with its round, and is there exactly when
    the reason is `cured`."""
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
    if photograph.round.walked_on <= last.photograph.round.walked_on:
        return "not_later"
    if violation.kind == TRASH_CONTAINERS:
        rule = standing_rule(violation)
        if (
            rule is not None
            and rule.pickup_weekday is not None
            and collected_then(photograph.round.walked_on, rule.pickup_weekday)
        ):
            return "pickup_day"
    return None
