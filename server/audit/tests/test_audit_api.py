"""GET /api/audit, and which requests leave an audit entry behind."""

import base64
import datetime
import json
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import transaction

from accounts.bootstrap import create_company
from actions.actor import CommandContext
from actions.commands.create_vendor import (
    CreateVendor,
    CreateVendorPayload,
    CreateVendorResult,
)
from actions.tests.world import World, post_command, table_counts
from audit.api import Outcome, decode_time_cursor, encode_time_cursor, iso_utc
from audit.models import OUTCOMES, AuditEntry
from conftest import (
    PASSWORD,
    ApiClient,
    TwoCompanies,
    executed,
    run_command,
    staff_actor,
)
from tenancy.context import set_company
from tenancy.models import Person, Vendor

ITEM_KEYS = {
    "id",
    "occurred_at",
    "association_id",
    "association_name",
    "actor_type",
    "actor_id",
    "actor_label",
    "command_name",
    "payload",
    "outcome",
    "proposal_id",
    "error_code",
    "error_detail",
    "thing",
}


def _items(client: ApiClient, query: dict[str, Any] | None = None) -> list[Any]:
    response = client.get("/api/audit", query or {"limit": 200})
    assert response.status_code == 200, response.content
    return list(response.json()["items"])


def _audit_counts(two_companies: TwoCompanies) -> tuple[int, int]:
    """Audit entries of company A and of company B."""
    counts = []
    for company in (two_companies.a, two_companies.b):
        set_company(company.id)
        counts.append(AuditEntry.objects.count())
    return counts[0], counts[1]


def test_outcome_filter_values_are_the_outcomes_the_table_accepts() -> None:
    """The `outcome` filter and the `outcome` field list the same seven
    values the database constraint does."""
    assert list(get_args(Outcome)) == OUTCOMES
    assert len(OUTCOMES) == 7


# --- The cursor ------------------------------------------------------------


def test_timestamps_always_carry_six_microsecond_digits() -> None:
    """A timestamp is ISO 8601 in UTC with all six microsecond digits, also
    when they are zero and when the value came in another zone."""
    utc = datetime.UTC
    assert iso_utc(datetime.datetime(2026, 12, 1, 17, 3, 11, 482913, utc)) == (
        "2026-12-01T17:03:11.482913Z"
    )
    assert iso_utc(datetime.datetime(2026, 12, 1, 17, 3, 11, 0, utc)) == (
        "2026-12-01T17:03:11.000000Z"
    )
    eastern = datetime.timezone(datetime.timedelta(hours=-5))
    assert iso_utc(datetime.datetime(2026, 12, 1, 12, 3, 11, 7, eastern)) == (
        "2026-12-01T17:03:11.000007Z"
    )


def test_time_cursor_is_unpadded_base64url_and_round_trips() -> None:
    """The cursor is the unpadded base64url of ["timestamp","id"], and
    decoding gives back exactly what was encoded."""
    moment = datetime.datetime(2026, 12, 1, 17, 3, 11, 482913, datetime.UTC)
    row_id = UUID("01960000-0000-7000-8000-0000000000aa")
    cursor = encode_time_cursor(moment, row_id)
    raw = b'["2026-12-01T17:03:11.482913Z","01960000-0000-7000-8000-0000000000aa"]'
    assert cursor == base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    assert "=" not in cursor
    assert decode_time_cursor(cursor) == (moment, row_id)

    def encoded(value: Any) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")

    for bad in (
        "%%%",
        encoded("not a list"),
        encoded(["2026-12-01T17:03:11.482913Z"]),
        encoded(["2026-12-01T17:03:11Z", str(row_id)]),
        encoded(["2026-12-01T17:03:11.482913Z", "not-a-uuid"]),
        encoded([1, 2]),
    ):
        with pytest.raises(ValueError):
            decode_time_cursor(bad)


# --- C2-20: the list -------------------------------------------------------


