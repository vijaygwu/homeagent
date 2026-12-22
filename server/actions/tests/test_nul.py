"""A NUL character in a call: refused like any other text that is not valid,
with one audit entry, in process and over HTTP."""

from typing import Any

import pytest

from actions.commands.create_vendor import CreateVendorPayload
from actions.execute import execute
from actions.registry import registered_commands
from actions.tests.world import World, audit_entry_of, post_command, table_counts
from audit.models import AuditEntry
from tenancy.context import set_company

SHOWN = "\N{SYMBOL FOR NULL}"


def _one_entry_more(before: dict[str, int]) -> dict[str, int]:
    return {**before, "audit_entry": before["audit_entry"] + 1}


@pytest.mark.django_db
@pytest.mark.parametrize("command", sorted(registered_commands()))
def test_every_command_refuses_a_nul_in_each_field(world: World, command: str) -> None:
    """protects=every call leaves one audit entry, whatever text it holds;
    fails_when=a NUL in a field of a command's payload, or in a name it
    does not know, raises, is carried out or writes anything but one entry;
    no_claim=payloads that are not valid otherwise: a valid one with a NUL
    is the next test's, for one command.
    """
    fields = registered_commands()[command].Payload.model_fields
    calls: list[dict[str, Any]] = [{"un\x00known": "x"}]
    calls += [{name: "a\x00b"} for name in fields]
    for number, payload in enumerate(calls):
        before = table_counts()
        outcome = execute(command, payload, f"nul-{number}", world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        )
        assert table_counts() == _one_entry_more(before)


@pytest.mark.django_db
@pytest.mark.parametrize("as_instance", [False, True])
def test_the_entry_shows_where_the_nul_stood(world: World, as_instance: bool) -> None:
    """protects=a refused call can be read in the audit log;
    fails_when=the detail names another field, the entry drops the
    character without a mark, or a payload taken as valid is let through;
    no_claim=how a page draws the mark.
    """
    payload: Any = {"name": "Al\x00der", "trade": "pool"}
    if as_instance:
        payload = CreateVendorPayload.model_validate(payload)
    outcome = execute("create_vendor", payload, "nul-key", world.admin)
    assert outcome.detail == "payload.name: nul_character"
    entry = audit_entry_of(outcome)
    assert entry.error_detail == outcome.detail
    assert entry.payload["name"] == f"Al{SHOWN}der"
    # The key is free: the same call without the character is carried out.
    mended = execute(
        "create_vendor", {"name": "Alder", "trade": "pool"}, "nul-key", world.admin
    )
    assert (mended.outcome, mended.replayed) == ("executed", False)


@pytest.mark.django_db
def test_a_nul_in_an_unknown_name_is_shown_in_the_detail(world: World) -> None:
    """protects=a name the caller made up stands in the detail, which is a
    text of the database too;
    fails_when=the refusal raises, or the detail keeps the character;
    no_claim=nothing of names without one.
    """
    outcome = execute(
        "create_vendor",
        {"name": "Alder", "trade": "pool", "a\x00b": ["c\x00"]},
        "nul-name",
        world.admin,
    )
    assert outcome.detail == f"payload.a{SHOWN}b: extra_forbidden"
    assert audit_entry_of(outcome).payload[f"a{SHOWN}b"] == [f"c{SHOWN}"]


@pytest.mark.django_db
def test_a_key_with_a_nul_raises_and_writes_nothing(world: World) -> None:
    """protects=a key that cannot be stored is a caller's mistake, as one
    of the wrong length is;
    fails_when=it reaches the database;
    no_claim=over HTTP, which is the next test's.
    """
    before = table_counts()
    with pytest.raises(ValueError, match="NUL"):
        execute(
            "create_vendor", world.valid_payload("create_vendor"), "k\x00", world.admin
        )
    assert table_counts() == before


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("payload", "key", "detail", "stored_key"),
    [
        (
            {"name": "Al\x00der", "trade": "pool"},
            "nul-http",
            "payload.name: nul_character",
            "nul-http",
        ),
        (
            {"name": "Alder", "trade": "p\x00"},
            "nul-http",
            "payload.trade: literal_error",
            "nul-http",
        ),
        (
            {"name": "Alder", "trade": "pool"},
            "k\x00",
            "idempotency_key: nul_character",
            None,
        ),
    ],
)
def test_over_http_a_nul_is_422_and_audited(
    world: World,
    payload: dict[str, Any],
    key: str,
    detail: str,
    stored_key: str | None,
) -> None:
    """protects=a person whose text holds a NUL is told so, and not that the
    server failed;
    fails_when=the answer is a 500, or leaves anything but one entry;
    no_claim=the words a page writes for it.
    """
    client = world.client("admin")
    set_company(world.company.id)
    before = table_counts()
    response = post_command(client, "create_vendor", payload, key)
    assert response.status_code == 422, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"], body["detail"]) == (
        "rejected_invalid",
        "validation_error",
        detail,
    )
    set_company(world.company.id)
    assert table_counts() == _one_entry_more(before)
    entry = AuditEntry.objects.get(pk=body["audit_id"])
    assert entry.idempotency_key == stored_key
    assert entry.payload["trade"] == payload["trade"].replace("\x00", SHOWN)
