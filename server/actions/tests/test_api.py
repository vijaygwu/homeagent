"""Commands and proposals over HTTP: statuses, bodies, and the company
fence as a signed-in staff user meets it."""

from collections.abc import Callable
from typing import Any

import pytest

from actions.models import Proposal
from actions.registry import registered_commands
from actions.tests.world import (
    World,
    post_command,
    table_counts,
    table_rows,
)
from agents.tests.check_rows import one_of_each as one_of_each_of_checks
from architectural.tests.raw_rows import (
    one_of_each as one_of_each_of_architectural_requests,
)
from assistant.tests.raw_rows import one_of_each as one_of_each_of_questions
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from correspondence.tests.raw_rows import one_of_each as one_of_each_of_owner_mail
from inspections.tests.raw_rows import one_of_each
from onboarding.tests.raw_rows import one_of_each as one_of_each_of_rule_sheet
from reserves.tests.raw_rows import one_of_each as one_of_each_of_reserve_plans
from tenancy.context import set_company
from tenancy.models import Vendor
from vendorportal.tests.raw_rows import one_of_each as one_of_each_of_vendor_portal
from vendors.tests.raw_rows import one_of_each as one_of_each_of_insurance


def _unit_payload(world: World, label: str) -> dict[str, Any]:
    return {
        "association_id": str(world.association_id),
        "label": label,
        "street": "1 Listing Way",
        "city": "Springfield",
        "postal_code": "00000",
    }


@pytest.mark.django_db
def test_denied_call_is_403_audited_and_changes_nothing(world: World) -> None:
    """A role outside the command's roles gets 403 `forbidden` over HTTP,
    one audit entry, and no other row; the key is free afterwards."""
    payload = world.valid_payload("create_association")
    client = world.client("read_only")
    set_company(world.company.id)
    before = table_counts()

    response = post_command(client, "create_association", payload, "denied-key")

    assert response.status_code == 403
    body = response.json()
    assert (body["outcome"], body["error_code"], body["detail"]) == (
        "denied_permission",
        "forbidden",
        "forbidden",
    )
    set_company(world.company.id)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    entry = AuditEntry.objects.get(pk=body["audit_id"])
    assert (entry.outcome, entry.error_code, entry.actor_id) == (
        "denied_permission",
        "forbidden",
        world.actors["read_only"].id,
    )
    # The same key, sent by someone who may, is not a replay of the refusal.
    allowed = run_command("create_association", payload, world.admin, "denied-key")
    assert (allowed.outcome, allowed.replayed) == ("executed", False)


# --- C2-4: ids from another company ----------------------------------------

# For every command that takes an id: each way of putting one of company B's
# ids into an otherwise valid payload. `a` is the caller's world, `b` is B.
CROSS_COMPANY: dict[str, list[Callable[[World, Any], dict[str, Any]]]] = {
    "create_unit": [
        lambda a, b: {
            **a.valid_payload("create_unit"),
            "association_id": str(b.association_ids[0]),
        },
    ],
    "set_ownership": [
        lambda a, b: {
            **a.valid_payload("set_ownership"),
            "unit_id": str(b.unit_ids[0]),
        },
        lambda a, b: {
            **a.valid_payload("set_ownership"),
            "person_ids": [str(a.company.person_ids[0]), str(b.person_ids[0])],
        },
    ],
    "set_residency": [
        lambda a, b: {
            **a.valid_payload("set_residency"),
            "unit_id": str(b.unit_ids[0]),
        },
        lambda a, b: {
            **a.valid_payload("set_residency"),
            "person_ids": [str(b.person_ids[1])],
        },
    ],
    "set_board_seat": [
        lambda a, b: {
            **a.valid_payload("set_board_seat"),
            "association_id": str(b.association_ids[0]),
        },
        lambda a, b: {
            **a.valid_payload("set_board_seat"),
            "person_id": str(b.person_ids[0]),
        },
    ],
    "update_vendor": [
        lambda a, b: {"vendor_id": str(b.vendor_id), "name": "Taken Over"},
    ],
    "assign_staff": [
        lambda a, b: {
            **a.valid_payload("assign_staff"),
            "association_id": str(b.association_ids[0]),
        },
        lambda a, b: {
            **a.valid_payload("assign_staff"),
            "staff_user_id": str(b.admin_id),
        },
        lambda a, b: {
            "association_id": str(b.association_ids[0]),
            "staff_user_id": str(b.admin_id),
            "assigned": False,
        },
    ],
    "set_autonomy_level": [
        lambda a, b: {
            "association_id": str(b.association_ids[0]),
            "command_name": "create_unit",
            "level": "auto",
        },
    ],
    "set_spend_cap": [
        lambda a, b: {
            "association_id": str(b.association_ids[0]),
            "command_name": "test_spend",
            "cap_cents": 10**12,
        },
    ],
    "approve_proposal": [lambda a, b: {"proposal_id": str(b.proposal_id)}],
    "reject_proposal": [lambda a, b: {"proposal_id": str(b.proposal_id)}],
    "test_spend": [
        lambda a, b: {"association_id": str(b.association_ids[0]), "amount_cents": 1},
    ],
}


