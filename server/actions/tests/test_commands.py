"""The 14 commands: what a valid call does, what an invalid one leaves
alone, and the behavior the command table does not show."""

import datetime
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.models import Agent, AutonomySetting, Proposal, SpendCap
from actions.tests.world import (
    COMMAND_NAMES,
    World,
    post_command,
    table_counts,
)
from audit.models import AuditEntry
from conftest import TwoCompanies, executed, run_command, staff_actor
from tenancy.context import set_company
from tenancy.models import (
    Association,
    BoardSeat,
    Ownership,
    Person,
    Residency,
    StaffAssignment,
    Unit,
    Vendor,
)

Payload = dict[str, Any]
Result = dict[str, Any]


def _audit_entries_after(count: int) -> list[AuditEntry]:
    """The audit entries written since `count` were there, oldest first."""
    return list(AuditEntry.objects.order_by("occurred_at", "id")[count:])


# --- C2-1: what each command leaves behind ---------------------------------


def _created_association(world: World, payload: Payload, result: Result) -> None:
    association = Association.objects.get(pk=result["association_id"])
    assert (association.name, association.kind, association.state) == (
        payload["name"],
        "hoa",
        "TX",
    )
    assert association.fiscal_year_start_month == 1
    assert association.company_id == world.company.id


def _created_unit(world: World, payload: Payload, result: Result) -> None:
    unit = Unit.objects.get(pk=result["unit_id"])
    assert str(unit.association_id) == payload["association_id"]
    assert (unit.label, unit.street, unit.city, unit.postal_code) == (
        payload["label"],
        payload["street"],
        "Springfield",
        "00000",
    )


def _created_person(world: World, payload: Payload, result: Result) -> None:
    person = Person.objects.get(pk=result["person_id"])
    assert (person.full_name, person.email, person.phone) == (
        payload["full_name"],
        None,
        None,
    )


def _set_occupants(
    model: Any, ids_key: str
) -> Callable[[World, Payload, Result], None]:
    def check(world: World, payload: Payload, result: Result) -> None:
        rows = list(model.objects.filter(unit_id=payload["unit_id"]))
        assert [str(row.id) for row in rows] == result[ids_key]
        assert [str(row.person_id) for row in rows] == payload["person_ids"]
        assert [(row.start_date, row.end_date) for row in rows] == [
            (datetime.date(2025, 1, 1), None)
        ]

    return check


def _set_board_seat(world: World, payload: Payload, result: Result) -> None:
    seat = BoardSeat.objects.get(pk=result["board_seat_id"])
    assert (str(seat.association_id), str(seat.person_id)) == (
        payload["association_id"],
        payload["person_id"],
    )
    assert (seat.title, seat.start_date, seat.end_date) == (
        "director",
        datetime.date(2025, 1, 1),
        None,
    )


def _created_vendor(world: World, payload: Payload, result: Result) -> None:
    vendor = Vendor.objects.get(pk=result["vendor_id"])
    assert (vendor.name, vendor.trade, vendor.email, vendor.is_active) == (
        payload["name"],
        "plumbing",
        None,
        True,
    )


def _updated_vendor(world: World, payload: Payload, result: Result) -> None:
    assert result == {"vendor_id": str(world.company.vendor_id)}
    vendor = Vendor.objects.get(pk=world.company.vendor_id)
    assert vendor.phone == payload["phone"]
    # Fields the payload left out are unchanged.
    assert (vendor.name, vendor.trade, vendor.is_active) == (
        "Alder Landscaping",
        "landscaping",
        True,
    )


def _assigned_staff(world: World, payload: Payload, result: Result) -> None:
    assert result == {"assigned": True}
    assert (
        StaffAssignment.objects.filter(
            association_id=payload["association_id"],
            staff_user_id=payload["staff_user_id"],
        ).count()
        == 1
    )