@pytest.mark.django_db
def test_audit_list_is_scoped_to_the_company_and_newest_first(
    world: World, two_companies: TwoCompanies
) -> None:
    """`GET /audit` returns only the caller's company's entries, newest
    first, each with the documented fields and labels."""
    unit = executed("create_unit", world.valid_payload("create_unit"), world.admin)
    proposed = run_command(
        "create_vendor", world.valid_payload("create_vendor"), world.agent
    )
    denied = run_command(
        "create_agent", world.valid_payload("create_agent"), world.actors["read_only"]
    )
    set_company(world.company.id)
    expected = [
        str(entry.id) for entry in AuditEntry.objects.order_by("-occurred_at", "-id")
    ]
    count_a, count_b = _audit_counts(two_companies)

    items = _items(world.client("read_only"))
    assert [item["id"] for item in items] == expected
    assert len(items) == count_a
    assert all(set(item) == ITEM_KEYS for item in items)
    times = [item["occurred_at"] for item in items]
    assert times == sorted(times, reverse=True)
    assert all(len(time) == 27 and time.endswith("Z") for time in times)

    newest, agent_item, staff_item = items[0], items[1], items[2]
    assert newest == {
        "id": str(denied.audit_id),
        "occurred_at": newest["occurred_at"],
        "association_id": None,
        "association_name": None,
        "actor_type": "staff",
        "actor_id": str(world.staff_ids["read_only"]),
        "actor_label": world.emails["read_only"],
        "command_name": "create_agent",
        "payload": newest["payload"],
        "outcome": "denied_permission",
        "proposal_id": None,
        "error_code": "forbidden",
        "error_detail": "forbidden",
        # A call that was denied was valid: it names the agent it would
        # have added, the third name the world made up in this test.
        "thing": {
            "kind": "named",
            "command_name": None,
            "name": "Valid Agent 3",
            "home": None,
            "invoice_number": None,
            "amount_cents": None,
            "day": None,
            "period": None,
            "version": None,
            "target": None,
        },
    }
    assert (agent_item["actor_type"], agent_item["actor_label"]) == (
        "agent",
        "Alder Agent",
    )
    assert agent_item["outcome"] == "proposed"
    assert agent_item["proposal_id"] == (proposed.result or {})["proposal_id"]
    assert (staff_item["association_id"], staff_item["association_name"]) == (
        str(world.association_id),
        "Alder Association 1",
    )
    assert staff_item["payload"]["label"]
    assert unit["unit_id"]
    # The oldest entry is the bootstrap call, made by the system.
    oldest = items[-1]
    assert (oldest["command_name"], oldest["actor_type"], oldest["actor_label"]) == (
        "bootstrap_company",
        "system",
        "system",
    )
    assert oldest["actor_id"] is None

    # Company B's staff see B's entries and none of A's.
    other_client = ApiClient()
    assert other_client.login(two_companies.b.admin_email).status_code == 200
    other_items = _items(other_client)
    assert len(other_items) == count_b
    assert not {item["id"] for item in other_items} & set(expected)
    assert ApiClient().get("/api/audit").status_code == 401


@pytest.mark.django_db
def test_audit_list_filters_each_narrow_the_result(world: World) -> None:
    """Each of the three filters narrows the list, they combine, and an
    unknown command name matches nothing."""
    first, second = world.company.association_ids
    run_command("create_vendor", {"name": "", "trade": "pool"}, world.admin)
    run_command(
        "create_unit", world.valid_payload("create_unit"), world.actors["read_only"]
    )
    client = world.client("accountant")
    everything = _items(client)

    def matching(**fields: Any) -> list[str]:
        return [
            item["id"]
            for item in everything
            if all(item[key] == value for key, value in fields.items())
        ]

    def filtered(**query: Any) -> list[str]:
        return [item["id"] for item in _items(client, {"limit": 200, **query})]

    for query in (
        {"association_id": str(first)},
        {"association_id": str(second)},
        {"command_name": "create_unit"},
        {"command_name": "bootstrap_company"},
        {"outcome": "executed"},
        {"outcome": "rejected_invalid"},
        {"outcome": "denied_permission"},
        {"outcome": "proposed"},
        {"command_name": "create_vendor", "outcome": "proposed"},
        {"association_id": str(first), "command_name": "set_ownership"},
    ):
        result = filtered(**query)
        assert result == matching(**query), query
        # Every filter here matches something, and less than everything.
        assert 0 < len(result) < len(everything), query

    assert filtered(command_name="no_such_command") == []
    assert filtered(outcome="failed") == []
    assert filtered(association_id=str(uuid4())) == []
    for outcome in OUTCOMES:
        assert client.get("/api/audit", {"outcome": outcome}).status_code == 200

    for bad in (
        "outcome=done",
        "outcome=",
        "association_id=not-a-uuid",
        "association_id=",
        "limit=0",
        "limit=201",
        "limit=abc",
        "cursor=%%%",
        "cursor=WyJvbmx5LW9uZSJd",
    ):
        response = client.client.get(f"/api/audit?{bad}")
        assert response.status_code == 422, bad
        assert isinstance(response.json()["detail"], list), bad
    assert client.get("/api/audit", {"cursor": ""}).status_code == 200


