"""record_association_rules: a person records what an association's documents
say of one or more rules of one group
(docs/specs/m5-1-association-onboarding.md, "Tables and commands").

An agent may propose it and nothing more, whatever level is set: everything
later rests on these values. All the rules of a call are recorded or none is.

A rule that names a reading is held to it: the reading is the last one, it
read the documents there are now, it gave that value from that sentence, and
the sentence bears the value by the one table of `onboarding/rules.py`. A
value a person typed or changed names no reading, and is held to no more than
that the sentence it cites, if it cites one, stands in a section in force.

The payload names the request a reading answered and not the reading: an
agent's proposal is made before the reading that lists it is stored.
"""

from collections.abc import Iterable, Mapping
from typing import Annotated, NoReturn, Self
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents import papers
from agents.onboarding import Source, Stood, from_stored
from agents.quoting import stands_in
from documents.models import MAX_NUMBER_LENGTH, Document
from onboarding import standing
from onboarding.commands import person
from onboarding.models import (
    CHOICE,
    MAX_QUOTATION_LENGTH,
    MAX_TEXT_LENGTH,
    NUMBER_KINDS,
    TEXT,
    AssociationRule,
    SheetReading,
    SheetRequest,
    ValueKind,
)
from onboarding.rules import (
    MAX_NUMBER,
    SHEET_RULE_NAMES,
    SHEET_RULES,
    Value,
    kind_fits,
    rule_of,
    same_value,
    why_not_held,
)
from tenancy.models import Association


def _of_the_sheet(name: str) -> str:
    """Field validator: one of the 32 rules a sheet records."""
    if name not in SHEET_RULE_NAMES:
        raise PydanticCustomError("unknown_rule", "is not a rule of the sheet")
    return name


class RuleValuePayload(CommandPayload):
    """A value as its kind has it: a number, a choice, a person's own text,
    or none of the three where no rule is set."""

    kind: ValueKind
    number: Annotated[int, Field(strict=True, ge=0, le=MAX_NUMBER)] | None = None
    choice: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    text: Annotated[str, Field(min_length=1, max_length=MAX_TEXT_LENGTH)] | None = None

    @model_validator(mode="after")
    def _as_its_kind_has_it(self) -> Self:
        given = (
            self.number is not None,
            self.choice is not None,
            self.text is not None,
        )
        if given != (self.kind in NUMBER_KINDS, self.kind == CHOICE, self.kind == TEXT):
            raise PydanticCustomError(
                "value_not_of_kind", "the value is not given as its kind has it"
            )
        return self

    def value(self) -> Value:
        return Value(self.kind, number=self.number, choice=self.choice, text=self.text)


class RuleSourcePayload(CommandPayload):
    """The sentence a value rests on, and the section it stands in."""

    document_id: UUID
    section_number: Annotated[str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH)]
    quotation: Annotated[str, Field(min_length=1, max_length=MAX_QUOTATION_LENGTH)]


class RecordedRulePayload(CommandPayload):
    rule: Annotated[str, AfterValidator(_of_the_sheet)]
    value: RuleValuePayload
    source: RuleSourcePayload | None
    # The request whose reading gave the value, or null for one a person
    # typed or changed.
    sheet_request_id: UUID | None
    # The row that stood for the rule when the page was drawn, or null.
    stands_id: UUID | None

    @model_validator(mode="after")
    def _what_was_read_has_a_sentence(self) -> Self:
        if self.sheet_request_id is not None and self.source is None:
            raise PydanticCustomError(
                "source_required", "a value that was read names its sentence"
            )
        return self


def _of_one_group(rules: list[RecordedRulePayload]) -> list[RecordedRulePayload]:
    """Field validator: each rule once, and all of them of one group."""
    names = [rule.rule for rule in rules]
    if len(set(names)) != len(names):
        raise PydanticCustomError("repeated_rule", "must not name a rule twice")
    if len({_group_of(name) for name in names}) > 1:
        raise PydanticCustomError("one_group", "the rules are of one group")
    return rules


def _group_of(name: str) -> str | None:
    rule = rule_of(name)
    return None if rule is None else rule.group


class RecordAssociationRulesPayload(CommandPayload):
    association_id: UUID
    rules: Annotated[
        list[RecordedRulePayload],
        Field(min_length=1, max_length=len(SHEET_RULES)),
        AfterValidator(_of_one_group),
    ]


class RecordAssociationRulesResult(BaseModel):
    # In the order of the payload.
    rule_ids: list[UUID]


def refuse(code: str, rule: str) -> NoReturn:
    """End the call, and say which rule it was: its name, and nothing of its
    value or its sentence."""
    raise CommandError(code, f"{code}: {rule}")


def _hold_to_the_reading(
    association_id: UUID, named: list[RecordedRulePayload]
) -> SheetReading | None:
    """The reading the rules that name one came from. Refused where it is not
    the last request's, or where a document was added since."""
    if not named:
        return None
    reading = standing.reading_that_counts(association_id)
    for rule in named:
        if reading is None or rule.sheet_request_id != reading.request_id:
            refuse("reading_superseded", rule.rule)
    if reading is not None and (
        reading.request.document_ids != standing.document_ids(association_id)
    ):
        refuse("documents_changed", named[0].rule)
    return reading


