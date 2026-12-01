"""The records of an inspection (docs/specs/m4-7-1-inspections.md): the
rule lines of an association, a round of photographs, the bytes of a
photograph, its withdrawal, a finding on a photograph, the violation a
finding opens, the notice written from it and the closing of a violation.

The ten tables carry company_id and are fenced by row-level security in
the migration that creates them. The same migration holds what the
database itself enforces. A row is never changed or deleted. Every row
names rows of its own company. The stored bytes of a photograph have the
SHA-256 its row names. And a home has at most one violation of a kind that
is not closed: a violation names the closing it follows, a closing is of
one violation, and no two violations name one closing or none.

Which rule line stands is `inspections/standing.py`'s, and a violation's
status and a photograph's state are `inspections/status.py`'s.

Five tables more came with the agent that reads the photographs
(docs/specs/m4-7-2-photograph-reading.md): what the agent made of a
photograph, the rule lines a reading was held against, the findings and
the closings the runner proposed, and a person's word that they looked.
They stand here, beside the state's rule that reads them, are fenced and
never changed or deleted as the ten are, and are made by the second
migration.
"""

from django.db import models
from django.db.models import F, Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
from actions.models import Agent, Proposal
from audit.models import ACTOR_TYPES
from documents.models import Document
from inspections.image_header import PNG
from inspections.kinds import RULE_KINDS
from tenancy.models import Association, Unit

# A section's number is 1 to this many characters, as a document's is.
MAX_SECTION_NUMBER_LENGTH = 20
# The first weekday and the last: Monday and Sunday.
FIRST_WEEKDAY = 0
LAST_WEEKDAY = 6
# A photograph is 1 to this many bytes, and 1 to this many pixels a side.
# In base64 the bytes are 2,000,000 characters, which a request's body has
# room for.
MAX_BYTES = 1_500_000
MAX_SIDE = 4_096
# Why a photograph was withdrawn, what was seen, and a closing's note are
# each at most this many characters.
MAX_WHY_LENGTH = 300
MAX_OBSERVATION_LENGTH = 300
MAX_NOTE_LENGTH = 300
# A letter is 1 to this many characters.
MAX_LETTER_LENGTH = 40_000

# How a violation ends: a later photograph shows it put right, or it was
# recorded by mistake.
CURED = "cured"
WITHDRAWN = "withdrawn"
CLOSE_REASONS = (CURED, WITHDRAWN)

# What the agent made of a photograph
# (docs/specs/m4-7-2-photograph-reading.md): it found nothing, it proposed
# a finding, or a person must look.
NOTHING_FOUND = "nothing_found"
PROPOSED = "proposed"
NEEDS_PERSON = "needs_person"
READING_OUTCOMES = (NOTHING_FOUND, PROPOSED, NEEDS_PERSON)
# How it got there, in the order the runner's check gives them. The outcome
# is `nothing_found` exactly for `read_nothing` and `proposed` exactly for
# `read_findings`; every other one hands the photograph to a person.
READ_NOTHING = "read_nothing"
READ_FINDINGS = "read_findings"
READING_DISPOSITIONS = (
    READ_NOTHING,
    READ_FINDINGS,
    "declined",
    "no_number",
    "wrong_number",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "too_large",
    "rejected_picture",
    "blocked",
)
# A reading holds at most this many rule lines, one for each kind.
MAX_RULES_SENT = len(RULE_KINDS)
# The digits a reading kept of the number in the picture are 1 to this
# many, a reading's reason 1 to this many characters, a model's id and a
# fixed text's name 1 to this many, and a look's note at most this many.
MAX_NUMBER_SEEN_LENGTH = 20
MAX_READING_REASON_LENGTH = 500
MAX_MODEL_LENGTH = 200
MAX_LOOK_NOTE_LENGTH = 300