@pytest.mark.django_db
def test_audit_list_paging(two_companies: TwoCompanies) -> None:
    """Paging over 120 entries with limit=50 returns each exactly once,
    newest first, and the last page has no cursor."""
    email = "admin@paging-audit.example.com"
    with transaction.atomic():
        _, admin_id = create_company("Audit Paging Management", email, PASSWORD)
        admin = staff_actor(admin_id)
        # The bootstrap entry plus 119 commands: 120 entries.
        for number in range(119):
            executed("create_person", {"full_name": f"Paging Person {number}"}, admin)
        expected = [
            str(entry_id)
            for entry_id in AuditEntry.objects.order_by(
                "-occurred_at", "-id"
            ).values_list("id", flat=True)
        ]
    assert len(expected) == 120
    client = ApiClient()
    assert client.login(email).status_code == 200

    pages = []
    query: dict[str, Any] = {"limit": 50}
    for _ in range(3):
        response = client.get("/api/audit", query)
        assert response.status_code == 200
        pages.append(response.json())
        query = {"limit": 50, "cursor": pages[-1]["next_cursor"]}

    assert [len(page["items"]) for page in pages] == [50, 50, 20]
    assert pages[0]["next_cursor"] and pages[1]["next_cursor"]
    assert pages[2]["next_cursor"] is None
    seen = [item["id"] for page in pages for item in page["items"]]
    assert seen == expected
    assert len(set(seen)) == 120

    # The cursor is the documented encoding of the last row returned.
    last = pages[0]["items"][-1]
    raw = json.dumps([last["occurred_at"], last["id"]], separators=(",", ":"))
    assert pages[0]["next_cursor"] == (
        base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()
    )
    # The default page size is 50.
    assert len(client.get("/api/audit").json()["items"]) == 50
    # A filter pages too.
    filtered = client.get("/api/audit", {"command_name": "create_person", "limit": 100})
    assert len(filtered.json()["items"]) == 100
    assert filtered.json()["next_cursor"] is not None


# --- C2-17: a handler that fails -------------------------------------------