def _created_agent(world: World, payload: Payload, result: Result) -> None:
    agent = Agent.objects.get(pk=result["agent_id"])
    assert (agent.name, agent.is_active) == (payload["name"], True)


def _set_autonomy_level(world: World, payload: Payload, result: Result) -> None:
    assert result == {"level": "suggest"}
    setting = AutonomySetting.objects.get(
        association_id=payload["association_id"], command_name="create_person"
    )
    assert setting.level == "suggest"


def _set_spend_cap(world: World, payload: Payload, result: Result) -> None:
    assert result == {"cap_cents": payload["cap_cents"]}
    # The fixture's company-level row was updated, not joined by a second.
    cap = SpendCap.objects.get(command_name="test_spend")
    assert (cap.association_id, cap.cap_cents) == (None, payload["cap_cents"])


def _approved_proposal(world: World, payload: Payload, result: Result) -> None:
    proposal = Proposal.objects.get(pk=payload["proposal_id"])
    assert (proposal.status, proposal.decided_by_staff_id) == (
        "approved",
        world.admin.id,
    )
    assert proposal.decided_at is not None
    assert result["proposal_id"] == payload["proposal_id"]
    assert result["status"] == "approved"
    # The stored create_vendor ran, and its result came back with the approval.
    vendor = Vendor.objects.get(name=proposal.payload["name"])
    assert result["result"] == {"vendor_id": str(vendor.id)}


def _rejected_proposal(world: World, payload: Payload, result: Result) -> None:
    proposal = Proposal.objects.get(pk=payload["proposal_id"])
    assert (proposal.status, proposal.decided_by_staff_id) == (
        "rejected",
        world.admin.id,
    )
    assert proposal.decided_at is not None
    assert result == {"proposal_id": payload["proposal_id"], "status": "rejected"}
    assert not Vendor.objects.filter(name=proposal.payload["name"]).exists()


EFFECTS: dict[str, Callable[[World, Payload, Result], None]] = {
    "create_association": _created_association,
    "create_unit": _created_unit,
    "create_person": _created_person,
    "set_ownership": _set_occupants(Ownership, "ownership_ids"),
    "set_residency": _set_occupants(Residency, "residency_ids"),
    "set_board_seat": _set_board_seat,
    "create_vendor": _created_vendor,
    "update_vendor": _updated_vendor,
    "assign_staff": _assigned_staff,
    "create_agent": _created_agent,
    "set_autonomy_level": _set_autonomy_level,
    "set_spend_cap": _set_spend_cap,
    "approve_proposal": _approved_proposal,
    "reject_proposal": _rejected_proposal,
}


def test_every_command_has_an_effect_check_and_an_invalid_payload() -> None:
    """The two tables below cover the 14 commands, no fewer."""
    assert set(EFFECTS) == set(COMMAND_NAMES)
    assert set(INVALID) == set(COMMAND_NAMES)


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMAND_NAMES)
def test_valid_call_executes_and_is_audited(world: World, name: str) -> None:
    """A valid call by a permitted staff user over HTTP answers 200
    `executed`, leaves the expected rows, and writes one audit entry (two
    for approve_proposal)."""
    payload = world.valid_payload(name)
    client = world.client("admin")
    set_company(world.company.id)
    audit_before = AuditEntry.objects.count()
    key = uuid4().hex

    response = post_command(client, name, payload, key)

    assert response.status_code == 200, response.content
    body = response.json()
    assert set(body) == {"outcome", "result", "audit_id"}
    assert body["outcome"] == "executed"
    set_company(world.company.id)
    EFFECTS[name](world, payload, body["result"])

    entries = _audit_entries_after(audit_before)
    assert len(entries) == (2 if name == "approve_proposal" else 1)
    entry = entries[-1]
    assert str(entry.id) == body["audit_id"]
    assert (entry.command_name, entry.outcome) == (name, "executed")
    assert (entry.actor_type, entry.actor_id) == ("staff", world.admin.id)
    assert (entry.error_code, entry.error_detail) == (None, None)
    assert entry.idempotency_key == key
    # The entry holds the validated payload: what was sent, plus defaults.
    assert payload.items() <= entry.payload.items()
    if name == "approve_proposal":
        stored = entries[0]
        assert (stored.command_name, stored.outcome) == ("create_vendor", "executed")
        assert stored.request_id == entry.request_id
        assert str(stored.proposal_id) == payload["proposal_id"]
        assert stored.idempotency_key is None
        assert (stored.actor_type, stored.actor_id) == ("staff", world.admin.id)


