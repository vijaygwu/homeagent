"""What a call of the three commands of a photograph's reading names
(docs/specs/m4-7-2-photograph-reading.md, "The commands": "Each gains its
rule in `server/audit/things.py`, a thing of the kind
`inspection_photograph` or `violation` as the first piece's"; work rules
4, 6, 7 and 10).

One rule says what a call names, `audit/things.py`: a proposal on Work
and an entry of the Audit log both read it. `log_photograph_reading` and
`record_photograph_looked_at` name their photograph, by its home and the
day its round was walked, and `log_closing_proposal` its violation, by its
kind and its home. Here each of the three rules is held to that, for an
entry and, for the one command an agent can propose, for a proposal.

The things are read over HTTP, as a page reads them: an entry's through
`GET /api/audit` and a proposal's through `GET /api/work/queue`. An entry
is read by the id of the call that made it. Every test is rolled back,
every name is made up, every day is a fixed day, and a picture is bytes
`png()` of the inspections' test support writes out.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World, build_world
from audit import things
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from inspections.tests.readings_support import (
    log_reading,
    propose_closing,
    reading_payload,
)
from inspections.tests.support import (
    LAWN,
    LOG_CLOSING,
    LOG_READING,
    LOOKED_AT,
    READING_COMMANDS,
    WITHDRAW,
    added,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from tenancy.context import set_company
from work.tests.support import (
    item,
    items_of,
    proposed_on,
    queue,
    target,
    thing,
    thing_target,
)

AUDIT = "/api/audit"
FEBRUARY, MARCH = "2025-02-12", "2025-03-12"
ASSOCIATION = "Alder Association 1"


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


def _did(name: str, payload: Any, actor: Actor) -> CommandOutcome:
    """Run a command that the test needs to succeed, and return how it
    ended: the outcome holds the id of the entry the call wrote."""
    outcome = run_command(name, payload, actor)
    assert outcome.outcome == "executed", (name, outcome)
    assert outcome.audit_id is not None and outcome.result is not None
    return outcome


def _home(world: World, label: str) -> UUID:
    """A new home of that label, in the world's first association."""
    result = executed(
        "create_unit",
        {
            "association_id": str(world.association_id),
            "label": label,
            "street": f"{world.number()} Thing Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        world.admin,
    )
    return UUID(result["unit_id"])


def _photograph(world: World, round_id: UUID, unit_id: UUID) -> UUID:
    """A photograph of a home in a round, added by the system actor. Each
    is a file of its own."""
    return added(
        system(world), round_id, unit_id, png(tail=str(world.number()).encode())
    )


def _closing_logged(
    world: World, violation_id: str, photograph_id: UUID, proposal_id: UUID
) -> dict[str, str]:
    """The payload `log_closing_proposal` is carried out with."""
    return {
        "violation_id": violation_id,
        "photograph_id": str(photograph_id),
        "agent_id": str(world.company.agent_id),
        "proposal_id": str(proposal_id),
    }


def _statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


# --- The three rules ----------------------------------------------------------------


@pytest.mark.django_db
def test_a_readings_record_a_proposed_closing_and_a_look_name_their_thing(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=the spec's rules for the three commands in
    `audit/things.py` and work rules 4, 7 and 10: in the Audit log the
    record of a reading and a person's look name the photograph, by its
    home and the day its round was walked, and lead to it in its round,
    and the record of a proposed closing names the violation, by its kind
    and its home, and leads to it;
    fails_when=one of the three commands has no rule in `RULES` or is
    listed as naming nothing; an entry of `log_photograph_reading` or of
    `record_photograph_looked_at` is not a thing of the kind
    `inspection_photograph` with the home's label, the round's day and the
    target of the photograph in its round, or holds a kind of rule or
    another value; an entry of `log_closing_proposal` is not a thing of
    the kind `violation` with the kind of rule, the home's label and the
    target of the violation, or holds a day, a round or a photograph; two
    entries of two photographs read alike; a call whose payload was not
    valid names anything; a call the command refused or one that was
    denied names another thing than its payload's; a look at a photograph
    that is none names anything; or an entry that names a photograph or a
    violation of another company names anything, while the same payload in
    the company whose rows they are is named;
    no_claim=the entries are read as a read-only member reads them. The
    reading's record and the look of one photograph name one thing, and
    are told apart by their phrases, which the screens' tests hold. The
    entries of another company's rows are written by the test itself,
    since no command stores an id it could not read.
    """
    company = world.company
    court = world.association_id
    for name in READING_COMMANDS:
        assert name in things.RULES, name
        assert name not in things.NO_THING, name
    assert READING_COMMANDS == (
        "log_photograph_reading",
        "log_closing_proposal",
        "record_photograph_looked_at",
    )
    record_rule(world, LAWN)
    february, march = start_round(world, FEBRUARY), start_round(world, MARCH)
    first_home, second_home = _home(world, "R-7"), _home(world, "R-8")
    # R-7: a violation of February, and a photograph of March the agent
    # read and found nothing on, from which its closing is proposed.
    violation_id = record_finding(world, _photograph(world, february, first_home))[
        "violation_id"
    ]
    put_right = _photograph(world, march, first_home)
    # R-8: a photograph of March the agent handed to a person, who looked.
    covered = _photograph(world, march, second_home)
    as_system = system(world)

    read = _did(LOG_READING, reading_payload(world, put_right), as_system)
    handed = _did(LOG_READING, reading_payload(world, covered, "declined"), as_system)
    closing = propose_closing(world, violation_id, put_right)
    logged = _did(
        LOG_CLOSING,
        _closing_logged(world, violation_id, put_right, closing),
        as_system,
    )
    looked = _did(
        LOOKED_AT,
        {"photograph_id": str(covered), "note": "The gate was shut."},
        world.admin,
    )
    # Two calls the command itself refuses: a second reading of one
    # photograph and a second record of one closing. And a look at a
    # photograph that is none.
    again = run_command(LOG_READING, reading_payload(world, put_right), as_system)
    twice = run_command(
        LOG_CLOSING, _closing_logged(world, violation_id, put_right, closing), as_system
    )
    at_nothing = run_command(
        LOOKED_AT, {"photograph_id": str(uuid4()), "note": ""}, world.admin
    )
    assert [(one.outcome, one.error_code) for one in (again, twice)] == [
        ("rejected_invalid", "already_read"),
        ("rejected_invalid", "already_proposed"),
    ]
    assert at_nothing.outcome == "rejected_invalid"
    assert at_nothing.error_code != "validation_error"
    # Three calls whose payload is not valid: one of each command.
    not_valid = [
        run_command(LOG_READING, {"photograph_id": str(put_right)}, as_system),
        run_command(LOG_CLOSING, {"violation_id": violation_id}, as_system),
        run_command(LOOKED_AT, {"photograph_id": "no id", "note": ""}, world.admin),
    ]
    assert [(one.outcome, one.error_code) for one in not_valid] == [
        ("rejected_invalid", "validation_error")
    ] * 3
    # A call that is denied: the record of a reading is the system's, and
    # an agent's call of it is refused whatever level is set.
    denied = run_command(
        LOG_READING, reading_payload(world, covered, "declined"), world.agent
    )
    assert denied.outcome == "denied_permission", denied

    def in_march(photograph_id: UUID) -> dict[str, Any]:
        return thing_target(
            "inspections",
            association_id=court,
            round_id=march,
            photograph_id=photograph_id,
        )

    of_put_right = thing(
        "inspection_photograph", home="R-7", day=MARCH, target=in_march(put_right)
    )
    of_covered = thing(
        "inspection_photograph", home="R-8", day=MARCH, target=in_march(covered)
    )
    of_violation = thing(
        "violation",
        rule_kind="lawn",
        home="R-7",
        target=thing_target(
            "inspections", association_id=court, violation_id=violation_id
        ),
    )
    client = world.client("read_only")
    entries = _entries(client)

    def named(outcome: CommandOutcome) -> Any:
        entry = entries[str(outcome.audit_id)]
        assert (entry["association_id"], entry["association_name"]) == (
            str(court),
            ASSOCIATION,
        )
        return entry["thing"]

    assert named(read) == of_put_right
    assert named(handed) == of_covered
    assert named(looked) == of_covered
    assert named(logged) == of_violation
    # Written out once, so that the helpers are not taken at their word.
    assert named(read) == {
        "kind": "inspection_photograph",
        "command_name": None,
        "name": None,
        "name_set": None,
        "home": "R-7",
        "invoice_number": None,
        "amount_cents": None,
        "day": "2025-03-12",
        "period": None,
        "version": None,
        "rule_kind": None,
        "target": {
            "page": "inspections",
            "association_id": str(court),
            "period": None,
            "bank_account_id": None,
            "packet_id": None,
            "questionnaire_id": None,
            "email_id": None,
            "vendor_id": None,
            "document_id": None,
            "round_id": str(march),
            "photograph_id": str(put_right),
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
            "reserve_plan_id": None,
        },
    }
    assert named(logged)["target"]["violation_id"] == violation_id
    assert named(logged)["day"] is None
    # Two photographs read apart, by the home and by the target.
    assert of_put_right != of_covered
    # A payload that was not valid names nothing, and neither does a look
    # at a photograph that is none: a thing with no value and no target is
    # not sent. A call the command refused, or one that was denied, names
    # what its payload names.
    for outcome in (*not_valid, at_nothing):
        assert entries[str(outcome.audit_id)]["thing"] is None, outcome
    assert entries[str(again.audit_id)]["thing"] == of_put_right
    assert entries[str(twice.audit_id)]["thing"] == of_violation
    assert entries[str(denied.audit_id)]["thing"] == of_covered
    assert entries[str(denied.audit_id)]["outcome"] == "denied_permission"

    # The fence. Entries of this company whose payloads name a photograph
    # and a violation of the other company: the kind, and nothing of a row
    # that was not read inside the fence.
    other = build_world(two_companies.b)
    record_rule(other, LAWN)
    their_round = start_round(other, FEBRUARY)
    their_photograph = _photograph(other, their_round, two_companies.b.unit_ids[0])
    their_violation = record_finding(other, their_photograph)["violation_id"]
    set_company(company.id)
    unread = {
        name: str(
            AuditEntry.objects.create(
                company_id=company.id,
                actor_type="system",
                actor_id=None,
                command_name=name,
                payload={
                    "photograph_id": str(their_photograph),
                    "violation_id": their_violation,
                    "question_id": None,
                    "submission_id": None,
                    "architectural_request_id": None,
                },
                outcome="executed",
                idempotency_key=None,
                request_id=uuid4(),
            ).id
        )
        for name in READING_COMMANDS
    }
    entries = _entries(client)
    for name in READING_COMMANDS:
        assert entries[unread[name]]["thing"] is None, name
    # The same entries in the other company, whose rows they are, are
    # named: it is the fence that keeps the rows from this one.
    set_company(other.company.id)
    theirs = [
        str(
            AuditEntry.objects.create(
                company_id=other.company.id,
                actor_type="system",
                actor_id=None,
                command_name=name,
                payload={
                    "photograph_id": str(their_photograph),
                    "violation_id": their_violation,
                    "question_id": None,
                    "submission_id": None,
                    "architectural_request_id": None,
                },
                outcome="executed",
                idempotency_key=None,
                request_id=uuid4(),
            ).id
        )
        for name in READING_COMMANDS
    ]
    their_entries = _entries(other.client("read_only"))
    assert [their_entries[one]["thing"]["kind"] for one in theirs] == [
        "inspection_photograph",
        "violation",
        "inspection_photograph",
    ]


@pytest.mark.django_db
def test_a_withdrawn_photographs_reading_and_look_are_named_with_no_target(
    world: World,
) -> None:
    """protects=work rules 4 and 10 and the rule of a photograph's thing: a
    photograph that was withdrawn is in no list, so the record of its
    reading and a person's look at it still name it, by its home and its
    round's day, and lead nowhere;
    fails_when=after the withdrawal an entry of `log_photograph_reading`
    or of `record_photograph_looked_at` still holds a target, loses the
    home or the day, or names nothing; or the entries of a photograph that
    was not withdrawn lose their target with it;
    no_claim=one photograph with a reading and a look, withdrawn by the
    system actor, and one that stays.
    """
    court = world.association_id
    record_rule(world, LAWN)
    march = start_round(world, MARCH)
    gone = _photograph(world, march, _home(world, "R-1"))
    stays = _photograph(world, march, _home(world, "R-2"))
    as_system = system(world)
    calls = {
        ("reading", "R-1"): _did(
            LOG_READING, reading_payload(world, gone, "declined"), as_system
        ),
        ("look", "R-1"): _did(
            LOOKED_AT, {"photograph_id": str(gone), "note": ""}, world.admin
        ),
        ("reading", "R-2"): _did(
            LOG_READING, reading_payload(world, stays, "declined"), as_system
        ),
        ("look", "R-2"): _did(
            LOOKED_AT, {"photograph_id": str(stays), "note": ""}, world.admin
        ),
    }
    client = world.client("manager")

    def things_named() -> dict[tuple[str, str], Any]:
        entries = _entries(client)
        set_company(world.company.id)
        return {
            name: entries[str(outcome.audit_id)]["thing"]
            for name, outcome in calls.items()
        }

    def of(home: str, photograph_id: UUID | None) -> dict[str, Any]:
        return thing(
            "inspection_photograph",
            home=home,
            day=MARCH,
            target=None
            if photograph_id is None
            else thing_target(
                "inspections",
                association_id=court,
                round_id=march,
                photograph_id=photograph_id,
            ),
        )

    assert things_named() == {
        ("reading", "R-1"): of("R-1", gone),
        ("look", "R-1"): of("R-1", gone),
        ("reading", "R-2"): of("R-2", stays),
        ("look", "R-2"): of("R-2", stays),
    }
    executed(
        WITHDRAW, {"photograph_id": str(gone), "why": "Of another home."}, as_system
    )
    assert things_named() == {
        ("reading", "R-1"): of("R-1", None),
        ("look", "R-1"): of("R-1", None),
        ("reading", "R-2"): of("R-2", stays),
        ("look", "R-2"): of("R-2", stays),
    }


@pytest.mark.django_db
def test_a_proposed_look_names_its_photograph_on_work(world: World) -> None:
    """protects=work rules 3, 4 and 9 and the spec's rule that a look is a
    person's word: a look an agent proposed waits on Work, says which
    photograph it is about, and is decided where every proposal with no
    page of its own is, in the Audit log;
    fails_when=an agent's call of `record_photograph_looked_at` is carried
    out or refused and not proposed; its item on Work names no thing, or
    another than the photograph with its home, its round's day and the
    target of the photograph in its round; the item leads to the page
    `inspections`, which decides a proposed finding and a proposed closing
    and nothing else, or its work target holds a round, a photograph or a
    violation; or the photograph counts as looked at while the proposal
    waits;
    no_claim=the fixture's agent, by a plain call; the two records of the
    runner are the system's and cannot be proposed, which the first test
    of this file holds by a denied call.
    """
    court = world.association_id
    record_rule(world, LAWN)
    march = start_round(world, MARCH)
    covered = _photograph(world, march, _home(world, "R-9"))
    log_reading(world, covered, "declined")
    proposal_id = world.propose(
        LOOKED_AT, {"photograph_id": str(covered), "note": "Seen from the walk."}
    )
    client = world.client("manager")
    body = queue(client, association_id=str(court))
    assert items_of(body, "proposal") == [
        item(
            (court, ASSOCIATION),
            proposed_on(proposal_id),
            title="record_photograph_looked_at",
            agent="Alder Agent",
            # No page of this piece decides a look: the audit log.
            target=target("audit"),
            thing=thing(
                "inspection_photograph",
                home="R-9",
                day=MARCH,
                target=thing_target(
                    "inspections",
                    association_id=court,
                    round_id=march,
                    photograph_id=covered,
                ),
            ),
        )
    ]
    # The proposal is no look: the photograph still needs a person.
    shown = client.get(f"/api/inspection-photographs/{covered}")
    assert shown.status_code == 200, shown.content
    assert (shown.json()["state"], shown.json()["look"]) == ("needs_person", None)
    lines = items_of(body, "photograph_to_look_at")
    assert [(line["date"], line["count"]) for line in lines] == [(MARCH, 1)]


@pytest.mark.django_db
def test_a_page_of_the_log_reads_the_photographs_and_the_violations_once(
    world: World,
) -> None:
    """protects=work rules 6 and 10: the Audit log asks the database the
    same number of times for a page that holds the looks at two
    photographs as for one that holds the readings of twenty and the looks
    at them, since a rule reads no row for itself;
    fails_when=a page with fifty entries of `log_photograph_reading`,
    `record_photograph_looked_at` and `log_closing_proposal`, of twenty
    photographs and ten violations, sends a statement more than a page
    with twelve of them, of two photographs and ten violations, or the
    photographs or the violations a page's entries name are read with more
    than one statement each;
    no_claim=fifty entries of the three commands, made by the test in this
    order: twenty readings, twenty looks and ten records of a proposed
    closing, each after the proposal it records. Every page compared holds
    an entry of a staff member, of an agent and of the system, and names a
    photograph and a violation: a page that lacks one of them sends fewer.
    How many statements a page sends is not held here.
    """
    record_rule(world, LAWN)
    february, march = start_round(world, FEBRUARY), start_round(world, MARCH)
    as_system = system(world)
    homes = [_home(world, f"P-{number}") for number in range(20)]
    later = [_photograph(world, march, home) for home in homes]
    violations = [
        record_finding(world, _photograph(world, february, home))["violation_id"]
        for home in homes[:10]
    ]
    for photograph_id in later:
        _did(LOG_READING, reading_payload(world, photograph_id), as_system)
    for photograph_id in later:
        _did(LOOKED_AT, {"photograph_id": str(photograph_id), "note": ""}, world.admin)
    for violation_id, photograph_id in zip(violations, later[:10], strict=True):
        _did(
            LOG_CLOSING,
            _closing_logged(
                world,
                violation_id,
                photograph_id,
                propose_closing(world, violation_id, photograph_id),
            ),
            as_system,
        )
    client = world.client("accountant")

    def page(limit: int) -> tuple[list[str], list[str]]:
        with CaptureQueriesContext(connection) as captured:
            response = client.get(AUDIT, {"limit": limit})
        assert response.status_code == 200, response.content
        return (
            [entry["command_name"] for entry in response.json()["items"]],
            [entry["sql"] for entry in captured.captured_queries],
        )

    # Newest first: the ten records of a proposed closing, each after the
    # proposal it records, which is no entry of the three; then the twenty
    # looks; then the twenty readings.
    small, few = page(22)
    assert small[:2] == [LOG_CLOSING, "close_violation"]
    assert {name: small.count(name) for name in READING_COMMANDS} == {
        LOG_READING: 0,
        LOG_CLOSING: 10,
        LOOKED_AT: 2,
    }
    forty, many = page(40)
    assert {name: forty.count(name) for name in READING_COMMANDS} == {
        LOG_READING: 0,
        LOG_CLOSING: 10,
        LOOKED_AT: 20,
    }
    # Sixty: every entry of the three commands, and nothing older.
    sixty, most = page(60)
    assert {name: sixty.count(name) for name in READING_COMMANDS} == {
        LOG_READING: 20,
        LOG_CLOSING: 10,
        LOOKED_AT: 20,
    }
    assert len(few) == len(many) == len(most)
    for statements in (few, many, most):
        assert sum('FROM "inspection_photograph"' in sql for sql in statements) <= 1
        assert sum('FROM "violation"' in sql for sql in statements) <= 1