@pytest.mark.django_db
def test_failed_command_audited(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """protects=failures are recorded and leave no partial data;
    fails_when=rows remain after a raised exception, or no `failed` entry
    exists;
    no_claim=uses a handler patched to raise.
    """
    real_handle = CreateVendor.handle

    class LedgerOnFire(Exception):
        pass

    def write_then_raise(
        payload: CreateVendorPayload, ctx: CommandContext
    ) -> CreateVendorResult:
        # Real rows first, so there is something to roll back.
        real_handle(payload, ctx)
        Person.objects.create(company_id=ctx.company_id, full_name="Half Written")
        raise LedgerOnFire("the vendor's secret account number is 0000")

    payload = {"name": "Failing Pools", "trade": "pool"}
    client = world.client("admin")
    set_company(world.company.id)
    before = table_counts()

    with monkeypatch.context() as patch:
        patch.setattr(CreateVendor, "handle", staticmethod(write_then_raise))
        response = post_command(client, "create_vendor", payload, "failing-key")

    assert response.status_code == 500
    body = response.json()
    assert body == {
        "outcome": "failed",
        "error_code": "internal_error",
        "detail": "internal error",
        "audit_id": body["audit_id"],
    }
    set_company(world.company.id)
    # No partial rows: exactly one audit entry was added, and nothing else.
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    assert not Vendor.objects.filter(name="Failing Pools").exists()
    assert not Person.objects.filter(full_name="Half Written").exists()

    (entry,) = AuditEntry.objects.filter(outcome="failed")
    assert str(entry.id) == body["audit_id"]
    # The class name only: the exception's message stays out of the log.
    assert (entry.error_code, entry.error_detail) == ("internal_error", "LedgerOnFire")
    assert entry.payload == {**payload, "email": None, "phone": None}
    assert (entry.command_name, entry.idempotency_key) == (
        "create_vendor",
        "failing-key",
    )
    assert "secret" not in json.dumps(body)

    # The failure is listed, and the same key works once the handler does.
    listed = _items(client, {"outcome": "failed"})
    assert [item["id"] for item in listed] == [body["audit_id"]]
    assert listed[0]["error_detail"] == "LedgerOnFire"
    retry = post_command(client, "create_vendor", payload, "failing-key")
    assert retry.status_code == 200


# --- C2-18: requests that never reach a command ----------------------------


@pytest.mark.django_db
def test_unaudited_paths(world: World, two_companies: TwoCompanies) -> None:
    """protects=requests that never reach a command write nothing;
    fails_when=the audit count changes for any case in C2-18;
    no_claim=six cases only.
    """
    valid = {
        "idempotency_key": "unaudited-key",
        "payload": {"name": "Unaudited Pools", "trade": "pool"},
    }
    path = "/api/commands/create_vendor"
    client = world.client("admin")
    before = _audit_counts(two_companies)
    statuses = {}

    # 1. No session.
    statuses["no session"] = ApiClient().post(path, valid).status_code
    # 2. A session, but no X-CSRFToken header.
    statuses["no csrf token"] = client.post(path, valid, csrf=False).status_code
    # 3. A path that is not a registered command.
    statuses["no such command"] = client.post(
        "/api/commands/no_such_command", valid
    ).status_code
    # 4. A body that is not JSON.
    statuses["not json"] = client.post(path, "{not json").status_code
    # 5. A body over 2 MiB, which is the limit since M1 child 7.
    oversized = {**valid, "payload": {"name": "x" * 2_100_000, "trade": "pool"}}
    statuses["over 2 MiB"] = client.post(path, oversized).status_code
    # 6. A list request that fails validation.
    statuses["limit=0"] = client.client.get("/api/audit?limit=0").status_code

    assert statuses == {
        "no session": 401,
        "no csrf token": 403,
        "no such command": 404,
        "not json": 400,
        "over 2 MiB": 400,
        "limit=0": 422,
    }
    assert _audit_counts(two_companies) == before
    set_company(world.company.id)
    assert not Vendor.objects.filter(name="Unaudited Pools").exists()

    # The same request with nothing wrong with it is audited, so the count
    # above is one that moves.
    assert client.post(path, valid).status_code == 200
    after = _audit_counts(two_companies)
    assert after == (before[0] + 1, before[1])


# --- The validation handler ------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("body", "detail", "payload", "key"),
    [
        (
            {"payload": {"name": "Keyless Pools", "trade": "pool"}},
            "idempotency_key: missing",
            {"name": "Keyless Pools", "trade": "pool"},
            None,
        ),
        (
            {"idempotency_key": "", "payload": {"name": "Pools", "trade": "pool"}},
            "idempotency_key: string_too_short",
            {"name": "Pools", "trade": "pool"},
            None,
        ),
        (
            {"idempotency_key": "k" * 201, "payload": {"name": "P", "trade": "pool"}},
            "idempotency_key: string_too_long",
            {"name": "P", "trade": "pool"},
            None,
        ),
        (
            {"idempotency_key": 7, "payload": {"name": "", "trade": "pool"}},
            "idempotency_key: string_type; payload.name: string_too_short",
            {"name": "", "trade": "pool"},
            None,
        ),
        ({"idempotency_key": "no-payload"}, "payload: missing", {}, "no-payload"),
        (
            {"idempotency_key": "list-payload", "payload": ["name"]},
            "payload: model_type",
            {},
            "list-payload",
        ),
        ({}, "idempotency_key: missing; payload: missing", {}, None),
        (["not", "an", "object"], "body: model_type", {}, None),
    ],
)
def test_refused_command_request_is_audited(
    world: World, body: Any, detail: str, payload: dict[str, Any], key: str | None
) -> None:
    """A command request Ninja refuses is answered 422 in the command error
    shape and audited: the payload if it was an object, the key if it was
    usable, and a detail with every leading `body` dropped."""
    client = world.client("manager")
    set_company(world.company.id)
    before = table_counts()

    response = client.post("/api/commands/create_vendor", body)

    assert response.status_code == 422, response.content
    answer = response.json()
    assert answer == {
        "outcome": "rejected_invalid",
        "error_code": "validation_error",
        "detail": detail,
        "audit_id": answer["audit_id"],
    }
    set_company(world.company.id)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    entry = AuditEntry.objects.get(pk=answer["audit_id"])
    assert (
        entry.command_name,
        entry.outcome,
        entry.error_code,
        entry.error_detail,
    ) == (
        "create_vendor",
        "rejected_invalid",
        "validation_error",
        detail,
    )
    assert (entry.payload, entry.idempotency_key) == (payload, key)
    assert (entry.actor_type, entry.actor_id) == ("staff", world.staff_ids["manager"])
    assert entry.association_id is None


@pytest.mark.django_db
def test_validation_error_text_is_the_same_over_http_and_in_process(
    world: World,
) -> None:
    """A bad payload field reads `payload.<field>: <type>` whichever way the
    call came in."""
    bad = {"name": "", "trade": "baking"}
    over_http = post_command(world.client("admin"), "create_vendor", bad)
    in_process = run_command("create_vendor", bad, world.admin)
    assert over_http.json()["detail"] == in_process.detail
    assert in_process.detail == (
        "payload.name: string_too_short; payload.trade: literal_error"
    )


@pytest.mark.django_db
def test_other_endpoints_keep_ninjas_validation_body(world: World) -> None:
    """A 422 from any endpoint that is not a command keeps Ninja's default
    body and writes nothing."""
    client = world.client("admin")
    set_company(world.company.id)
    before = AuditEntry.objects.count()

    listing = client.client.get("/api/associations?limit=0")
    assert listing.status_code == 422
    assert set(listing.json()) == {"detail"}
    assert listing.json()["detail"][0]["loc"] == ["query", "limit"]

    login = ApiClient().post("/api/auth/login", {"email": "someone@example.com"})
    assert login.status_code == 422
    assert set(login.json()) == {"detail"}

    set_company(world.company.id)
    assert AuditEntry.objects.count() == before