# --- C2-2: an invalid payload over HTTP ------------------------------------

INVALID: dict[str, tuple[Callable[[World], Payload], str]] = {
    "create_association": (
        lambda w: {"name": "", "kind": "hoa", "state": "TX"},
        "payload.name: string_too_short",
    ),
    "create_unit": (
        lambda w: {
            "association_id": str(w.association_id),
            "street": "1 Short Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        "payload.label: missing",
    ),
    "create_person": (
        lambda w: {"full_name": "Pat Example", "email": "not-an-email"},
        "payload.email: email_invalid",
    ),
    "set_ownership": (
        lambda w: {
            "unit_id": str(w.company.unit_ids[0]),
            "person_ids": [],
            "start_date": "2025-01-01",
        },
        "payload.person_ids: too_short",
    ),
    "set_residency": (
        lambda w: {
            "unit_id": str(w.company.unit_ids[0]),
            "person_ids": [str(w.company.person_ids[0])] * 2,
            "start_date": "2025-01-01",
        },
        "payload.person_ids: repeated_id",
    ),
    "set_board_seat": (
        lambda w: {
            "association_id": str(w.association_id),
            "person_id": str(w.company.person_ids[0]),
            "title": "director",
            "start_date": "2025-01-01",
            "end_date": "2024-12-31",
        },
        "payload.end_date: end_not_after_start",
    ),
    "create_vendor": (
        lambda w: {"name": "Rise Bakery", "trade": "baking"},
        "payload.trade: literal_error",
    ),
    "update_vendor": (
        lambda w: {"vendor_id": str(w.company.vendor_id)},
        "payload: no_changes",
    ),
    "assign_staff": (
        lambda w: {
            "association_id": str(w.association_id),
            "staff_user_id": str(w.company.admin_id),
            "assigned": "yes",
        },
        "payload.assigned: bool_type",
    ),
    "create_agent": (
        lambda w: {"name": "Collections Agent", "color": "blue"},
        "payload.color: extra_forbidden",
    ),
    "set_autonomy_level": (
        lambda w: {"command_name": "approve_proposal", "level": "auto"},
        "payload.command_name: command_is_control",
    ),
    "set_spend_cap": (
        lambda w: {"command_name": "create_unit", "cap_cents": 100},
        "payload.command_name: command_moves_no_money",
    ),
    "approve_proposal": (
        lambda w: {"proposal_id": "42"},
        "payload.proposal_id: uuid_parsing",
    ),
    "reject_proposal": (
        lambda w: {"proposal_id": str(w.company.proposal_id), "reason": "r" * 2001},
        "payload.reason: string_too_long",
    ),
}


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMAND_NAMES)
def test_invalid_payload_is_422_audited_and_changes_nothing(
    world: World, name: str
) -> None:
    """An invalid payload over HTTP answers 422 `rejected_invalid /
    validation_error`, changes no row, and writes one audit entry."""
    build, detail = INVALID[name]
    payload = build(world)
    client = world.client("admin")
    set_company(world.company.id)
    before = table_counts()
    key = uuid4().hex

    response = post_command(client, name, payload, key)

    assert response.status_code == 422, response.content
    body = response.json()
    audit_id = body.pop("audit_id")
    assert body == {
        "outcome": "rejected_invalid",
        "error_code": "validation_error",
        "detail": detail,
    }
    set_company(world.company.id)
    # One more audit entry, and no other row anywhere: the key is not used up.
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}

    entry = AuditEntry.objects.get(pk=audit_id)
    assert (entry.command_name, entry.outcome) == (name, "rejected_invalid")
    assert (entry.error_code, entry.error_detail) == ("validation_error", detail)
    assert (entry.actor_type, entry.actor_id) == ("staff", world.admin.id)
    # The raw payload is kept as sent, and no association is recorded.
    assert entry.payload == payload
    assert entry.association_id is None
    assert entry.proposal_id is None
    assert entry.idempotency_key == key