def _commands_that_take_an_id() -> set[str]:
    """Commands of server/actions/commands/ whose payload has a field naming
    another row. The ledger's commands get the same check from
    `test_cross_company_ledger_commands`."""
    return {
        name
        for name, command in registered_commands().items()
        if command.__module__.startswith("actions.commands.")
        and any(
            field.endswith(("_id", "_ids")) for field in command.Payload.model_fields
        )
    }


@pytest.mark.django_db
def test_cross_company_commands(world: World, two_companies: TwoCompanies) -> None:
    """protects=no command changes another company's rows;
    fails_when=a command with B's ids returns anything but `not_found`, or
    a row of B changes;
    no_claim=covers the registered commands that take an id.
    """
    assert set(CROSS_COMPANY) == _commands_that_take_an_id()
    b = two_companies.b
    set_company(b.id)
    # The fixture holds no row of the inspections' ten tables
    # (docs/specs/m4-7-1-inspections.md, "Fixture"): B is given one of each.
    one_of_each(b.id, b.association_ids[0], b.unit_ids[0], b.document_id)
    # Nor of the three tables of owners' emails
    # (docs/specs/m4-2-1-owner-emails.md, "Fixture"): B is given one of each.
    one_of_each_of_owner_mail(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of owners' questions
    # (docs/specs/m4-3-homeowner-assistant.md): B is given one of each.
    one_of_each_of_questions(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of the vendor's portal
    # (docs/specs/m3-5-a-vendors-own-view.md, "Fixture"): B is given one of
    # each, for its own vendor.
    one_of_each_of_vendor_portal(b.id)
    # Nor of the four tables of architectural requests
    # (docs/specs/m2-3-architectural-requests.md): B is given one of
    # each.
    one_of_each_of_architectural_requests(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of what insurance a vendor must carry
    # (docs/specs/v3-insurance-required.md): B is given one of each.
    one_of_each_of_insurance(b.id)
    # Nor of the three tables of an association's rule sheet
    # (docs/specs/m5-1-association-onboarding.md): B is given one of each.
    one_of_each_of_rule_sheet(b.id, b.association_ids[0], b.document_id)
    # Nor of the table of reserve plans
    # (docs/specs/f1-reserve-fund-planner.md): B is given one, from the
    # month it has closed.
    one_of_each_of_reserve_plans(b.id)
    # Nor of the three tables of the invoice agent's track record
    # (docs/specs/a1-agent-track-record.md): B is given one of each.
    one_of_each_of_checks(b.id)
    b_before = table_rows()
    assert all(b_before.values())

    client = world.client("admin")
    calls = 0
    for name, builders in CROSS_COMPANY.items():
        for build in builders:
            payload = build(world, b)
            set_company(world.company.id)
            a_before = table_counts()
            response = post_command(client, name, payload)
            calls += 1
            assert response.status_code == 404, (name, payload, response.content)
            body = response.json()
            assert (body["outcome"], body["error_code"], body["detail"]) == (
                "rejected_invalid",
                "not_found",
                "not found",
            ), (name, payload)
            set_company(world.company.id)
            # Nothing of A's changed either, beyond the audit entry.
            assert table_counts() == {
                **a_before,
                "audit_entry": a_before["audit_entry"] + 1,
            }, name
            entry = AuditEntry.objects.get(pk=body["audit_id"])
            # The refused reference is not recorded as the entry's association.
            assert (entry.outcome, entry.association_id) == ("rejected_invalid", None)
    assert calls == sum(len(builders) for builders in CROSS_COMPANY.values())

    set_company(b.id)
    assert table_rows() == b_before


@pytest.mark.django_db
def test_missing_row_and_other_companys_row_look_the_same(
    world: World, two_companies: TwoCompanies
) -> None:
    """An id that exists nowhere and an id from another company both give
    404 `not found`, with the same body apart from the audit id."""
    client = world.client("admin")
    bodies = []
    for vendor_id in (
        str(two_companies.b.vendor_id),
        "01960000-0000-7000-8000-00000000dead",
    ):
        response = post_command(
            client, "update_vendor", {"vendor_id": vendor_id, "phone": "555-0100"}
        )
        assert response.status_code == 404
        body = response.json()
        del body["audit_id"]
        bodies.append(body)
    assert bodies[0] == bodies[1]


# --- Replays and proposal decisions ----------------------------------------


@pytest.mark.django_db
def test_replay_over_http_is_200_with_the_same_body(world: World) -> None:
    """Over HTTP a replay answers 200 with the first call's body, and the
    same key with another payload answers 409."""
    client = world.client("admin")
    payload = {"name": "Http Replay Pools", "trade": "pool"}
    first = post_command(client, "create_vendor", payload, "http-key")
    second = post_command(client, "create_vendor", payload, "http-key")
    assert (first.status_code, second.status_code) == (200, 200)
    assert second.json() == first.json()
    set_company(world.company.id)
    assert Vendor.objects.filter(name="Http Replay Pools").count() == 1

    other = post_command(
        client, "create_vendor", {**payload, "trade": "hvac"}, "http-key"
    )
    assert other.status_code == 409
    assert other.json()["error_code"] == "key_reuse_mismatch"


@pytest.mark.django_db
def test_proposal_decisions_over_http(world: World) -> None:
    """Over HTTP an approval answers 200 with the stored command's result,
    and a second decision answers 409 `proposal_not_pending`."""
    payload = world.valid_payload("create_vendor")
    proposal_id = str(world.propose("create_vendor", payload))
    client = world.client("accountant")

    approved = post_command(client, "approve_proposal", {"proposal_id": proposal_id})
    assert approved.status_code == 200
    set_company(world.company.id)
    vendor = Vendor.objects.get(name=payload["name"])
    assert approved.json()["result"] == {
        "proposal_id": proposal_id,
        "status": "approved",
        "result": {"vendor_id": str(vendor.id)},
    }

    for name in ("approve_proposal", "reject_proposal"):
        late = post_command(client, name, {"proposal_id": proposal_id})
        assert late.status_code == 409, name
        assert late.json()["error_code"] == "proposal_not_pending"


# --- GET /api/proposals -----------------------------------------------------


@pytest.mark.django_db
def test_proposals_list_is_scoped_filtered_and_newest_first(
    world: World, two_companies: TwoCompanies
) -> None:
    """`GET /proposals?status=pending` returns only pending proposals of
    the caller's company, newest first, each with who proposed it."""
    fixture_proposal = world.company.proposal_id
    first = world.propose("create_unit", _unit_payload(world, "L1"))
    second = world.pending_proposal()
    third = world.pending_proposal()
    executed("approve_proposal", {"proposal_id": str(second)}, world.admin)
    executed("reject_proposal", {"proposal_id": str(third)}, world.admin)
    client = world.client("read_only")

    def ids(query: dict[str, Any]) -> list[str]:
        response = client.get("/api/proposals", query)
        assert response.status_code == 200, response.content
        assert response.json()["next_cursor"] is None
        return [item["id"] for item in response.json()["items"]]

    assert ids({}) == [str(p) for p in (third, second, first, fixture_proposal)]
    assert ids({"status": "pending"}) == [str(first), str(fixture_proposal)]
    assert ids({"status": "approved"}) == [str(second)]
    assert ids({"status": "rejected"}) == [str(third)]
    assert str(two_companies.b.proposal_id) not in ids({})

    item = client.get("/api/proposals", {"status": "pending"}).json()["items"][0]
    set_company(world.company.id)
    proposal = Proposal.objects.get(pk=first)
    assert item == {
        "id": str(first),
        "command_name": "create_unit",
        "association_id": str(world.association_id),
        "payload": _unit_payload(world, "L1"),
        "reason": "suggest",
        "proposed_by": {"agent_id": str(world.agent.id), "name": "Alder Agent"},
        "status": "pending",
        "created_at": proposal.created_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "withheld": False,
    }
    assert len(item["created_at"]) == 27

    # The other company's staff see their own proposal and none of these.
    other = two_companies.b
    other_client = ApiClient()
    assert other_client.login(other.admin_email).status_code == 200
    listing = other_client.get("/api/proposals", {"status": "pending"}).json()
    assert [item["id"] for item in listing["items"]] == [str(other.proposal_id)]


@pytest.mark.django_db
def test_proposals_list_pages_and_validates(world: World) -> None:
    """The list pages by cursor with no row repeated or skipped; a status
    outside the three, a bad limit or a bad cursor is 422; no session is 401."""
    created = [world.pending_proposal() for _ in range(6)]
    expected = [str(p) for p in reversed(created)] + [str(world.company.proposal_id)]
    client = world.client("manager")

    seen: list[str] = []
    query: dict[str, Any] = {"limit": 3}
    for _ in range(3):
        page = client.get("/api/proposals", query).json()
        seen += [item["id"] for item in page["items"]]
        if page["next_cursor"] is None:
            break
        query = {"limit": 3, "cursor": page["next_cursor"]}
    assert seen == expected
    assert client.get("/api/proposals", {"cursor": ""}).status_code == 200

    for bad in ("status=waiting", "status=", "limit=0", "limit=201", "cursor=%%%"):
        response = client.client.get(f"/api/proposals?{bad}")
        assert response.status_code == 422, bad
        assert isinstance(response.json()["detail"], list)

    assert ApiClient().get("/api/proposals").status_code == 401


# --- An operation that stands for a command ---------------------------------


@pytest.mark.django_db
def test_a_refused_body_of_an_operation_that_stands_for_a_command(
    world: World,
) -> None:
    """protects=a body Ninja refuses leaves the trace of the command it
    was for, and of an operation that takes what a payload must not hold,
    a file's bytes, nothing of the body is kept but its idempotency key
    (docs/specs/m4-7-1-inspections.md, "Where the bytes travel");
    fails_when=`OPERATIONS_FOR_A_COMMAND` holds anything but the one
    entry, `inspection_photograph_upload` for `add_inspection_photograph`;
    a refused body of that operation is answered anything but 422 in a
    command's body, or leaves another trace than one audit entry of that
    command, `rejected_invalid`, `validation_error`, by the person who
    sent it, with the body's idempotency key and the payload `{}`,
    though the body held a text and a `payload` object written in by
    hand; a refused body of the command's own operation no longer keeps
    its `payload` object as it came; or a request Ninja refuses for an
    operation that is in neither table, the staff's or one that needs no
    session, is answered anything but Ninja's own `{"detail": [...]}`,
    or writes a row;
    no_claim=one refused body of each kind, sent by a manager; what the
    operation does with a body that is valid is the inspections' own
    tests'.
    """
    from actions.api import OPERATIONS_FOR_A_COMMAND

    assert OPERATIONS_FOR_A_COMMAND == {
        "inspection_photograph_upload": "add_inspection_photograph"
    }
    client = world.client("manager")
    manager_id = world.staff_ids["manager"]
    # A made-up text in base64, where a file's would stand.
    text = "QSBtYWRlLXVwIHRleHQsIHdoZXJlIGEgZmlsZSdzIHdvdWxkIHN0YW5kLg=="
    by_hand = {"image_base64": text, "note": "written in by hand"}
    set_company(world.company.id)
    before = table_counts()

    # The operation that stands for the command: its body is not valid,
    # since its round is no id and it holds one name more.
    refused = client.post(
        "/api/inspection-photographs",
        {
            "idempotency_key": "refused-upload",
            "round_id": "not-an-id",
            "unit_id": str(world.company.unit_ids[0]),
            "image_base64": text,
            "payload": by_hand,
        },
    )
    assert refused.status_code == 422, refused.content
    answer = refused.json()
    assert set(answer) == {"outcome", "error_code", "detail", "audit_id"}
    assert (answer["outcome"], answer["error_code"]) == (
        "rejected_invalid",
        "validation_error",
    )
    assert text not in refused.content.decode()
    set_company(world.company.id)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    entry = AuditEntry.objects.get(pk=answer["audit_id"])
    assert (
        entry.command_name,
        entry.outcome,
        entry.error_code,
        entry.payload,
        entry.idempotency_key,
        entry.actor_type,
        entry.actor_id,
        entry.association_id,
    ) == (
        "add_inspection_photograph",
        "rejected_invalid",
        "validation_error",
        {},
        "refused-upload",
        "staff",
        manager_id,
        None,
    )
    assert text not in (entry.error_detail or "")

    # The command's own operation is as it was: a refused body's
    # `payload` object is kept as it came.
    kept = post_command(client, "add_inspection_photograph", by_hand, "refused-command")
    assert kept.status_code == 422, kept.content
    set_company(world.company.id)
    entry = AuditEntry.objects.get(pk=kept.json()["audit_id"])
    assert (
        entry.command_name,
        entry.outcome,
        entry.error_code,
        entry.payload,
        entry.idempotency_key,
    ) == (
        "add_inspection_photograph",
        "rejected_invalid",
        "validation_error",
        by_hand,
        "refused-command",
    )

    # An operation that is in neither table: Ninja's own answer, and
    # nothing written. The first two have a staff session behind them,
    # the third needs none and is sent a body with a payload object.
    before = table_counts()
    for response in (
        client.client.get("/api/proposals?limit=0"),
        client.client.get("/api/audit?outcome=unknown"),
        client.post(
            "/api/auth/login", {"idempotency_key": "refused-login", "payload": by_hand}
        ),
    ):
        assert response.status_code == 422, response.content
        assert set(response.json()) == {"detail"}
        assert isinstance(response.json()["detail"], list)
    set_company(world.company.id)
    assert table_counts() == before