class InspectionRule(models.Model):
    """A rule line: one section of one of the association's documents is
    the rule for one kind. `pickup_weekday` is the day the containers are
    collected, 0 for Monday to 6 for Sunday, and is set exactly when the
    kind is trash containers. `in_force` false withdraws the kind's rule
    line. Of an association's lines of one kind the row recorded last
    stands. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    kind = models.TextField()
    document = models.ForeignKey(Document, on_delete=models.PROTECT)
    section_number = models.TextField()
    pickup_weekday = models.SmallIntegerField(null=True)
    in_force = models.BooleanField()
    # The actor that recorded it. `recorded_by_id` is null exactly when the
    # type is `system`. So it is with every pair of this file.
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "inspection_rule"
        constraints = (
            models.CheckConstraint(
                condition=Q(kind__in=RULE_KINDS), name="inspection_rule_kind_check"
            ),
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="inspection_rule_recorded_by_type_check",
            ),
        )


class InspectionRound(models.Model):
    """One walk of an association on one day. It need not cover every
    home. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    walked_on = models.DateField()
    started_by_type = models.TextField()
    started_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "inspection_round"
        constraints = (
            # One round for a day.
            models.UniqueConstraint(
                fields=["company", "association", "walked_on"],
                name="inspection_round_association_day_uniq",
            ),
            models.CheckConstraint(
                condition=Q(started_by_type__in=ACTOR_TYPES),
                name="inspection_round_started_by_type_check",
            ),
        )


class InspectionPhotograph(models.Model):
    """A photograph of one home, taken in one round: everything but its
    bytes. `content_type`, `width` and `height` were read from the bytes. A
    home may have several in a round. Never edited or deleted: one added
    by mistake is withdrawn."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    round = models.ForeignKey(InspectionRound, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    sha256 = models.TextField()
    byte_count = models.IntegerField()
    content_type = models.TextField()
    width = models.IntegerField()
    height = models.IntegerField()
    added_by_type = models.TextField()
    added_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "inspection_photograph"
        constraints = (
            models.CheckConstraint(
                condition=Q(byte_count__gte=1, byte_count__lte=MAX_BYTES),
                name="inspection_photograph_byte_count_check",
            ),
            models.CheckConstraint(
                condition=Q(content_type=PNG),
                name="inspection_photograph_content_type_check",
            ),
            models.CheckConstraint(
                condition=Q(width__gte=1, width__lte=MAX_SIDE),
                name="inspection_photograph_width_check",
            ),
            models.CheckConstraint(
                condition=Q(height__gte=1, height__lte=MAX_SIDE),
                name="inspection_photograph_height_check",
            ),
            models.CheckConstraint(
                condition=Q(added_by_type__in=ACTOR_TYPES),
                name="inspection_photograph_added_by_type_check",
            ),
        )


class InspectionPhotographImage(models.Model):
    """The bytes of one photograph, in a table of their own so that no
    list reads a byte. `sha256` repeats the photograph's own, which the
    reference to it requires, and the database holds the bytes to it. Never
    edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    photograph = models.ForeignKey(InspectionPhotograph, on_delete=models.PROTECT)
    sha256 = models.TextField()
    content = models.BinaryField()

    class Meta:
        db_table = "inspection_photograph_image"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "photograph"],
                name="inspection_photograph_image_photograph_uniq",
            ),
        )