# --- C2-5: ownership and residency -----------------------------------------


@pytest.mark.django_db
def test_set_ownership_ends_the_open_row_and_opens_new_ones(world: World) -> None:
    """A new set of owners ends the open row at the new date; the same or
    an earlier start date is refused and changes nothing."""
    unit_id = world.company.unit_ids[0]
    first_owner = world.company.person_ids[0]
    new_owners = [world.company.person_ids[1], world.fresh_person()]
    payload = {
        "unit_id": str(unit_id),
        "person_ids": [str(person_id) for person_id in new_owners],
        "start_date": "2025-06-01",
    }
    result = executed("set_ownership", payload, world.admin)

    rows = {row.person_id: row for row in Ownership.objects.filter(unit_id=unit_id)}
    assert set(rows) == {first_owner, *new_owners}
    assert (rows[first_owner].start_date, rows[first_owner].end_date) == (
        datetime.date(2024, 1, 1),
        datetime.date(2025, 6, 1),
    )
    for person_id in new_owners:
        assert (rows[person_id].start_date, rows[person_id].end_date) == (
            datetime.date(2025, 6, 1),
            None,
        )
    assert result["ownership_ids"] == [str(rows[p].id) for p in new_owners]

    before = table_counts()
    for start_date in ("2025-06-01", "2025-05-31", "2023-01-01"):
        outcome = run_command(
            "set_ownership", {**payload, "start_date": start_date}, world.admin
        )
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "rejected_invalid",
            "start_not_after_current",
            "start_not_after_current",
        ), start_date
    after = table_counts()
    assert after == {**before, "audit_entry": before["audit_entry"] + 3}
    assert Ownership.objects.filter(unit_id=unit_id, end_date__isnull=True).count() == 2

    # Over HTTP the same refusal is a 409.
    response = post_command(world.client("manager"), "set_ownership", payload)
    assert response.status_code == 409
    assert response.json()["error_code"] == "start_not_after_current"


@pytest.mark.django_db
def test_set_residency_with_no_persons_ends_the_open_rows(world: World) -> None:
    """An empty list ends the open rows and opens none. A later call may
    start on the day the last rows ended, but not before it."""
    unit_id = world.company.unit_ids[0]
    vacate = {"unit_id": str(unit_id), "person_ids": [], "start_date": "2025-06-01"}
    assert executed("set_residency", vacate, world.admin) == {"residency_ids": []}

    row = Residency.objects.get(unit_id=unit_id)
    assert (row.start_date, row.end_date) == (
        datetime.date(2024, 1, 1),
        datetime.date(2025, 6, 1),
    )

    # After the latest start (2024-01-01) but before the latest end.
    move_in = {**vacate, "person_ids": [str(world.company.person_ids[1])]}
    early = run_command(
        "set_residency", {**move_in, "start_date": "2025-03-01"}, world.admin
    )
    assert early.error_code == "start_not_after_current"
    assert Residency.objects.filter(unit_id=unit_id).count() == 1

    # On the day the last residency ended: the two do not overlap.
    executed("set_residency", move_in, world.admin)
    spans = sorted(
        (row.start_date, row.end_date)
        for row in Residency.objects.filter(unit_id=unit_id)
    )
    assert spans[0] == (datetime.date(2024, 1, 1), datetime.date(2025, 6, 1))
    assert spans[1] == (datetime.date(2025, 6, 1), None)


