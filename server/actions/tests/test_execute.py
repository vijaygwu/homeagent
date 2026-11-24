"""The entry point's own contract: what it refuses before step 1, what the
audit entry holds, and how a handler's failure ends."""

from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

import actions
from actions.actor import Actor, CommandContext
from actions.commands.create_vendor import (
    CreateVendor,
    CreateVendorPayload,
    CreateVendorResult,
)
from actions.execute import execute, record_rejected
from actions.models import CommandResult
from actions.registry import CommandDenied, CommandError, UnknownCommand
from actions.tests.world import World, audit_entry_of, table_counts
from audit.models import AuditEntry
from conftest import TwoCompanies, run_command
from tenancy.context import set_company
from tenancy.models import Person, Vendor

COMPANY = UUID("01960000-0000-7000-8000-00000000000a")


def test_execute_must_be_called_inside_a_transaction() -> None:
    """Outside a transaction execute() raises before touching the database."""
    assert not connection.in_atomic_block
    with pytest.raises(RuntimeError, match="inside a transaction"):
        execute("create_vendor", {}, "key", Actor.system(COMPANY))


@pytest.mark.django_db
@pytest.mark.parametrize("key", ["", "k" * 201, None, 7, b"key"])
def test_bad_idempotency_key_raises_and_writes_nothing(world: World, key: Any) -> None:
    """A key that is not a string of 1 to 200 characters raises ValueError
    before step 1: no audit entry, no stored result."""
    before = table_counts()
    with pytest.raises(ValueError, match="1 to 200 characters"):
        execute("create_vendor", world.valid_payload("create_vendor"), key, world.admin)
    assert table_counts() == before


@pytest.mark.django_db
def test_key_of_200_characters_is_accepted(world: World) -> None:
    """The longest key allowed works, and is what the audit entry records."""
    key = "k" * 200
    outcome = execute(
        "create_vendor", world.valid_payload("create_vendor"), key, world.admin
    )
    assert outcome.outcome == "executed"
    assert audit_entry_of(outcome).idempotency_key == key


@pytest.mark.django_db
def test_unknown_command_raises_and_writes_nothing(world: World) -> None:
    """A name that is not registered raises UnknownCommand and writes nothing."""
    before = table_counts()
    with pytest.raises(UnknownCommand):
        actions.execute("no_such_command", {}, "key", world.admin)
    assert table_counts() == before


def _company_setting() -> str:
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('app.company_id', true)")
        return str(cursor.fetchone()[0])


@pytest.mark.django_db
def test_execute_fences_to_the_actors_company_itself(
    world: World, two_companies: TwoCompanies
) -> None:
    """Step 1: execute() sets the company from the actor, whatever was set
    before. A caller that set none, or another company's, still acts in the
    actor's company and nowhere else."""
    a, b = two_companies.a, two_companies.b

    set_company(None)
    outcome = run_command(
        "create_vendor", {"name": "Fenced Pools", "trade": "pool"}, world.admin
    )
    assert outcome.outcome == "executed"
    assert _company_setting() == str(a.id)

    set_company(b.id)
    outcome = run_command(
        "create_vendor", {"name": "Fenced Paving", "trade": "paving"}, world.admin
    )
    assert outcome.outcome == "executed"
    assert _company_setting() == str(a.id)
    assert Vendor.objects.filter(name__startswith="Fenced").count() == 2
    assert all(
        vendor.company_id == a.id
        for vendor in Vendor.objects.filter(name__startswith="Fenced")
    )
    set_company(b.id)
    assert not Vendor.objects.filter(name__startswith="Fenced").exists()

    # record_rejected sets the company as well.
    set_company(None)
    rejected = record_rejected(
        "create_vendor",
        {"name": ""},
        None,
        world.admin,
        [{"type": "string_too_short", "loc": ["body", "body", "payload", "name"]}],
    )
    assert _company_setting() == str(a.id)
    entry = audit_entry_of(rejected)
    assert (entry.company_id, entry.outcome, entry.error_detail) == (
        a.id,
        "rejected_invalid",
        "payload.name: string_too_short",
    )
    assert (entry.idempotency_key, entry.payload) == (None, {"name": ""})
    assert (rejected.error_code, rejected.detail, rejected.replayed) == (
        "validation_error",
        "payload.name: string_too_short",
        False,
    )
    with pytest.raises(UnknownCommand):
        record_rejected("no_such_command", {}, None, world.admin, [])