def _hold_to_the_documents(
    association_id: UUID, rules: list[RecordedRulePayload]
) -> dict[tuple[UUID, str], str]:
    """Every sentence stands in a section of the association's documents that
    no amendment has replaced. The body of each such section is handed back, by
    its document and its number."""
    cited = [(rule.rule, rule.source) for rule in rules if rule.source is not None]
    documents = {
        document_id: papers.read(document_id)
        for document_id in dict.fromkeys(source.document_id for _, source in cited)
    }
    sections = []
    for name, source in cited:
        document = documents[source.document_id]
        section = (
            None
            if document is None or document.association_id != association_id
            else document.section(source.section_number)
        )
        if section is None:
            refuse("unknown_source", name)
        sections.append((name, source, section))
    for name, _, section in sections:
        if section.is_replaced:
            refuse("replaced_source", name)
    for name, source, section in sections:
        if not stands_in(source.quotation, section.body):
            refuse("false_quotation", name)
    return {
        (source.document_id, source.section_number): section.body
        for _, source, section in sections
    }


def _gave(stood: Iterable[Stood], rule: RecordedRulePayload) -> bool:
    """Whether the reading gave this value from this sentence."""
    source = rule.source
    return source is not None and any(
        entry.rule == rule.rule
        and same_value(entry.value, rule.value.value())
        and entry.source
        == Source(str(source.document_id), source.section_number, source.quotation)
        for entry in stood
    )


def _hold_to_the_sentence(
    named: list[RecordedRulePayload],
    reading: SheetReading | None,
    bodies: Mapping[tuple[UUID, str], str],
) -> None:
    """A value that names a reading is borne by its sentence, and is one that
    reading gave: a row that names a reading so never holds a value a person
    made up."""
    if reading is None:
        return
    stood = from_stored(
        {"stood": reading.stood, "dropped": reading.dropped, "other": reading.other}
    ).stood
    for rule in named:
        known = rule_of(rule.rule)
        if known is None or rule.source is None:
            raise RuntimeError("a rule of the sheet with a source was validated")
        source = rule.source
        body = bodies[source.document_id, source.section_number]
        why = why_not_held(known, rule.value.value(), source.quotation, body)
        if why is not None:
            refuse(why, rule.rule)
        if not _gave(stood, rule):
            refuse("value_not_quoted", rule.rule)


def _hold_to_what_stands(
    rules: list[RecordedRulePayload], stands: Mapping[str, AssociationRule]
) -> None:
    for rule in rules:
        row = stands.get(rule.rule)
        if rule.stands_id != (None if row is None else row.id):
            refuse("changed_meanwhile", rule.rule)


def _hold_to_its_kinds(rules: list[RecordedRulePayload]) -> None:
    """A value is of a kind its rule may have. A person's own text fits every
    rule, and nothing that was read is one."""
    for rule in rules:
        if rule.value.kind == TEXT:
            fits = rule.sheet_request_id is None
        else:
            known = rule_of(rule.rule)
            fits = known is not None and kind_fits(known, rule.value.value())
        if not fits:
            refuse("wrong_kind", rule.rule)


@register
class RecordAssociationRules(Command):
    name = standing.RULES_COMMAND
    Payload = RecordAssociationRulesPayload
    Result = RecordAssociationRulesResult
    permission_roles = ADMIN_MANAGER
    # A value is recorded by a person. An agent proposes it with the
    # sentence, whatever level is set, and `set_autonomy_level` refuses
    # `auto` for it.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordAssociationRulesPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        requests = dict.fromkeys(rule.sheet_request_id for rule in payload.rules)
        documents = dict.fromkeys(
            rule.source.document_id for rule in payload.rules if rule.source is not None
        )
        return [
            (Association, payload.association_id),
            *((SheetRequest, one) for one in requests if one is not None),
            *((Document, one) for one in documents),
        ]

    @staticmethod
    def association_of(payload: RecordAssociationRulesPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: RecordAssociationRulesPayload, ctx: CommandContext
    ) -> RecordAssociationRulesResult:
        staff_id = person(ctx)
        association_id = payload.association_id
        rules = payload.rules
        named = [rule for rule in rules if rule.sheet_request_id is not None]
        # Of two people who record at one moment the second waits here, and
        # then reads what the first left. No document is added meanwhile:
        # `record_document` takes the same lock.
        standing.lock_association(association_id)
        reading = _hold_to_the_reading(association_id, named)
        _hold_to_what_stands(rules, standing.standing_rows(association_id))
        _hold_to_its_kinds(rules)
        bodies = _hold_to_the_documents(association_id, rules)
        _hold_to_the_sentence(named, reading, bodies)
        rows = [
            AssociationRule.objects.create(
                company_id=ctx.company_id,
                association_id=association_id,
                rule=rule.rule,
                kind=rule.value.kind,
                number=rule.value.number,
                choice=rule.value.choice,
                text=rule.value.text,
                document_id=None if rule.source is None else rule.source.document_id,
                section_number=None
                if rule.source is None
                else rule.source.section_number,
                quotation=None if rule.source is None else rule.source.quotation,
                reading_id=None
                if reading is None or rule.sheet_request_id is None
                else reading.id,
                staff_user_id=staff_id,
            )
            for rule in rules
        ]
        return RecordAssociationRulesResult(rule_ids=[row.id for row in rows])