@pytest.mark.django_db
def test_ownership_and_residency_are_separate_histories(world: World) -> None:
    """Changing a unit's owners leaves its residents alone."""
    unit_id = world.company.unit_ids[0]
    executed(
        "set_ownership",
        {
            "unit_id": str(unit_id),
            "person_ids": [str(world.company.person_ids[1])],
            "start_date": "2025-06-01",
        },
        world.admin,
    )
    resident = Residency.objects.get(unit_id=unit_id)
    assert (resident.person_id, resident.end_date) == (
        world.company.person_ids[0],
        None,
    )


# --- C2-6: board seats and staff assignments -------------------------------


@pytest.mark.django_db
def test_set_board_seat_twice_overwrites_the_open_seat(world: World) -> None:
    """A second call for the same person and association leaves one open
    seat, carrying the second call's title and dates."""
    seat = {
        "association_id": str(world.association_id),
        "person_id": str(world.fresh_person()),
        "title": "secretary",
        "start_date": "2025-01-01",
    }
    first = executed("set_board_seat", seat, world.admin)
    second = executed(
        "set_board_seat",
        {**seat, "title": "treasurer", "start_date": "2025-07-01"},
        world.admin,
    )
    assert second == first

    def seats() -> Any:
        # A new query each time: a queryset caches its rows once read.
        return BoardSeat.objects.filter(
            association_id=seat["association_id"], person_id=seat["person_id"]
        )

    (row,) = seats()
    assert (row.title, row.start_date, row.end_date) == (
        "treasurer",
        datetime.date(2025, 7, 1),
        None,
    )

    # An end date closes the seat; the next call then opens a new one.
    executed("set_board_seat", {**seat, "end_date": "2025-12-31"}, world.admin)
    third = executed(
        "set_board_seat", {**seat, "start_date": "2026-01-01"}, world.admin
    )
    assert third != first
    assert seats().count() == 2
    assert seats().filter(end_date__isnull=True).count() == 1
    closed = seats().get(end_date__isnull=False)
    assert (closed.title, closed.start_date, closed.end_date) == (
        "secretary",
        datetime.date(2025, 1, 1),
        datetime.date(2025, 12, 31),
    )


@pytest.mark.django_db
def test_assign_staff_matches_the_current_state_quietly(world: World) -> None:
    """Assigning twice leaves one row and is `executed` both times; so is
    unassigning twice, which leaves none."""
    pair = {
        "association_id": str(world.company.association_ids[1]),
        "staff_user_id": str(world.staff_ids["manager"]),
    }
    rows = StaffAssignment.objects.filter(**pair)
    assert rows.count() == 0

    for _ in range(2):
        assert executed("assign_staff", {**pair, "assigned": True}, world.admin) == {
            "assigned": True
        }
        assert rows.count() == 1
    for _ in range(2):
        assert executed("assign_staff", {**pair, "assigned": False}, world.admin) == {
            "assigned": False
        }
        assert rows.count() == 0


# --- C2-7: names already in use --------------------------------------------


def _taken_unit(world: World) -> Payload:
    return {
        "association_id": str(world.association_id),
        "label": "101",
        "street": "1 Second Way",
        "city": "Springfield",
        "postal_code": "00000",
    }


DUPLICATES: dict[str, Callable[[World], Payload]] = {
    "create_vendor": lambda w: {"name": "Alder Landscaping", "trade": "pool"},
    "create_association": lambda w: {
        "name": "Alder Association 1",
        "kind": "condo",
        "state": "FL",
    },
    "create_agent": lambda w: {"name": "Alder Agent"},
    "create_unit": _taken_unit,
}