@pytest.mark.django_db
def test_payload_instance_is_taken_as_valid(world: World) -> None:
    """A Payload instance and the equal dict are the same call: the second
    is a replay of the first."""
    as_dict = {"name": "Instance Plumbing", "trade": "plumbing"}
    as_instance = CreateVendorPayload.model_validate(as_dict)
    first = execute("create_vendor", as_instance, "instance-key", world.admin)
    second = execute("create_vendor", as_dict, "instance-key", world.admin)
    assert (first.outcome, first.replayed) == ("executed", False)
    assert (second.outcome, second.replayed) == ("executed", True)
    assert second.result == first.result
    assert Vendor.objects.filter(name="Instance Plumbing").count() == 1


@pytest.mark.django_db
def test_outcome_and_audit_entry_of_an_executed_call(world: World) -> None:
    """A fresh executed call returns a JSON-ready result and no error, and
    its audit entry holds the validated payload with defaults filled in."""
    payload = {
        "association_id": world.association_id,  # a UUID object, in process
        "label": " E1 ",
        "street": "1 Entry Way",
        "city": "Springfield",
        "postal_code": "00000",
    }
    outcome = execute("create_unit", payload, "entry-key", world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.detail, outcome.replayed) == (
        "executed",
        None,
        None,
        False,
    )
    assert outcome.result is not None
    assert isinstance(outcome.result["unit_id"], str)

    entry = audit_entry_of(outcome)
    assert entry.payload == {
        "association_id": str(world.association_id),
        "label": "E1",
        "street": "1 Entry Way",
        "city": "Springfield",
        "postal_code": "00000",
    }
    assert (entry.company_id, entry.association_id) == (
        world.company.id,
        world.association_id,
    )
    assert (entry.actor_type, entry.actor_id) == ("staff", world.admin.id)
    assert (entry.command_name, entry.outcome) == ("create_unit", "executed")
    assert (entry.proposal_id, entry.error_code, entry.error_detail) == (
        None,
        None,
        None,
    )
    assert entry.idempotency_key == "entry-key"
    assert isinstance(entry.request_id, UUID)

    # A company-level command records no association.
    vendor = run_command(
        "create_vendor", {"name": "Entry Pools", "trade": "pool"}, world.admin
    )
    vendor_entry = audit_entry_of(vendor)
    assert vendor_entry.association_id is None
    assert vendor_entry.payload == {
        "name": "Entry Pools",
        "trade": "pool",
        "email": None,
        "phone": None,
    }
    # Each call mints its own request id.
    assert vendor_entry.request_id != entry.request_id

    # The stored result is what a replay will return.
    stored = CommandResult.objects.get(idempotency_key="entry-key")
    assert (stored.outcome, stored.result, stored.audit_id) == (
        "executed",
        outcome.result,
        entry.id,
    )
    assert (stored.command_name, stored.actor_type, stored.actor_id) == (
        "create_unit",
        "staff",
        world.admin.id,
    )


@pytest.mark.django_db
def test_invalid_payload_in_process(world: World) -> None:
    """In process, as over HTTP, a bad payload is `rejected_invalid /
    validation_error` with every loc under `payload`, the raw payload in
    the audit entry, and the key left free."""
    raw = {"name": "", "trade": "baking", "extra": {"nested": world.association_id}}
    before = table_counts()
    outcome = execute("create_vendor", raw, "invalid-key", world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.result) == (
        "rejected_invalid",
        "validation_error",
        None,
    )
    assert outcome.detail == (
        "payload.name: string_too_short; payload.trade: literal_error; "
        "payload.extra: extra_forbidden"
    )
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    entry = audit_entry_of(outcome)
    assert entry.error_detail == outcome.detail
    assert entry.payload == {
        "name": "",
        "trade": "baking",
        "extra": {"nested": str(world.association_id)},
    }
    assert (entry.association_id, entry.idempotency_key) == (None, "invalid-key")

    # A payload that is not an object at all is recorded as it came.
    for not_an_object in (None, ["name"], "name"):
        refused = run_command("create_vendor", not_an_object, world.admin)
        assert refused.error_code == "validation_error"
        assert audit_entry_of(refused).payload == not_an_object


