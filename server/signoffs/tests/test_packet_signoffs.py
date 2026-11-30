"""A packet given to the board and its review ratified, in process and
over HTTP (R1-6): what each of the two commands stores, who may call one,
what a payload must hold, and that any version of a month may be named.

The days are in test_days.py, that only a person records in
test_only_a_person.py, and the tables themselves in test_tables.py.
"""

import datetime
import json
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from packets.models import BoardPacket
from packets.tests.support import make_packet, packet_rows
from signoffs.models import PacketDelivery
from signoffs.tests.support import (
    GIVEN,
    GIVEN_METHODS,
    RATIFIED,
    RESULT_KEYS,
    TABLES,
    given_payload,
    made_on,
    ratified_payload,
    run_sql,
    signoff_rows,
)
from tenancy.context import set_company

MISSING = "01960000-0000-7000-8000-00000000dead"
COMMANDS = (GIVEN, RATIFIED)
PAYLOADS = {GIVEN: given_payload, RATIFIED: ratified_payload}
# A day that is no day, as a payload may come to hold one.
BAD_DAYS = (
    "2026-02-31",
    "2026-13-01",
    "today",
    "",
    "20260101",
    "2026-1-1",
    "2026-01-01T00:00:00Z",
    20260101,
    None,
)


def _stored(command: str, row_id: str | UUID) -> dict[str, Any]:
    """One row as it is stored, by the names of its columns, but for its
    id and the time it was written."""
    ((row,),) = run_sql(
        f"SELECT to_jsonb(r) - 'id' - 'created_at' FROM {TABLES[command]} r "
        "WHERE id = %s",
        [row_id],
    )
    stored: dict[str, Any] = json.loads(row) if isinstance(row, str) else row
    return stored


def _state() -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: every row of the
    four tables, and the row counts of every table but the audit log."""
    counts = table_counts()
    del counts["audit_entry"]
    return (signoff_rows(), counts)


# --- What is stored, and who may record ---------------------------------------


@pytest.mark.django_db
def test_each_of_the_three_roles_records_a_packet_given_and_ratified(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=R1-6: an admin, a manager and an accountant each record
    that a packet was given to the board and that its review was ratified,
    and the row holds the packet, the day, the way, to whom and the
    caller, and nothing else; a read-only member records neither;
    fails_when=a role of the three is refused or a read-only member's call
    is carried out, in process or over HTTP; a field is changed or lost;
    the text of to whom is stored with the space it was given with; the
    caller is not the one stored; one of the four ways is refused; or a
    second record of one packet is refused and not stored as a new row;
    no_claim=the fixture's packet of company A, which holds the fixture's
    own delivery and ratification before the test begins; the day is the
    UTC day the packet was made, read from its row.
    """
    packet_id = world.company.board_packet_id
    company_id = str(world.company.id)
    day = made_on(packet_id).isoformat()
    before = signoff_rows()
    # The fixture recorded one of each for this packet, as the admin.
    assert [len(before[TABLES[command]]) for command in COMMANDS] == [1, 1]
    made = {command: 0 for command in COMMANDS}

    for role in ROLES:
        actor, client = world.actors[role], clients[role]
        # Each role is given a way of its own, so that the four are all
        # stored once the test is through.
        method = GIVEN_METHODS[ROLES.index(role)]
        payloads = {
            GIVEN: given_payload(
                packet_id,
                method=method,
                # A space before and a line break after are not stored;
                # the two spaces inside are.
                given_to=f"  The five  directors, by {role} \n",
            ),
            RATIFIED: ratified_payload(packet_id),
        }
        for command in COMMANDS:
            stored = _state()
            outcome = run_command(command, payloads[command], actor)
            response = post_command(client, command, payloads[command])
            set_company(world.company.id)
            if role == "read_only":
                assert (outcome.outcome, outcome.error_code) == (
                    "denied_permission",
                    "forbidden",
                ), (command, outcome)
                assert response.status_code == 403, response.content
                assert response.json()["outcome"] == "denied_permission"
                assert _state() == stored
                continue
            assert (outcome.outcome, outcome.error_code) == ("executed", None), (
                command,
                role,
                outcome,
            )
            assert response.status_code == 200, (command, role, response.content)
            assert outcome.result is not None
            assert set(outcome.result) == {RESULT_KEYS[command]}
            ids = [
                outcome.result[RESULT_KEYS[command]],
                response.json()["result"][RESULT_KEYS[command]],
            ]
            # Two calls under two keys are two rows: a later row is a new
            # row.
            assert len(set(ids)) == 2
            made[command] += 2
            expected: dict[str, Any] = {
                "company_id": company_id,
                "packet_id": str(packet_id),
                "recorded_by_id": str(world.staff_ids[role]),
            }
            if command == GIVEN:
                expected |= {
                    "given_on": day,
                    "method": method,
                    "given_to": f"The five  directors, by {role}",
                }
            else:
                expected |= {"ratified_on": day}
            for row_id in ids:
                assert _stored(command, row_id) == expected, (command, role)
            # The row names a staff member and nothing else: no column
            # holds an actor's type.
            assert set(expected) | {"id", "created_at"} == {
                name
                for (name,) in run_sql(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = %s",
                    [TABLES[command]],
                )
            }

    after = signoff_rows()
    gained = {
        command: len(after[TABLES[command]]) - len(before[TABLES[command]])
        for command in COMMANDS
    }
    assert gained == {GIVEN: 6, RATIFIED: 6} == made
    # The fourth way, which the read-only member was given and did not
    # store, is taken as the others are.
    assert GIVEN_METHODS[ROLES.index("read_only")] == "paper"
    paper = executed(GIVEN, given_payload(packet_id, method="paper"), world.admin)
    assert _stored(GIVEN, paper["delivery_id"])["method"] == "paper"
    assert set(
        PacketDelivery.objects.filter(packet_id=packet_id).values_list(
            "method", flat=True
        )
    ) == set(GIVEN_METHODS)
    # The longest text a payload may hold, and a day handed in as a date
    # and not as its text.
    longest = executed(
        GIVEN,
        {
            **given_payload(packet_id, given_to="d" * 200),
            "given_on": datetime.date(9999, 12, 31),
        },
        world.actors["accountant"],
    )
    assert _stored(GIVEN, longest["delivery_id"]) == {
        "company_id": company_id,
        "packet_id": str(packet_id),
        "given_on": "9999-12-31",
        "method": "email",
        "given_to": "d" * 200,
        "recorded_by_id": str(world.staff_ids["accountant"]),
    }
    # A second press under the same key replays and adds no row.
    key = "a-key-of-the-test"
    payload = ratified_payload(packet_id)
    response = post_command(clients["manager"], RATIFIED, payload, key)
    assert response.status_code == 200, response.content
    replay = post_command(clients["manager"], RATIFIED, payload, key).json()
    assert replay == response.json()
    set_company(world.company.id)
    assert len(signoff_rows()[TABLES[RATIFIED]]) == len(after[TABLES[RATIFIED]]) + 1