@pytest.mark.django_db
@pytest.mark.parametrize("name", sorted(DUPLICATES))
def test_name_already_in_use_is_duplicate_409(world: World, name: str) -> None:
    """A second create with a name or label already in use answers 409
    `duplicate`, creates nothing, and is audited."""
    payload = DUPLICATES[name](world)
    client = world.client("admin")
    set_company(world.company.id)
    before = table_counts()

    response = post_command(client, name, payload)

    assert response.status_code == 409, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"], body["detail"]) == (
        "rejected_invalid",
        "duplicate",
        "duplicate",
    )
    set_company(world.company.id)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    entry = AuditEntry.objects.get(pk=body["audit_id"])
    assert (entry.outcome, entry.error_code) == ("rejected_invalid", "duplicate")


@pytest.mark.django_db
def test_names_are_unique_per_scope_only(
    world: World, two_companies: TwoCompanies
) -> None:
    """A unit label may repeat in another association, and a vendor name in
    another company."""
    other_association = {**_taken_unit(world)}
    other_association["association_id"] = str(world.company.association_ids[1])
    other_association["label"] = "101"
    executed("create_unit", other_association, world.admin)

    other = two_companies.b
    set_company(other.id)
    executed(
        "create_vendor",
        {"name": "Alder Landscaping", "trade": "landscaping"},
        staff_actor(other.admin_id),
    )


@pytest.mark.django_db
def test_update_vendor_changes_only_what_is_given(world: World) -> None:
    """An omitted or null field is left as it was; a rename to a name in
    use is `duplicate`; an email is stored lowercase."""
    vendor_id = world.company.vendor_id
    executed(
        "update_vendor",
        {"vendor_id": str(vendor_id), "email": "Office@Alder-Lawn.Example.com"},
        world.admin,
    )
    executed(
        "update_vendor",
        {"vendor_id": str(vendor_id), "is_active": False, "email": None},
        world.admin,
    )
    vendor = Vendor.objects.get(pk=vendor_id)
    assert (
        vendor.name,
        vendor.trade,
        vendor.email,
        vendor.phone,
        vendor.is_active,
    ) == (
        "Alder Landscaping",
        "landscaping",
        "office@alder-lawn.example.com",
        None,
        False,
    )

    other = executed(
        "create_vendor", {"name": "Alder Pools", "trade": "pool"}, world.admin
    )
    rename = run_command(
        "update_vendor",
        {"vendor_id": other["vendor_id"], "name": "Alder Landscaping"},
        world.admin,
    )
    assert (rename.outcome, rename.error_code) == ("rejected_invalid", "duplicate")
    assert Vendor.objects.get(pk=UUID(other["vendor_id"])).name == "Alder Pools"


@pytest.mark.django_db
def test_autonomy_level_and_spend_cap_are_one_row_per_scope(world: World) -> None:
    """Setting a level or a cap again updates the row for that association
    and command; the company-level row is a different row."""
    association = str(world.association_id)
    for level in ("auto", "off"):
        executed(
            "set_autonomy_level",
            {
                "association_id": association,
                "command_name": "create_unit",
                "level": level,
            },
            world.admin,
        )
    executed(
        "set_autonomy_level",
        {"association_id": None, "command_name": "create_unit", "level": "auto"},
        world.admin,
    )
    executed(
        "set_autonomy_level",
        {"command_name": "create_unit", "level": "suggest"},
        world.admin,
    )
    levels = {
        row.association_id: row.level
        for row in AutonomySetting.objects.filter(command_name="create_unit")
    }
    assert levels == {world.association_id: "off", None: "suggest"}

    for cap in (500, 700):
        executed(
            "set_spend_cap",
            {
                "association_id": association,
                "command_name": "test_spend",
                "cap_cents": cap,
            },
            world.admin,
        )
    caps = {
        row.association_id: row.cap_cents
        for row in SpendCap.objects.filter(command_name="test_spend")
    }
    assert caps == {world.association_id: 700, None: 10_000}