@pytest.mark.django_db
def test_not_found_records_no_association(world: World) -> None:
    """When a reference is missing the entry's association is null, even if
    the payload names one."""
    payload = {
        **world.valid_payload("set_board_seat"),
        "person_id": "01960000-0000-7000-8000-00000000dead",
    }
    outcome = run_command("set_board_seat", payload, world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        "not_found",
        "not found",
    )
    entry = audit_entry_of(outcome)
    assert (entry.association_id, entry.error_detail) == (None, "not found")
    assert entry.payload["association_id"] == str(world.association_id)


@pytest.mark.django_db
def test_system_actor_passes_the_permission_step(world: World) -> None:
    """A system actor may run an admin-only command, and its audit entry
    has actor type `system` and no actor id."""
    outcome = run_command(
        "create_association",
        world.valid_payload("create_association"),
        Actor.system(world.company.id),
    )
    assert outcome.outcome == "executed"
    entry = audit_entry_of(outcome)
    assert (entry.actor_type, entry.actor_id) == ("system", None)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("raised", "expected"),
    [
        (
            CommandError("start_not_after_current"),
            ("rejected_invalid", "start_not_after_current", "start_not_after_current"),
        ),
        (
            CommandError("not_found"),
            ("rejected_invalid", "not_found", "not found"),
        ),
        (CommandDenied(), ("denied_permission", "forbidden", "forbidden")),
        (KeyError("boom"), ("failed", "internal_error", "internal error")),
    ],
)
def test_handler_exception_rolls_back_its_rows_and_frees_the_key(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    raised: Exception,
    expected: tuple[str, str, str],
) -> None:
    """Whatever a handler raises, the rows it wrote are gone, one audit
    entry records the outcome, and the key can be used again."""

    def write_then_raise(
        payload: CreateVendorPayload, ctx: CommandContext
    ) -> CreateVendorResult:
        Person.objects.create(company_id=ctx.company_id, full_name="Half Written")
        raise raised

    payload = world.valid_payload("create_vendor")
    before = table_counts()
    with monkeypatch.context() as patch:
        patch.setattr(CreateVendor, "handle", staticmethod(write_then_raise))
        outcome = execute("create_vendor", payload, "retry-key", world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.detail) == expected
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    assert not Person.objects.filter(full_name="Half Written").exists()
    assert audit_entry_of(outcome).outcome == expected[0]

    retry = execute("create_vendor", payload, "retry-key", world.admin)
    assert (retry.outcome, retry.replayed) == ("executed", False)


@pytest.mark.django_db
def test_integrity_error_other_than_unique_is_a_failure(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only a unique-constraint violation means `duplicate`. Any other
    constraint the handler trips is a bug, reported as `failed`."""

    def violate_a_check(
        payload: CreateVendorPayload, ctx: CommandContext
    ) -> CreateVendorResult:
        vendor = Vendor.objects.create(
            company_id=ctx.company_id, name=payload.name, trade="not-a-trade"
        )
        return CreateVendorResult(vendor_id=vendor.id)

    monkeypatch.setattr(CreateVendor, "handle", staticmethod(violate_a_check))
    outcome = run_command(
        "create_vendor", world.valid_payload("create_vendor"), world.admin
    )
    assert (outcome.outcome, outcome.error_code) == ("failed", "internal_error")
    assert audit_entry_of(outcome).error_detail == "IntegrityError"


@pytest.mark.django_db
def test_exception_outside_the_handler_propagates(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An exception raised by execute() itself, outside the handler, is not
    turned into an outcome: it propagates, and the caller's rollback leaves
    nothing behind."""

    def broken_references(payload: CreateVendorPayload) -> list[Any]:
        raise ZeroDivisionError

    monkeypatch.setattr(CreateVendor, "references", staticmethod(broken_references))
    before = AuditEntry.objects.count()
    with pytest.raises(ZeroDivisionError), transaction.atomic():
        run_command("create_vendor", world.valid_payload("create_vendor"), world.admin)
    assert AuditEntry.objects.count() == before