class InspectionPhotographWithdrawal(models.Model):
    """A photograph that was added by mistake: it is shown to nobody and
    usable for nothing, and its bytes stay. A photograph is withdrawn
    once. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    photograph = models.ForeignKey(InspectionPhotograph, on_delete=models.PROTECT)
    why = models.TextField()
    withdrawn_by_type = models.TextField()
    withdrawn_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "inspection_photograph_withdrawal"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "photograph"],
                name="inspection_photograph_withdrawal_photograph_uniq",
            ),
            models.CheckConstraint(
                condition=Q(withdrawn_by_type__in=ACTOR_TYPES),
                name="inspection_photograph_withdrawal_withdrawn_by_type_check",
            ),
        )


class Violation(models.Model):
    """A home's breach of one kind of rule, from its first finding to its
    closing. `previous_closing` is null for a home's first violation of a
    kind, and otherwise the closing of the one before it. A closed
    violation is never opened again. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    kind = models.TextField()
    previous_closing = models.ForeignKey(
        "ViolationClosing", null=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "violation"
        constraints = (
            # No two violations of a home and a kind follow one closing, and
            # no two follow none. With the references of the migration, a
            # home has at most one violation of a kind that is not closed.
            models.UniqueConstraint(
                fields=["company", "unit", "kind", "previous_closing"],
                nulls_distinct=False,
                name="violation_unit_kind_previous_closing_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=RULE_KINDS), name="violation_kind_check"
            ),
        )


class ViolationClosing(models.Model):
    """The end of a violation. `unit` and `kind` repeat the violation's
    own, which the reference to it requires. `photograph` is the one that
    shows it put right, and is set exactly when the reason is `cured`. A
    violation is closed once. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    violation = models.ForeignKey(Violation, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    kind = models.TextField()
    reason = models.TextField()
    photograph = models.ForeignKey(
        InspectionPhotograph, null=True, on_delete=models.PROTECT
    )
    note = models.TextField()
    closed_by_type = models.TextField()
    closed_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "violation_closing"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "violation"],
                name="violation_closing_violation_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=RULE_KINDS), name="violation_closing_kind_check"
            ),
            models.CheckConstraint(
                condition=Q(reason__in=CLOSE_REASONS),
                name="violation_closing_reason_check",
            ),
            models.CheckConstraint(
                condition=Q(closed_by_type__in=ACTOR_TYPES),
                name="violation_closing_closed_by_type_check",
            ),
        )


class InspectionFinding(models.Model):
    """What was seen on one photograph, of one kind. `rule` is the rule
    line that stood and was in force when the finding was recorded, and
    `violation` the violation the finding opened or was added to. A
    photograph holds one finding for a violation. Never edited or deleted:
    a finding is taken back by closing its violation as withdrawn."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    photograph = models.ForeignKey(InspectionPhotograph, on_delete=models.PROTECT)
    kind = models.TextField()
    rule = models.ForeignKey(InspectionRule, on_delete=models.PROTECT)
    observation = models.TextField()
    violation = models.ForeignKey(Violation, on_delete=models.PROTECT)
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "inspection_finding"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "photograph", "violation"],
                name="inspection_finding_photograph_violation_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=RULE_KINDS), name="inspection_finding_kind_check"
            ),
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="inspection_finding_recorded_by_type_check",
            ),
        )


class ViolationNotice(models.Model):
    """A letter to the owner of the home, as it was made. `letter` is the
    letter itself and not a pointer to what it was made from. `rule` is
    the rule line that stood for the kind when the notice was made, and
    `photograph` that of the violation's latest sighting then. Never
    edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    violation = models.ForeignKey(Violation, on_delete=models.PROTECT)
    number = models.IntegerField()
    notice_date = models.DateField()
    cure_by = models.DateField()
    rule = models.ForeignKey(InspectionRule, on_delete=models.PROTECT)
    letter = models.TextField()
    photograph = models.ForeignKey(InspectionPhotograph, on_delete=models.PROTECT)
    made_by_type = models.TextField()
    made_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "violation_notice"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "violation", "number"],
                name="violation_notice_violation_number_uniq",
            ),
            models.CheckConstraint(
                condition=Q(number__gte=1), name="violation_notice_number_check"
            ),
            models.CheckConstraint(
                condition=Q(cure_by__gte=F("notice_date")),
                name="violation_notice_cure_by_check",
            ),
            models.CheckConstraint(
                condition=Q(made_by_type__in=ACTOR_TYPES),
                name="violation_notice_made_by_type_check",
            ),
        )


class ViolationNoticeSighting(models.Model):
    """One finding a notice reports. A notice has one row for each finding
    its violation held when it was made. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    notice = models.ForeignKey(ViolationNotice, on_delete=models.PROTECT)
    finding = models.ForeignKey(InspectionFinding, on_delete=models.PROTECT)

    class Meta:
        db_table = "violation_notice_sighting"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "notice", "finding"],
                name="violation_notice_sighting_notice_finding_uniq",
            ),
        )


# --- What the agent read, and a person's look ----------------------------------
# (docs/specs/m4-7-2-photograph-reading.md)