# --- Payload rules ---------------------------------------------------------------


@pytest.mark.django_db
def test_payload_rules_of_a_packets_two_records(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=R1-6: a payload outside the rules stores nothing but its
    one audit entry, and a packet of another company is not found;
    fails_when=a way outside the four, an empty text of to whom or one of
    201 characters, a day that is no day, a field that is not the
    command's or a field left out is accepted; another company's packet or
    an id that is no packet's is recorded; or a refused call leaves
    anything but its audit entry;
    no_claim=the cases listed here; the database's own checks are in
    test_tables.py, and a day before the packet was made in test_days.py.
    """
    packet_id = world.company.board_packet_id
    refused: list[tuple[str, dict[str, Any]]] = []

    def changed(command: str, **fields: Any) -> None:
        refused.append((command, PAYLOADS[command](packet_id, **fields)))

    def without(command: str, field: str) -> None:
        payload = PAYLOADS[command](packet_id)
        del payload[field]
        refused.append((command, payload))

    # A way outside the four: the ways of a sheet are not a packet's.
    for value in ("fax", "mail", "lender_portal", "Email", "post", "", None, 1):
        changed(GIVEN, method=value)
    # An empty text of to whom, one that is white space alone, and one of
    # 201 characters.
    for value in ("", "   ", "\n", "d" * 201, None, 7):
        changed(GIVEN, given_to=value)
    # A day that is no day.
    for value in BAD_DAYS:
        changed(GIVEN, given_on=value)
        changed(RATIFIED, ratified_on=value)
    for command in COMMANDS:
        # A field that is not the command's.
        for field in ("note", "id", "company_id", "recorded_by_id", "created_at"):
            changed(command, **{field: "DEMO"})
        # An id that is no id, and each field left out.
        refused.append(
            (command, {**PAYLOADS[command](packet_id), "board_packet_id": "not-an-id"})
        )
        for field in PAYLOADS[command](packet_id):
            without(command, field)
    # A field of the other command.
    changed(GIVEN, ratified_on="2031-01-01")
    changed(RATIFIED, given_on="2031-01-01")
    changed(RATIFIED, method="email")
    changed(RATIFIED, given_to="The five directors")
    # A field of the sheet's command.
    changed(GIVEN, sent_to="The five directors")
    changed(GIVEN, answer_sheet_id=str(world.company.answer_sheet_id))

    assert len(refused) > 50
    before = _state()
    audits = AuditEntry.objects.count()
    for command, payload in refused:
        outcome = run_command(command, payload, world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), (command, payload, outcome)
        assert audit_entry_of(outcome).error_code == "validation_error"
        # Nothing a caller sent is echoed back.
        assert "DEMO" not in (outcome.detail or "")
    assert _state() == before
    # Each refused call left its one audit entry and nothing else.
    assert AuditEntry.objects.count() == audits + len(refused)
    # Over HTTP a payload outside the rules answers 422.
    for command in COMMANDS:
        payload = {**PAYLOADS[command](packet_id), "note": "DEMO"}
        response = post_command(clients["admin"], command, payload)
        assert response.status_code == 422, response.content
        assert response.json()["error_code"] == "validation_error"
    set_company(world.company.id)
    assert _state() == before

    # A packet of another company and an id that is no packet's end
    # `not_found`, in process and with 404 over HTTP.
    audits = AuditEntry.objects.count()
    for command in COMMANDS:
        for other in (two_companies.b.board_packet_id, MISSING):
            payload = {**PAYLOADS[command](packet_id), "board_packet_id": str(other)}
            outcome = run_command(command, payload, world.admin)
            assert (outcome.outcome, outcome.error_code) == (
                "rejected_invalid",
                "not_found",
            ), (command, outcome)
            response = post_command(clients["admin"], command, payload)
            assert response.status_code == 404, response.content
            set_company(world.company.id)
    assert _state() == before
    assert AuditEntry.objects.count() == audits + 8
    # Company B's packet holds what it held: the fixture's one of each.
    set_company(two_companies.b.id)
    assert [len(rows) for rows in signoff_rows().values()] == [1, 1, 1, 1]
    set_company(world.company.id)


# --- Any version of a month ------------------------------------------------------


@pytest.mark.django_db
def test_an_earlier_version_is_recorded_as_the_latest_is(world: World) -> None:
    """protects=R1-6: a board may hold an earlier version of a month's
    packet, so a record names any version, the latest or an earlier one;
    fails_when=a record of a version that is not the month's latest is
    refused, is stored for another version, or changes a packet;
    no_claim=three versions of the fixture's closed January, the second
    and the third made here by the admin; nothing is locked, and neither
    command reads the other's table.
    """
    association_id = world.company.association_ids[1]
    first = BoardPacket.objects.get(pk=world.company.board_packet_id)
    second = make_packet(world.admin, association_id, "2025-01")
    third = make_packet(world.actors["manager"], association_id, "2025-01", "Third.")
    assert [first.version, second.version, third.version] == [1, 2, 3]
    packets = packet_rows(association_id)
    before = signoff_rows()

    recorded: dict[tuple[str, int], str] = {}
    # The earlier versions after the latest, and the ratification of one
    # before its delivery: no order is asked for.
    for packet in (third, first, second):
        for command in (RATIFIED, GIVEN):
            outcome = run_command(
                command, PAYLOADS[command](packet.id), world.actors["accountant"]
            )
            assert (outcome.outcome, outcome.error_code) == ("executed", None), (
                command,
                packet.version,
                outcome,
            )
            assert outcome.result is not None
            recorded[(command, packet.version)] = outcome.result[RESULT_KEYS[command]]
    for (command, version), row_id in recorded.items():
        packet_id = {1: first.id, 2: second.id, 3: third.id}[version]
        assert _stored(command, row_id)["packet_id"] == str(packet_id)
    after = signoff_rows()
    assert {table: len(after[table]) - len(before[table]) for table in after} == {
        "reconciliation_review": 0,
        "packet_delivery": 3,
        "packet_ratification": 3,
        "answer_sheet_delivery": 0,
    }
    # No packet was changed, and none was made.
    assert packet_rows(association_id) == packets
