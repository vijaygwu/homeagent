"""What a call of the inspections' seven commands names
(docs/specs/m4-7-1-inspections.md, "Reading", the paragraph **Things** and
its table; work rules 4, 6, 7 and 10).

One rule says what a call names, `audit/things.py`: a proposal on Work
and an entry of the Audit log both read it. The seven commands gained
their rules there, four kinds of thing, the value `rule_kind`, the page
`inspections` and three ids of a target. Here each rule is held to the
spec's table, for an entry and for a proposal.

The things are read over HTTP, as a page reads them: an entry's through
`GET /api/audit` and a proposal's through `GET /api/work/queue`. An entry
is read by the id of the call that made it. Every test is rolled back,
every name is made up, every day is a fixed day, and a picture is bytes
`png()` of the inspections' test support writes out.
"""

import base64
import json
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from pytest_django.fixtures import Settings

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.models import CommandResult, Proposal
from actions.tests.world import World, build_world
from audit import things
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from inspections.bytes_beside import beside
from inspections.tests.support import (
    ADD,
    CLOSE,
    COMMANDS,
    FINDING,
    LAWN,
    NOTICE,
    PROPOSED_ONLY,
    ROUND,
    RULE,
    WITHDRAW,
    add_payload,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from tenancy.context import set_company
from work.tests.support import QUEUE, items_of, queue

AUDIT = "/api/audit"
UPLOAD = "/api/inspection-photographs"
FEBRUARY, MARCH = "2025-02-12", "2025-03-12"
# The title of the declaration the fixture records for the first
# association of its first company.
DECLARATION = "Declaration of Alder Association 1"
# The twelve names of a thing and the fifteen of a target, in the order
# they are sent, written out here.
THING_NAMES = [
    "kind",
    "command_name",
    "name",
    "name_set",
    "home",
    "invoice_number",
    "amount_cents",
    "day",
    "period",
    "version",
    "rule_kind",
    "target",
]
TARGET_NAMES = [
    "page",
    "association_id",
    "period",
    "bank_account_id",
    "packet_id",
    "questionnaire_id",
    "email_id",
    "vendor_id",
    "document_id",
    "round_id",
    "photograph_id",
    "violation_id",
    "question_id",
    "submission_id",
    "architectural_request_id",
    "reserve_plan_id",
]
# The six kinds of rule, written out here.
RULE_KINDS = ("lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox")
# The four kinds of thing the inspections added, and the kinds of them
# that hold a kind of rule.
INSPECTION_KINDS = (
    "inspection_rule",
    "inspection_round",
    "inspection_photograph",
    "violation",
)
WITH_A_RULE_KIND = {"inspection_rule", "violation"}


@pytest.fixture(autouse=True)
def uploads_on(settings: Settings) -> None:
    """Every test here runs on a copy that takes in a photograph, whatever
    the environment says, as the inspections' own tests do."""
    settings.PHOTOGRAPH_UPLOADS = True


def _thing(kind: str, **values: Any) -> dict[str, Any]:
    """A thing as it is sent, every name written out here: a kind, null
    for every value it has not, and no target but the one given."""
    return {
        "kind": kind,
        "command_name": None,
        "name": None,
        "name_set": None,
        "home": None,
        "invoice_number": None,
        "amount_cents": None,
        "day": None,
        "period": None,
        "version": None,
        "rule_kind": None,
        "target": None,
        **values,
    }


def _inspections(association_id: UUID | str, **ids: UUID | str) -> dict[str, Any]:
    """A target of the page `inspections` as it is sent, every name
    written out here: the association, and a round, a photograph in its
    round or a violation. With none of the three it is the association's
    rule lines."""
    return {
        "page": "inspections",
        "association_id": str(association_id),
        "period": None,
        "bank_account_id": None,
        "packet_id": None,
        "questionnaire_id": None,
        "email_id": None,
        "vendor_id": None,
        "document_id": None,
        "round_id": None,
        "photograph_id": None,
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
        "reserve_plan_id": None,
        **{name: str(value) for name, value in ids.items()},
    }


def _entries(client: ApiClient, **query: Any) -> dict[str, dict[str, Any]]:
    """Every entry of the company's log the query selects, by its id: the
    list is paged to its end, and must answer 200 for every page."""
    found: dict[str, dict[str, Any]] = {}
    cursor = None
    while True:
        asked = {"limit": 200, **query}
        if cursor is not None:
            asked["cursor"] = cursor
        response = client.get(AUDIT, asked)
        assert response.status_code == 200, response.content
        body = response.json()
        for entry in body["items"]:
            found[entry["id"]] = entry
        cursor = body["next_cursor"]
        if cursor is None:
            return found


def _insert(
    company_id: UUID, command_name: str, payload: Any, result: Any = None
) -> str:
    """An entry the test writes itself, as a command that was carried out
    leaves one, and its id: with no key, or, where a result is given,
    under a key of its own with that result stored for it. The company
    must be set."""
    key = uuid4().hex
    entry = AuditEntry.objects.create(
        company_id=company_id,
        actor_type="system",
        actor_id=None,
        command_name=command_name,
        payload=payload,
        outcome="executed",
        idempotency_key=None if result is None else key,
        request_id=uuid4(),
    )
    if result is not None:
        CommandResult.objects.create(
            company_id=company_id,
            idempotency_key=key,
            command_name=command_name,
            payload_sha256="0" * 64,
            actor_type="system",
            actor_id=None,
            outcome="executed",
            result=result,
            audit_id=entry.id,
        )
    return str(entry.id)


def _statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


def _did(name: str, payload: Any, actor: Actor) -> CommandOutcome:
    """Run a command that the test needs to succeed, and return how it
    ended: the outcome holds the id of the entry the call wrote."""
    outcome = run_command(name, payload, actor)
    assert outcome.outcome == "executed", (name, outcome)
    assert outcome.audit_id is not None and outcome.result is not None
    return outcome


def _add(
    actor: Actor, round_id: UUID | str, unit_id: UUID | str, content: bytes
) -> CommandOutcome:
    """Call `add_inspection_photograph` with the bytes beside the call,
    and return how it ended, whatever that is."""
    with beside(content):
        return run_command(ADD, add_payload(round_id, unit_id, content), actor)


def _home(world: World, label: str, association_id: UUID | None = None) -> UUID:
    """A new home of that label, in the world's first association unless
    another is named."""
    result = executed(
        "create_unit",
        {
            "association_id": str(association_id or world.association_id),
            "label": label,
            "street": f"{world.number()} Thing Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        world.admin,
    )
    return UUID(result["unit_id"])


def _rule_payload(
    association_id: UUID, document_id: UUID, kind: str = LAWN
) -> dict[str, Any]:
    """A payload `record_inspection_rule` accepts for a kind that names no
    pickup day."""
    return {
        "association_id": str(association_id),
        "kind": kind,
        "document_id": str(document_id),
        "section_number": "1",
        "pickup_weekday": None,
        "in_force": True,
    }


def _proposals(client: ApiClient, association_id: UUID) -> dict[str, dict[str, Any]]:
    """The proposals of an association that wait on Work, by their
    command's name. No command is proposed twice where this is asked."""
    shown = items_of(queue(client, association_id=str(association_id)), "proposal")
    by_title = {entry["title"]: entry for entry in shown}
    assert len(by_title) == len(shown)
    return by_title


def test_the_table_holds_the_seven_rules_and_what_came_with_them() -> None:
    """protects=the spec's paragraph Things and work rule 2: each of the
    seven commands has a rule of its own for what its call names, so that
    no row of Work or of the Audit log shows one of them by its phrase
    alone, and the kinds, the page, the value and the three ids the rules
    need are the ones the spec states;
    fails_when=one of the seven has no rule, is listed as naming nothing
    or as a decision, two of the seven share one rule, the sixteenth to
    the nineteenth kinds of a thing are others than the four written out
    here, the tenth page is not `inspections`, a kind of rule is another
    than the six, or the names of a thing or of a target are others
    than the twelve and the fifteen written out here;
    no_claim=the table and the types are read, and no call is made: what
    each rule gives is in the tests below. That the table holds every
    registered command is held by server/work/tests/test_things.py.
    """
    assert set(COMMANDS) == {
        "record_inspection_rule",
        "start_inspection_round",
        "add_inspection_photograph",
        "withdraw_inspection_photograph",
        "record_inspection_finding",
        "make_violation_notice",
        "close_violation",
    }
    assert set(COMMANDS) <= set(things.RULES)
    assert not set(COMMANDS) & set(things.NO_THING)
    assert not set(COMMANDS) & set(things.DECISIONS)
    # Seven rules for the seven.
    assert len({things.RULES[name] for name in COMMANDS}) == 7
    assert get_args(things.ThingKind)[15:19] == INSPECTION_KINDS
    assert get_args(things.ThingPage)[9] == "inspections"
    assert get_args(things.RuleKind) == RULE_KINDS
    assert list(things.ThingOut.model_fields) == THING_NAMES
    assert list(things.ThingTargetOut.model_fields) == TARGET_NAMES
    # `rule_kind` is one of the six kinds or null, and nothing else.
    (kinds, none) = get_args(things.ThingOut.model_fields["rule_kind"].annotation)
    assert get_args(kinds) == RULE_KINDS
    assert none is type(None)


@pytest.mark.django_db
def test_an_entry_of_each_of_the_seven_names_what_the_table_states(
    world: World,
) -> None:
    """protects=the spec's table of Things and work rules 4 and 10: an
    entry of the Audit log of each of the seven commands names what the
    command touched, with the values and the target the table states, so
    that a reader of the log is led to the rule lines, the round, the
    photograph or the violation;
    fails_when=for an entry of one of the seven that was carried out the
    kind, a value or the target is another than the table states for the
    rows this test made: as a rule line with no kind or no document's
    title, a round with no day or another target than itself, a photograph
    with another target than itself in its round, a withdrawal with a
    target, a finding that leads to its photograph or to its round and not
    to the violation it opened, a notice with the round's day and not its
    own, or a closing with a day or with its photograph as the target; one
    of the seven has no entry here; an entry of `add_inspection_photograph`
    that the handler refused as a duplicate names another target than the
    round, or loses its home or its day; an entry refused as not valid,
    by the command or by the endpoint that takes a file, names anything;
    a thing or a target holds other names than the twelve and the fifteen;
    or a thing of the log holds a `rule_kind` that is none of the six,
    or one for a kind of thing that has none;
    no_claim=one home of the fixture's first association, two rounds, and
    one entry of each command made by the admin or, for a photograph and a
    notice, by the system actor, which alone adds a file the company does
    not hold and is held to no draft; what a proposal names is the next
    test's, and a withdrawn photograph's entries the test after it.
    """
    company = world.company
    association_id = world.association_id
    unit_id = company.unit_ids[0]
    admin = world.admin
    by_system = system(world)
    # The entry each command left, by the command's name.
    ids: dict[str, str] = {}

    def did(name: str, payload: Any, actor: Actor = admin) -> dict[str, Any]:
        """Carry a command out, and keep the id of the entry it wrote."""
        outcome = _did(name, payload, actor)
        assert name not in ids, name
        ids[name] = str(outcome.audit_id)
        assert outcome.result is not None
        return outcome.result

    # A rule line for the lawn, which cites the fixture's declaration, and
    # one for trash containers beside it.
    did(RULE, _rule_payload(association_id, company.document_id))
    of_trash = _did(
        RULE,
        {
            **_rule_payload(association_id, company.document_id, "trash_containers"),
            "pickup_weekday": 3,
        },
        admin,
    )
    february = did(
        ROUND, {"association_id": str(association_id), "walked_on": FEBRUARY}
    )["round_id"]
    # A photograph of the fixture's home, 101. The same file once more is
    # refused by the handler, and a payload that names no byte is not
    # valid.
    seen = png(tail=b"February")
    carried_out = _add(by_system, february, unit_id, seen)
    assert carried_out.outcome == "executed", carried_out
    assert carried_out.result is not None
    ids[ADD] = str(carried_out.audit_id)
    photograph_id = carried_out.result["photograph_id"]
    duplicate = _add(by_system, february, unit_id, seen)
    assert (duplicate.outcome, duplicate.error_code) == (
        "rejected_invalid",
        "duplicate",
    )
    with beside(seen):
        not_valid = run_command(
            ADD, {**add_payload(february, unit_id, seen), "byte_count": 0}, by_system
        )
    assert (not_valid.outcome, not_valid.error_code) == (
        "rejected_invalid",
        "validation_error",
    )
    violation_id = did(
        FINDING,
        {
            "photograph_id": photograph_id,
            "kind": LAWN,
            "observation": "The front lawn has not been mowed.",
        },
    )["violation_id"]
    did(
        NOTICE,
        {
            "violation_id": violation_id,
            "notice_date": "2025-02-14",
            "cure_by": "2025-02-28",
        },
        by_system,
    )
    # A second notice of that violation, dated six days later.
    second_notice = _did(
        NOTICE,
        {
            "violation_id": violation_id,
            "notice_date": "2025-02-20",
            "cure_by": "2025-03-06",
        },
        by_system,
    )
    # March: a photograph that shows it put right, and one added by
    # mistake, which is withdrawn.
    march = start_round(world, MARCH)
    later = _add(by_system, march, unit_id, png(tail=b"March"))
    assert later.outcome == "executed" and later.result is not None
    did(
        CLOSE,
        {
            "violation_id": violation_id,
            "reason": "cured",
            "photograph_id": later.result["photograph_id"],
            "note": "",
        },
    )
    mistaken = _add(by_system, march, unit_id, png(tail=b"A mistake"))
    assert mistaken.outcome == "executed" and mistaken.result is not None
    did(
        WITHDRAW,
        {
            "photograph_id": mistaken.result["photograph_id"],
            "why": "Added to the wrong round.",
        },
    )
    # A body the endpoint that takes a file refuses as not valid: a
    # `round_id` that is no id. Its entry is the command's, with the
    # payload `{}`.
    refused = world.client("manager").post(
        UPLOAD,
        {
            "idempotency_key": uuid4().hex,
            "round_id": "not-an-id",
            "unit_id": str(unit_id),
            "image_base64": base64.b64encode(seen).decode(),
        },
    )
    assert refused.status_code == 422, refused.content
    set_company(company.id)
    (of_body,) = AuditEntry.objects.filter(command_name=ADD, actor_type="staff")
    assert (of_body.outcome, of_body.error_code, of_body.payload) == (
        "rejected_invalid",
        "validation_error",
        {},
    )

    entries = _entries(world.client("read_only"))
    set_company(company.id)

    # The table, row by row, each thing written out with its target.
    expected: dict[str, dict[str, Any]] = {
        RULE: {
            "kind": "inspection_rule",
            "command_name": None,
            "name": "Declaration of Alder Association 1",
            "name_set": None,
            "home": None,
            "invoice_number": None,
            "amount_cents": None,
            "day": None,
            "period": None,
            "version": None,
            "rule_kind": "lawn",
            # The association's rule lines: none of the three ids.
            "target": {
                "page": "inspections",
                "association_id": str(association_id),
                "period": None,
                "bank_account_id": None,
                "packet_id": None,
                "questionnaire_id": None,
                "email_id": None,
                "vendor_id": None,
                "document_id": None,
                "round_id": None,
                "photograph_id": None,
                "violation_id": None,
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
                "reserve_plan_id": None,
            },
        },
        ROUND: {
            "kind": "inspection_round",
            "command_name": None,
            "name": None,
            "name_set": None,
            "home": None,
            "invoice_number": None,
            "amount_cents": None,
            "day": "2025-02-12",
            "period": None,
            "version": None,
            "rule_kind": None,
            # The round.
            "target": {
                "page": "inspections",
                "association_id": str(association_id),
                "period": None,
                "bank_account_id": None,
                "packet_id": None,
                "questionnaire_id": None,
                "email_id": None,
                "vendor_id": None,
                "document_id": None,
                "round_id": february,
                "photograph_id": None,
                "violation_id": None,
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
                "reserve_plan_id": None,
            },
        },
        ADD: {
            "kind": "inspection_photograph",
            "command_name": None,
            "name": None,
            "name_set": None,
            "home": "101",
            "invoice_number": None,
            "amount_cents": None,
            "day": "2025-02-12",
            "period": None,
            "version": None,
            "rule_kind": None,
            # The photograph in its round.
            "target": {
                "page": "inspections",
                "association_id": str(association_id),
                "period": None,
                "bank_account_id": None,
                "packet_id": None,
                "questionnaire_id": None,
                "email_id": None,
                "vendor_id": None,
                "document_id": None,
                "round_id": february,
                "photograph_id": photograph_id,
                "violation_id": None,
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
                "reserve_plan_id": None,
            },
        },
        WITHDRAW: {
            "kind": "inspection_photograph",
            "command_name": None,
            "name": None,
            "name_set": None,
            "home": "101",
            "invoice_number": None,
            "amount_cents": None,
            # The day of the round the withdrawn photograph was in.
            "day": "2025-03-12",
            "period": None,
            "version": None,
            "rule_kind": None,
            "target": None,
        },
        FINDING: {
            "kind": "violation",
            "command_name": None,
            "name": None,
            "name_set": None,
            "home": "101",
            "invoice_number": None,
            "amount_cents": None,
            # The round's day.
            "day": "2025-02-12",
            "period": None,
            "version": None,
            "rule_kind": "lawn",
            # The violation the finding opened.
            "target": {
                "page": "inspections",
                "association_id": str(association_id),
                "period": None,
                "bank_account_id": None,
                "packet_id": None,
                "questionnaire_id": None,
                "email_id": None,
                "vendor_id": None,
                "document_id": None,
                "round_id": None,
                "photograph_id": None,
                "violation_id": violation_id,
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
                "reserve_plan_id": None,
            },
        },
        NOTICE: {
            "kind": "violation",
            "command_name": None,
            "name": None,
            "name_set": None,
            "home": "101",
            "invoice_number": None,
            "amount_cents": None,
            # The notice's day, and not the round's.
            "day": "2025-02-14",
            "period": None,
            "version": None,
            "rule_kind": "lawn",
            "target": {
                "page": "inspections",
                "association_id": str(association_id),
                "period": None,
                "bank_account_id": None,
                "packet_id": None,
                "questionnaire_id": None,
                "email_id": None,
                "vendor_id": None,
                "document_id": None,
                "round_id": None,
                "photograph_id": None,
                "violation_id": violation_id,
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
                "reserve_plan_id": None,
            },
        },
        CLOSE: {
            "kind": "violation",
            "command_name": None,
            "name": None,
            "name_set": None,
            "home": "101",
            "invoice_number": None,
            "amount_cents": None,
            "day": None,
            "period": None,
            "version": None,
            "rule_kind": "lawn",
            # The violation, and not the photograph that shows it put right.
            "target": {
                "page": "inspections",
                "association_id": str(association_id),
                "period": None,
                "bank_account_id": None,
                "packet_id": None,
                "questionnaire_id": None,
                "email_id": None,
                "vendor_id": None,
                "document_id": None,
                "round_id": None,
                "photograph_id": None,
                "violation_id": violation_id,
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
                "reserve_plan_id": None,
            },
        },
    }
    # Every one of the seven has an entry here, and no other name.
    assert set(ids) == set(expected) == set(COMMANDS)
    for name, entry_id in ids.items():
        entry = entries[entry_id]
        assert (entry["command_name"], entry["outcome"]) == (name, "executed")
        assert entry["thing"] == expected[name], name
        # The names of a thing and of a target, as they are sent.
        assert list(entry["thing"]) == THING_NAMES, name
        if entry["thing"]["target"] is not None:
            assert list(entry["thing"]["target"]) == TARGET_NAMES, name
    # The four kinds, each held by an entry here.
    assert {named["kind"] for named in expected.values()} == set(INSPECTION_KINDS)
    # The helpers of this file write the same things.
    assert expected[FINDING] == _thing(
        "violation",
        rule_kind="lawn",
        home="101",
        day="2025-02-12",
        target=_inspections(association_id, violation_id=violation_id),
    )

    # A rule line of another kind reads apart by its kind, and two notices
    # of one violation by their days.
    assert entries[str(of_trash.audit_id)]["thing"] == {
        **expected[RULE],
        "rule_kind": "trash_containers",
    }
    assert entries[str(second_notice.audit_id)]["thing"] == {
        **expected[NOTICE],
        "day": "2025-02-20",
    }
    # A call the handler refused, a duplicate: the home and the day, and
    # the round as its target, since no photograph was made.
    assert entries[str(duplicate.audit_id)]["thing"] == {
        **expected[ADD],
        "target": _inspections(association_id, round_id=february),
    }
    # A call refused as not valid names nothing at all, as every such
    # entry: the command's own, and the body the endpoint refused.
    assert entries[str(not_valid.audit_id)]["thing"] is None
    assert entries[str(of_body.id)]["thing"] is None
    assert entries[str(of_body.id)]["payload"] == {}

    # `rule_kind` is one of the six kinds or null, in every thing of the
    # log, and only a rule line and a violation hold one.
    held = [entry["thing"] for entry in entries.values() if entry["thing"]]
    assert len(held) > 20
    for named in held:
        assert named["rule_kind"] in (None, *RULE_KINDS), named
        if named["rule_kind"] is not None:
            assert named["kind"] in WITH_A_RULE_KIND, named
    assert {named["rule_kind"] for named in held} == {None, "lawn", "trash_containers"}


@pytest.mark.django_db
def test_a_withdrawn_photograph_has_no_target_and_is_still_named(world: World) -> None:
    """protects=the spec's table of Things, the withdrawal of a photograph
    and acceptance criterion 11: once a photograph is withdrawn it is
    shown to nobody, so the entry of the Audit log that added it links
    nowhere, and still names its home and its day;
    fails_when=the entry that added a photograph has no target while the
    photograph stands; after the withdrawal that entry, the withdrawal's
    own entry, or a proposal of a finding on that photograph and the
    entry that proposed it holds a target, or loses the home or the day;
    or the same file added again for that home, a new photograph, has no
    target of its own or the first one's;
    no_claim=one home and one round; the photograph is added by the system
    actor and withdrawn by the admin. The first proposal is rejected
    before the withdrawal, since a waiting proposal stops one
    (docs/specs/m4-7-2-photograph-reading.md), and the proposal that is
    held after the withdrawal is one the agent made on the photograph when
    it was already withdrawn; the entry held is still the first
    proposal's. That a withdrawal while a proposal waits is refused as
    `in_use` is held by
    `inspections/tests/test_withdraw.py::test_a_photograph_that_a_waiting_proposal_names_stays`.
    That the photograph's own reading, its image and the round's list no
    longer hold it is held by the inspections' tests.
    """
    company = world.company
    association_id = world.association_id
    unit_id = _home(world, "T-31")
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    content = png(tail=b"By mistake")
    first = _add(system(world), february, unit_id, content)
    assert first.outcome == "executed" and first.result is not None
    photograph_id = first.result["photograph_id"]
    # The agent proposes a finding on it, which waits.
    proposed = run_command(
        FINDING,
        {
            "photograph_id": photograph_id,
            "kind": LAWN,
            "observation": "The front lawn has not been mowed.",
        },
        world.agent,
    )
    assert proposed.outcome == "proposed", proposed
    client = world.client("read_only")

    in_its_round = _inspections(
        association_id, round_id=february, photograph_id=photograph_id
    )
    of_photograph = _thing("inspection_photograph", home="T-31", day="2025-02-12")
    of_finding = _thing("violation", rule_kind="lawn", home="T-31", day="2025-02-12")

    # While the photograph stands, each leads to it.
    entries = _entries(client)
    assert entries[str(first.audit_id)]["thing"] == {
        **of_photograph,
        "target": in_its_round,
    }
    assert entries[str(proposed.audit_id)]["thing"] == {
        **of_finding,
        "target": in_its_round,
    }
    assert _proposals(client, association_id)[FINDING]["thing"] == {
        **of_finding,
        "target": in_its_round,
    }

    # A photograph that a waiting proposal names is not withdrawn
    # (docs/specs/m4-7-2-photograph-reading.md), so a person rejects the
    # proposal first.
    set_company(company.id)
    assert proposed.result is not None
    _did(
        "reject_proposal", {"proposal_id": proposed.result["proposal_id"]}, world.admin
    )
    withdrawn = _did(
        WITHDRAW,
        {"photograph_id": photograph_id, "why": "Of another home."},
        world.admin,
    )
    # The agent proposes the same finding once more, on the photograph that
    # is withdrawn by now: a proposal is taken before any handler runs, so
    # it waits.
    proposed_again = run_command(
        FINDING,
        {
            "photograph_id": photograph_id,
            "kind": LAWN,
            "observation": "The front lawn has not been mowed.",
        },
        world.agent,
    )
    assert proposed_again.outcome == "proposed", proposed_again

    # Withdrawn: the home and the day still, and no target anywhere.
    entries = _entries(client)
    assert entries[str(first.audit_id)]["thing"] == of_photograph
    assert entries[str(withdrawn.audit_id)]["thing"] == of_photograph
    assert entries[str(proposed.audit_id)]["thing"] == of_finding
    assert _proposals(client, association_id)[FINDING]["thing"] == of_finding
    assert of_photograph["target"] is None and of_finding["target"] is None

    # The same file for the same home once more is a new photograph, which
    # leads to itself; the first one's entry still leads nowhere.
    set_company(company.id)
    again = _add(system(world), february, unit_id, content)
    assert again.outcome == "executed" and again.result is not None
    assert again.result["photograph_id"] != photograph_id
    entries = _entries(client)
    assert entries[str(again.audit_id)]["thing"] == {
        **of_photograph,
        "target": _inspections(
            association_id,
            round_id=february,
            photograph_id=again.result["photograph_id"],
        ),
    }
    assert entries[str(first.audit_id)]["thing"] == of_photograph


@pytest.mark.django_db
def test_a_proposal_of_each_of_the_six_reads_as_its_entry_reads(world: World) -> None:
    """protects=the spec's table of Things and work rules 4, 9 and 10: a
    proposal of one of the six commands an agent may propose says on Work
    what it would act on, by the one rule, as its entries read in the
    Audit log, but for what the table says differs: a finding that waits
    leads to its photograph in its round, where it is decided, and one
    that was carried out to the violation it opened;
    fails_when=an agent's call of one of the six ends anything but
    `proposed`; its proposal on Work has no thing, or another kind, value
    or target than the table states: as a finding that leads to its round
    alone or to no page, a notice or a closing that does not lead to the
    violation, a withdrawal with a target, or a round, which is not
    started, with one; the entry that proposed it holds another thing than
    the proposal; an approval's entry does not name the command with what
    the proposal named and, for a finding and a round, the violation and
    the round the approval made; a rejection's entry names another thing;
    a notice a person makes for the same violation and days reads
    otherwise than the proposal of it; a thing on Work holds other names
    than the twelve; or an agent's call of `add_inspection_photograph`
    ends anything but `denied_permission`, or leaves a proposal;
    no_claim=the fixture's agent proposes at the default level, for rows
    two people made here. `add_inspection_photograph` can never be
    proposed, since a proposal cannot hold bytes, so it has no proposal to
    read, and what its denied call names is not held. The table states no
    target for a round that is proposed: none is held here, since no round
    is started yet, as a packet that is not made has no page. The entry an
    approval writes for the stored command has no result of its own (work
    rule 10) and is not held here: the approval's own entry is.
    """
    company = world.company
    association_id = world.association_id
    admin, manager = world.admin, world.actors["manager"]
    by_system = system(world)
    # What people recorded: a lawn rule line, a round of February, the
    # fixture's home 101 seen with a lawn not mown, a second home with a
    # photograph and no finding, and one more photograph of 101.
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    first = _add(by_system, february, company.unit_ids[0], png(tail=b"101"))
    assert first.outcome == "executed" and first.result is not None
    violation_id = record_finding(world, UUID(first.result["photograph_id"]))[
        "violation_id"
    ]
    second_home = _home(world, "T-22")
    second = _add(by_system, february, second_home, png(tail=b"T-22"))
    assert second.outcome == "executed" and second.result is not None
    spare = _add(by_system, february, company.unit_ids[0], png(tail=b"Spare"))
    assert spare.outcome == "executed" and spare.result is not None

    notice = {
        "violation_id": violation_id,
        "notice_date": "2025-02-14",
        "cure_by": "2025-02-28",
    }
    payloads: dict[str, dict[str, Any]] = {
        RULE: _rule_payload(association_id, company.document_id, "vehicles"),
        ROUND: {"association_id": str(association_id), "walked_on": MARCH},
        WITHDRAW: {
            "photograph_id": spare.result["photograph_id"],
            "why": "Two of one home.",
        },
        FINDING: {
            "photograph_id": second.result["photograph_id"],
            "kind": LAWN,
            "observation": "Weeds stand above the door's sill.",
        },
        NOTICE: notice,
        CLOSE: {
            "violation_id": violation_id,
            "reason": "withdrawn",
            "note": "Recorded by mistake.",
        },
    }
    assert set(payloads) == set(PROPOSED_ONLY)
    # Each one's proposal, and the entry that proposed it.
    proposal_ids: dict[str, str] = {}
    proposing: dict[str, str] = {}
    for name, payload in payloads.items():
        outcome = run_command(name, payload, world.agent)
        assert outcome.outcome == "proposed", (name, outcome)
        assert outcome.result is not None
        proposal_ids[name] = outcome.result["proposal_id"]
        proposing[name] = str(outcome.audit_id)
    # The seventh can never be proposed: an agent's call is denied, and
    # leaves no proposal.
    denied = _add(world.agent, february, second_home, png(tail=b"An agent's"))
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert not Proposal.objects.filter(command_name=ADD).exists()

    # What each proposal names, by the table.
    of_violation = _inspections(association_id, violation_id=violation_id)
    expected = {
        RULE: _thing(
            "inspection_rule",
            name=DECLARATION,
            rule_kind="vehicles",
            target=_inspections(association_id),
        ),
        # A round that is not started has no page yet.
        ROUND: _thing("inspection_round", day="2025-03-12"),
        WITHDRAW: _thing("inspection_photograph", home="101", day="2025-02-12"),
        # The photograph in its round: a finding is decided there.
        FINDING: _thing(
            "violation",
            rule_kind="lawn",
            home="T-22",
            day="2025-02-12",
            target=_inspections(
                association_id,
                round_id=february,
                photograph_id=second.result["photograph_id"],
            ),
        ),
        NOTICE: _thing(
            "violation",
            rule_kind="lawn",
            home="101",
            day="2025-02-14",
            target=of_violation,
        ),
        CLOSE: _thing("violation", rule_kind="lawn", home="101", target=of_violation),
    }
    # Written out once, so that the helpers are not taken at their word.
    assert expected[FINDING] == {
        "kind": "violation",
        "command_name": None,
        "name": None,
        "name_set": None,
        "home": "T-22",
        "invoice_number": None,
        "amount_cents": None,
        "day": "2025-02-12",
        "period": None,
        "version": None,
        "rule_kind": "lawn",
        "target": {
            "page": "inspections",
            "association_id": str(association_id),
            "period": None,
            "bank_account_id": None,
            "packet_id": None,
            "questionnaire_id": None,
            "email_id": None,
            "vendor_id": None,
            "document_id": None,
            "round_id": str(february),
            "photograph_id": second.result["photograph_id"],
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
            "reserve_plan_id": None,
        },
    }

    client = world.client("read_only")
    on_work = _proposals(client, association_id)
    entries = _entries(client)
    set_company(company.id)
    assert set(on_work) == set(PROPOSED_ONLY)
    for name in PROPOSED_ONLY:
        assert on_work[name]["thing"] == expected[name], name
        assert list(on_work[name]["thing"]) == THING_NAMES, name
        # The entry that proposed it reads as the proposal reads.
        in_the_log = entries[proposing[name]]
        assert in_the_log["outcome"] == "proposed"
        assert in_the_log["thing"] == on_work[name]["thing"], name

    # Decided. An approval's entry names the command and what the proposal
    # named, and, where the command made a row, that row: the violation a
    # finding opened and the round that was started. A rejection's entry
    # names what the proposal named.
    def approved(name: str) -> CommandOutcome:
        return _did("approve_proposal", {"proposal_id": proposal_ids[name]}, manager)

    of_finding = approved(FINDING)
    of_round = approved(ROUND)
    of_rule = approved(RULE)
    of_withdrawal = approved(WITHDRAW)
    rejected = _did("reject_proposal", {"proposal_id": proposal_ids[CLOSE]}, admin)
    # A notice a person makes for the same violation and the same days, as
    # the system actor, which is held to no draft.
    by_a_person = _did(NOTICE, notice, by_system)
    assert of_finding.result is not None and of_round.result is not None
    opened = of_finding.result["result"]["violation_id"]
    started = of_round.result["result"]["round_id"]
    assert opened != violation_id

    entries = _entries(client)
    set_company(company.id)
    assert entries[str(of_finding.audit_id)]["thing"] == {
        **expected[FINDING],
        "command_name": FINDING,
        "target": _inspections(association_id, violation_id=opened),
    }
    assert entries[str(of_round.audit_id)]["thing"] == {
        **expected[ROUND],
        "command_name": ROUND,
        "target": _inspections(association_id, round_id=started),
    }
    assert entries[str(of_rule.audit_id)]["thing"] == {
        **expected[RULE],
        "command_name": RULE,
    }
    assert entries[str(of_withdrawal.audit_id)]["thing"] == {
        **expected[WITHDRAW],
        "command_name": WITHDRAW,
    }
    assert entries[str(rejected.audit_id)]["thing"] == {
        **expected[CLOSE],
        "command_name": CLOSE,
    }
    assert entries[str(by_a_person.audit_id)]["thing"] == expected[NOTICE]
    # The proposal of the notice still waits, and reads as it read.
    assert _proposals(client, association_id)[NOTICE]["thing"] == expected[NOTICE]


@pytest.mark.django_db
def test_nothing_crosses_the_fence_and_nothing_is_guessed(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=the spec's paragraph Things and work rules 7 and 10: an
    entry of one of the seven names a home, a round's day, a document's
    title, a violation's kind or a page only for a row that was read
    inside the company's fence, and an id of a payload or of a stored
    result is never sent on unread;
    fails_when=an entry whose payload names another company's round,
    photograph, violation, home or document names that row's home, day,
    name or kind, or holds a target that names it; an entry whose stored
    result names another company's round, photograph or violation holds a
    target; an entry whose payload names both a row of this company and
    one of the other loses what this company's row gives; an id that is
    no id, a number, a missing key or a payload that is no object names
    anything or fails the log; a kind that is none of the six is sent
    as a `rule_kind`; an id, a label or a title of the other company
    stands anywhere in a thing of this company's log; an entry written
    here for this company's own rows names another thing than the table
    states; or the other company's own entries name anything but its own
    rows;
    no_claim=two companies, each with a home, a rule line, a round, a
    photograph and a violation. The entries that name another company's
    row are of two kinds: a real call, which ends `not_found`, and an
    entry the test writes itself as carried out, some with a result
    stored for them, which no command of the product leaves. A value a
    payload states itself, a kind of rule or a day, is the payload's own
    and is named whatever rows it names. The readings' own fence is the
    inspections' test of the tables.
    """
    a, b = world.company, two_companies.b
    admin = world.admin
    by_system = system(world)
    ours_id, theirs_id = a.association_ids[0], b.association_ids[0]

    # The other company's rows: a home, a lawn rule line that cites its
    # declaration, a round, a photograph and the violation a finding
    # opened.
    theirs = build_world(b)
    their_home = _home(theirs, "B-9")
    record_rule(theirs, LAWN)
    their_round = start_round(theirs, FEBRUARY)
    their_file = png(tail=b"Theirs")
    of_theirs = _add(system(theirs), their_round, their_home, their_file)
    assert of_theirs.outcome == "executed" and of_theirs.result is not None
    their_photograph = of_theirs.result["photograph_id"]
    their_violation = record_finding(theirs, UUID(their_photograph))["violation_id"]
    # This company's rows, the same.
    set_company(a.id)
    our_home = _home(world, "A-7")
    record_rule(world, LAWN)
    our_round = start_round(world, FEBRUARY)
    our_file = png(tail=b"Ours")
    of_ours = _add(by_system, our_round, our_home, our_file)
    assert of_ours.outcome == "executed" and of_ours.result is not None
    our_photograph = of_ours.result["photograph_id"]
    our_violation = record_finding(world, UUID(our_photograph))["violation_id"]

    observation = {"kind": LAWN, "observation": "The front lawn has not been mowed."}
    days = {"notice_date": "2025-02-14", "cure_by": "2025-02-28"}
    at_our_rules = _inspections(ours_id)
    at_our_round = _inspections(ours_id, round_id=our_round)
    at_our_photograph = _inspections(
        ours_id, round_id=our_round, photograph_id=our_photograph
    )
    at_our_violation = _inspections(ours_id, violation_id=our_violation)

    # Real calls that name the other company's row: each ends `not_found`.
    called = [
        (
            run_command(RULE, _rule_payload(ours_id, b.document_id), admin),
            # The kind is the payload's own, and the rule lines are this
            # company's association's: no title.
            _thing("inspection_rule", rule_kind="lawn", target=at_our_rules),
        ),
        (
            run_command(
                ROUND, {"association_id": str(theirs_id), "walked_on": MARCH}, admin
            ),
            _thing("inspection_round", day="2025-03-12"),
        ),
        (
            _add(by_system, their_round, our_home, our_file),
            # This company's home, and no day of the other's round.
            _thing("inspection_photograph", home="A-7"),
        ),
        (
            run_command(
                WITHDRAW, {"photograph_id": their_photograph, "why": "Not ours."}, admin
            ),
            None,
        ),
        (
            run_command(
                FINDING, {"photograph_id": their_photograph, **observation}, admin
            ),
            _thing("violation", rule_kind="lawn"),
        ),
        (
            run_command(NOTICE, {"violation_id": their_violation, **days}, by_system),
            # The day the payload states, and nothing of the violation.
            _thing("violation", day="2025-02-14"),
        ),
        (
            run_command(
                CLOSE,
                {
                    "violation_id": their_violation,
                    "reason": "withdrawn",
                    "note": "Not ours.",
                },
                admin,
            ),
            None,
        ),
    ]
    for outcome, _ in called:
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "not_found",
        ), outcome

    # Entries the test writes itself, as carried out: a payload, the
    # result stored for it where there is one, and what the entry names.
    written: list[tuple[str, Any, Any, dict[str, Any] | None]] = [
        # --- The other company's rows ---
        (
            RULE,
            _rule_payload(theirs_id, a.document_id),
            None,
            # This company's document's title, and no page of the other's
            # association.
            _thing("inspection_rule", name=DECLARATION, rule_kind="lawn"),
        ),
        (
            RULE,
            _rule_payload(theirs_id, b.document_id),
            None,
            _thing("inspection_rule", rule_kind="lawn"),
        ),
        (
            ROUND,
            {"association_id": str(ours_id), "walked_on": MARCH},
            {"round_id": str(their_round)},
            _thing("inspection_round", day="2025-03-12"),
        ),
        (
            ROUND,
            {"association_id": str(theirs_id), "walked_on": MARCH},
            {"round_id": str(their_round)},
            _thing("inspection_round", day="2025-03-12"),
        ),
        (
            ADD,
            add_payload(their_round, their_home, their_file),
            {"photograph_id": their_photograph},
            None,
        ),
        (
            ADD,
            add_payload(our_round, our_home, our_file),
            {"photograph_id": their_photograph},
            # The photograph the result names was not read: no target, and
            # not the round either.
            _thing("inspection_photograph", home="A-7", day="2025-02-12"),
        ),
        (
            ADD,
            add_payload(our_round, their_home, our_file),
            None,
            _thing("inspection_photograph", day="2025-02-12", target=at_our_round),
        ),
        (WITHDRAW, {"photograph_id": their_photograph, "why": "Not ours."}, None, None),
        (
            FINDING,
            {"photograph_id": their_photograph, **observation},
            {"violation_id": their_violation},
            _thing("violation", rule_kind="lawn"),
        ),
        (
            FINDING,
            {"photograph_id": our_photograph, **observation},
            {"violation_id": their_violation},
            # The violation the result names was not read: no target, and
            # not the photograph either.
            _thing("violation", rule_kind="lawn", home="A-7", day="2025-02-12"),
        ),
        (
            NOTICE,
            {"violation_id": their_violation, **days},
            None,
            _thing("violation", day="2025-02-14"),
        ),
        (
            CLOSE,
            {
                "violation_id": their_violation,
                "reason": "cured",
                "photograph_id": their_photograph,
                "note": "",
            },
            None,
            None,
        ),
        # --- An id that is no id, and a kind that is no kind ---
        (WITHDRAW, {"photograph_id": "not-an-id", "why": "No id."}, None, None),
        (WITHDRAW, {"photograph_id": 7, "why": "A number."}, None, None),
        (WITHDRAW, {"why": "No photograph named."}, None, None),
        (CLOSE, {"violation_id": "not-an-id", "reason": "withdrawn"}, None, None),
        (CLOSE, [our_violation], None, None),
        (CLOSE, our_violation, None, None),
        (NOTICE, {"violation_id": None, "notice_date": "soon"}, None, None),
        (
            ROUND,
            {"association_id": str(ours_id), "walked_on": "2025-02-30"},
            {"round_id": "not-an-id"},
            None,
        ),
        (
            ADD,
            {"round_id": 7, "unit_id": "not-an-id"},
            {"photograph_id": 7},
            None,
        ),
        (FINDING, {"photograph_id": "not-an-id", "kind": "fences"}, None, None),
        (RULE, {"association_id": 7, "kind": 3, "document_id": None}, None, None),
        (
            RULE,
            {**_rule_payload(ours_id, a.document_id), "kind": "paint"},
            None,
            # A kind that is none of the six is no `rule_kind`.
            _thing("inspection_rule", name=DECLARATION, target=at_our_rules),
        ),
        (
            FINDING,
            {"photograph_id": our_photograph, "kind": "fences"},
            None,
            _thing("violation", home="A-7", day="2025-02-12", target=at_our_photograph),
        ),
        # --- This company's own rows, so that the rules are seen to
        # answer for an entry written this way ---
        (
            ROUND,
            {"association_id": str(ours_id), "walked_on": FEBRUARY},
            {"round_id": str(our_round)},
            _thing("inspection_round", day="2025-02-12", target=at_our_round),
        ),
        (
            ADD,
            add_payload(our_round, our_home, our_file),
            {"photograph_id": our_photograph},
            _thing(
                "inspection_photograph",
                home="A-7",
                day="2025-02-12",
                target=at_our_photograph,
            ),
        ),
        (
            WITHDRAW,
            {"photograph_id": our_photograph, "why": "Written by the test."},
            None,
            _thing("inspection_photograph", home="A-7", day="2025-02-12"),
        ),
        (
            FINDING,
            {"photograph_id": our_photograph, **observation},
            {"violation_id": our_violation},
            _thing(
                "violation",
                rule_kind="lawn",
                home="A-7",
                day="2025-02-12",
                target=at_our_violation,
            ),
        ),
        (
            NOTICE,
            {"violation_id": our_violation, **days},
            None,
            _thing(
                "violation",
                rule_kind="lawn",
                home="A-7",
                day="2025-02-14",
                target=at_our_violation,
            ),
        ),
        (
            CLOSE,
            {"violation_id": our_violation, "reason": "withdrawn", "note": "A test."},
            None,
            _thing("violation", rule_kind="lawn", home="A-7", target=at_our_violation),
        ),
    ]
    inserted = [
        (_insert(a.id, name, payload, result), named)
        for name, payload, result, named in written
    ]

    # The list answers 200 for every page, whatever a payload holds.
    entries = _entries(world.client("read_only"))
    set_company(a.id)
    for outcome, named in called:
        assert entries[str(outcome.audit_id)]["thing"] == named, outcome
    for (entry_id, named), (name, payload, result, _) in zip(
        inserted, written, strict=True
    ):
        assert entries[entry_id]["thing"] == named, (name, payload, result)
    assert len(called) == 7 and len(inserted) == 31

    # Nothing of the other company stands in a thing of this company's
    # log: no id of its rows, no label of its home and no title of its
    # document.
    all_things = json.dumps([entry["thing"] for entry in entries.values()])
    for row_id in (
        b.id,
        *b.association_ids,
        *b.unit_ids,
        b.document_id,
        their_home,
        their_round,
        their_photograph,
        their_violation,
    ):
        assert str(row_id) not in all_things, row_id
    assert "B-9" not in all_things and "Birch" not in all_things
    # And this company's own rows are named, so the search above could
    # have found one.
    assert str(our_violation) in all_things and "A-7" in all_things

    # The other company reads its own rows, and nothing of this one's.
    their_client = ApiClient()
    assert their_client.login(b.admin_email).status_code == 200
    their_entries = _entries(their_client)
    assert not set(their_entries) & set(entries)
    at_their_violation = _inspections(theirs_id, violation_id=their_violation)
    of_their_commands = {
        RULE: _thing(
            "inspection_rule",
            name="Declaration of Birch Association 1",
            rule_kind="lawn",
            target=_inspections(theirs_id),
        ),
        ROUND: _thing(
            "inspection_round",
            day="2025-02-12",
            target=_inspections(theirs_id, round_id=their_round),
        ),
        ADD: _thing(
            "inspection_photograph",
            home="B-9",
            day="2025-02-12",
            target=_inspections(
                theirs_id, round_id=their_round, photograph_id=their_photograph
            ),
        ),
        FINDING: _thing(
            "violation",
            rule_kind="lawn",
            home="B-9",
            day="2025-02-12",
            target=at_their_violation,
        ),
    }
    for name, named in of_their_commands.items():
        (entry,) = [
            entry for entry in their_entries.values() if entry["command_name"] == name
        ]
        assert entry["thing"] == named, name
    their_things = json.dumps([entry["thing"] for entry in their_entries.values()])
    for row_id in (
        a.id,
        *a.association_ids,
        our_home,
        our_round,
        our_photograph,
        our_violation,
    ):
        assert str(row_id) not in their_things, row_id
    assert "A-7" not in their_things and "Alder" not in their_things


@pytest.mark.django_db
def test_a_page_of_fifty_asks_as_often_as_a_page_of_two(world: World) -> None:
    """protects=the spec's paragraph Things and work rule 6: the Audit
    log's list asks the database the same number of times for a page of
    fifty entries of the inspections' commands as for a page of two, and
    the queue for twenty proposals of them as for two, since each rule
    reaches a home, a round and a violation through rows that are read
    once for a page;
    fails_when=the list sends a statement more for fifty entries than for
    two, as one for each photograph to read its round or its home, or one
    for each violation; a page reads the photographs, the violations, the
    rounds or the homes with more than one statement each; the queue
    sends a statement more for twenty proposals of a finding and a notice
    than for two; or an entry of the fifty names another home, day or
    violation than its own;
    no_claim=eighteen homes of one association in one round, each with a
    photograph, a finding and, but for the last, a notice, recorded home
    by home so that the two newest entries are a photograph's and a
    finding's and so read the same tables as the newest fifty. The counts
    are made inside this test and compared with each other: how many
    statements each reading sends is in the build's notes and is not held
    here, since it moves with every statement another reading gains.
    """
    company = world.company
    association_id = world.association_id
    by_system = system(world)
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    homes = [f"C-{number:02d}" for number in range(1, 19)]
    unit_ids = [_home(world, label) for label in homes]
    # Home by home: the notice of the home before, then this home's
    # photograph and its finding. Each entry's home and violation by the
    # entry's id.
    made: dict[str, tuple[str, str, str | None]] = {}
    photographs: list[str] = []
    violations: list[str] = []
    for number, label in enumerate(homes):
        if violations:
            noticed = _did(
                NOTICE,
                {
                    "violation_id": violations[-1],
                    "notice_date": "2025-02-14",
                    "cure_by": "2025-02-28",
                },
                by_system,
            )
            made[str(noticed.audit_id)] = (NOTICE, homes[number - 1], violations[-1])
        added_ = _add(by_system, february, unit_ids[number], png(tail=label.encode()))
        assert added_.outcome == "executed" and added_.result is not None
        photographs.append(added_.result["photograph_id"])
        made[str(added_.audit_id)] = (ADD, label, None)
        found = _did(
            FINDING,
            {
                "photograph_id": photographs[-1],
                "kind": LAWN,
                "observation": "The front lawn has not been mowed.",
            },
            world.admin,
        )
        assert found.result is not None
        violations.append(found.result["violation_id"])
        made[str(found.audit_id)] = (FINDING, label, violations[-1])
    assert len(made) == 18 + 18 + 17

    client = world.client("read_only")

    def page(limit: int) -> tuple[list[dict[str, Any]], list[str]]:
        """A page of the log, the newest first, and the statements the
        request ran."""
        with CaptureQueriesContext(connection) as captured:
            response = client.get(AUDIT, {"limit": limit})
        assert response.status_code == 200, response.content
        set_company(company.id)
        items: list[dict[str, Any]] = response.json()["items"]
        return items, [entry["sql"] for entry in captured.captured_queries]

    of_two, statements_of_two = page(2)
    of_fifty, statements_of_fifty = page(50)
    assert len(of_two) == 2 and len(of_fifty) == 50
    # The two newest are the last home's finding and its photograph.
    assert [entry["command_name"] for entry in of_two] == [FINDING, ADD]
    # The fifty are the test's own, each naming its own home and, for a
    # finding and a notice, its own violation.
    for entry in of_fifty:
        name, label, violation_id = made[entry["id"]]
        assert entry["command_name"] == name
        assert entry["thing"]["home"] == label, entry["id"]
        if name == ADD:
            assert entry["thing"]["day"] == "2025-02-12"
            assert entry["thing"]["target"]["round_id"] == str(february)
            assert entry["thing"]["target"]["photograph_id"] in photographs
        else:
            assert violation_id is not None
            assert entry["thing"]["target"] == _inspections(
                association_id, violation_id=violation_id
            ), entry["id"]
    assert {entry["command_name"] for entry in of_fifty} == {ADD, FINDING, NOTICE}
    # The three oldest of the fifty-three, the first home's, are not among
    # the fifty.
    assert len({entry["thing"]["home"] for entry in of_fifty}) == 17
    # As many statements for fifty as for two, and each table of the
    # inspections read once for a page.
    assert len(statements_of_fifty) == len(statements_of_two)
    for statements in (statements_of_two, statements_of_fifty):
        for table in (
            'FROM "inspection_photograph"',
            'FROM "violation"',
            'FROM "inspection_round"',
            'FROM "unit"',
        ):
            assert len([sql for sql in statements if table in sql]) == 1, table

    # The queue. Two proposals of the agent's, a finding and a notice, and
    # then eleven of each more: it shows twenty, and asks as often.
    def propose(number: int) -> None:
        for name, payload in (
            (
                FINDING,
                {
                    "photograph_id": photographs[number],
                    "kind": LAWN,
                    "observation": "Weeds stand above the door's sill.",
                },
            ),
            (
                NOTICE,
                {
                    "violation_id": violations[number],
                    "notice_date": "2025-03-14",
                    "cure_by": "2025-03-28",
                },
            ),
        ):
            outcome = run_command(name, payload, world.agent)
            assert outcome.outcome == "proposed", (name, outcome)

    def asked() -> list[str]:
        sent = _statements(client, QUEUE, association_id=str(association_id))
        set_company(company.id)
        return sent

    propose(0)
    with_two = asked()
    for number in range(1, 12):
        propose(number)
    with_twenty = asked()
    shown = items_of(queue(client, association_id=str(association_id)), "proposal")
    assert len(shown) == 20
    assert [entry["title"] for entry in shown] == [FINDING, NOTICE] * 10
    assert [entry["thing"]["home"] for entry in shown] == [
        label for label in homes[:10] for _ in range(2)
    ]
    assert len(with_twenty) == len(with_two)
    for statements in (with_two, with_twenty):
        for table in ('FROM "inspection_photograph"', 'FROM "violation"'):
            assert len([sql for sql in statements if table in sql]) == 1, table