class PhotographReading(models.Model):
    """What the agent made of one photograph: the agent's record that it
    looked, kept apart from any person's word. A photograph is read once.
    `rules_sent` is how many rule lines in force the runner read for the
    request, whether the request was sent or not; the lines themselves are
    the rows of `PhotographReadingRule`. `number_seen` is the digits the
    model read on the home, where it read any. `reason` is set exactly
    when the outcome is `needs_person`. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    photograph = models.ForeignKey(InspectionPhotograph, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    outcome = models.TextField()
    disposition = models.TextField()
    rules_sent = models.SmallIntegerField()
    number_seen = models.TextField(null=True)
    reason = models.TextField(null=True)
    # The model id, and the name of the fixed text it was given.
    model = models.TextField()
    prompt_version = models.TextField()
    # What the API reported for the call. All zero for a model that calls
    # nothing and for a request that was not sent.
    input_tokens = models.BigIntegerField()
    output_tokens = models.BigIntegerField()
    cache_read_tokens = models.BigIntegerField()
    cache_write_tokens = models.BigIntegerField()

    class Meta:
        db_table = "photograph_reading"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "photograph"],
                name="photograph_reading_photograph_uniq",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=READING_OUTCOMES),
                name="photograph_reading_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(disposition__in=READING_DISPOSITIONS),
                name="photograph_reading_disposition_check",
            ),
            models.CheckConstraint(
                condition=Q(rules_sent__gte=0, rules_sent__lte=MAX_RULES_SENT),
                name="photograph_reading_rules_sent_check",
            ),
            models.CheckConstraint(
                condition=Q(input_tokens__gte=0)
                & Q(output_tokens__gte=0)
                & Q(cache_read_tokens__gte=0)
                & Q(cache_write_tokens__gte=0),
                name="photograph_reading_tokens_check",
            ),
        )


class PhotographReadingRule(models.Model):
    """One rule line a reading was held against, with the digest of the
    words that were sent. A rule line's id does not say which words stood:
    an amendment can replace the cited section and leave the line as it
    is. `text_sha256` is what `rule_words_sha256` of
    `inspections/standing.py` gave for the line when the request was
    built. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    reading = models.ForeignKey(PhotographReading, on_delete=models.PROTECT)
    kind = models.TextField()
    rule = models.ForeignKey(InspectionRule, on_delete=models.PROTECT)
    text_sha256 = models.TextField()

    class Meta:
        db_table = "photograph_reading_rule"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "reading", "kind"],
                name="photograph_reading_rule_reading_kind_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=RULE_KINDS),
                name="photograph_reading_rule_kind_check",
            ),
        )


class PhotographReadingProposal(models.Model):
    """One finding a reading led to: the proposal of
    `record_inspection_finding` the runner made for one kind. A proposal
    is named once. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    reading = models.ForeignKey(PhotographReading, on_delete=models.PROTECT)
    kind = models.TextField()
    proposal = models.ForeignKey(Proposal, on_delete=models.PROTECT)

    class Meta:
        db_table = "photograph_reading_proposal"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "reading", "kind"],
                name="photograph_reading_proposal_reading_kind_uniq",
            ),
            models.UniqueConstraint(
                fields=["company", "proposal"],
                name="photograph_reading_proposal_proposal_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=RULE_KINDS),
                name="photograph_reading_proposal_kind_check",
            ),
        )


class ViolationClosingProposal(models.Model):
    """One closing the runner proposed: the proposal of `close_violation`
    it made for a violation from one photograph. A closing is proposed
    from a photograph once, and a proposal is named once. Never edited or
    deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    violation = models.ForeignKey(Violation, on_delete=models.PROTECT)
    photograph = models.ForeignKey(InspectionPhotograph, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    proposal = models.ForeignKey(Proposal, on_delete=models.PROTECT)

    class Meta:
        db_table = "violation_closing_proposal"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "violation", "photograph"],
                name="violation_closing_proposal_violation_photograph_uniq",
            ),
            models.UniqueConstraint(
                fields=["company", "proposal"],
                name="violation_closing_proposal_proposal_uniq",
            ),
        )


class PhotographLook(models.Model):
    """A person's word that they looked at a photograph and recorded what
    there was to record. A photograph is marked once, by a staff member
    and nothing else. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    photograph = models.ForeignKey(InspectionPhotograph, on_delete=models.PROTECT)
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)
    note = models.TextField()

    class Meta:
        db_table = "photograph_look"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "photograph"],
                name="photograph_look_photograph_uniq",
            ),
        )
