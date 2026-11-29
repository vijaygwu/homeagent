"""The two read endpoints of board packets (P2-9 and P2-10): the packets of
an association, and one packet as it was saved.
"""

import copy
import json
import re
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from ledger.api import MAX_SAFE_CENTS
from ledger.models import Period
from ledger.tests.actors import system_actor
from ledger.tests.books import books_of, new_association, new_books
from ledger.tests.closing import close
from packets import api as packets_api
from packets.commands import make_board_packet
from packets.content import CONTENT_KEYS as BUILT_KEYS
from packets.content import build_content, summarize
from packets.tests.support import (
    CONTENT_KEYS,
    REPO_ROOT,
    insert_packet,
    make_packet,
    packet_books,
    packet_payload,
    read_sample,
)
from tenancy.context import set_company

MISSING = "01960000-0000-7000-8000-00000000dead"
NOT_FOUND = {"detail": "not found"}
ISO_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z")
# The keys of a packet as the endpoint answers it, in the spec's order.
PACKET_KEYS = [
    "id",
    "association",
    "period",
    "version",
    "latest_version",
    "latest_id",
    "content_version",
    "note",
    "made_at",
    "made_by",
    "content",
]
ITEM_KEYS = ["id", "period", "version", "has_note", "made_at", "made_by"]


def _list_url(association_id: UUID | str) -> str:
    return f"/api/associations/{association_id}/board-packets"


def _url(packet_id: UUID | str) -> str:
    return f"/api/board-packets/{packet_id}"


def _packet(client: ApiClient, packet_id: UUID | str) -> dict[str, Any]:
    response = client.get(_url(packet_id))
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert list(body) == PACKET_KEYS
    return body


def _listed(client: ApiClient, association_id: UUID | str) -> dict[str, Any]:
    response = client.get(_list_url(association_id))
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert list(body) == ["association", "items", "drafts_to_decide"]
    for item in body["items"]:
        assert list(item) == ITEM_KEYS
        assert list(item["period"]) == ["label", "first_day", "last_day"]
        assert ISO_UTC.fullmatch(item["made_at"])
    return body


# --- What is answered -------------------------------------------------------------


@pytest.mark.django_db
def test_saved_packet_reads_back_equal(world: World) -> None:
    """protects=a packet of version 1 is answered exactly as it was saved,
    today and after any later change;
    fails_when=the endpoint drops, adds or changes a key or a value of the
    saved content;
    no_claim=one hand-written sample and one made by the command.
    """
    client = world.client("read_only")
    set_company(world.company.id)

    # The packet of P2-1, made by the command.
    made = packet_books(world)
    note = "Two lines.\nThe second."
    stored = make_packet(world.actors["manager"], made.association_id, "2025-02", note)
    body = _packet(client, stored.id)
    set_company(world.company.id)
    assert body["content"] == stored.content
    assert set(body["content"]) == CONTENT_KEYS == set(BUILT_KEYS)
    period = Period.objects.get(pk=made.books.periods["2025-02"].id)
    assert period.status == "closed" and period.closed_at is not None
    assert {key: body[key] for key in PACKET_KEYS[:-1]} == {
        "id": str(stored.id),
        "association": {
            "id": str(made.association_id),
            "name": body["content"]["balance_sheet"]["association"]["name"],
        },
        "period": {
            "label": "2025-02",
            "first_day": "2025-02-01",
            "last_day": "2025-02-28",
            "closed_at": iso_utc(period.closed_at),
        },
        "version": 1,
        "latest_version": 1,
        "latest_id": str(stored.id),
        "content_version": 1,
        "note": note,
        "made_at": body["made_at"],
        "made_by": {
            "type": "staff",
            "id": str(world.staff_ids["manager"]),
            "email": world.emails["manager"],
        },
    }
    assert ISO_UTC.fullmatch(body["made_at"])
    assert ISO_UTC.fullmatch(body["period"]["closed_at"])
    assert (
        body["period"]["closed_at"]
        == body["content"]["balance_sheet"]["period"]["closed_at"]
    )

    # The sample file: a whole answer of this endpoint, hand-written for a
    # packet of content_version 1. Its content, stored here beside another
    # association's closed month, is answered equal as JSON: nothing is
    # dropped and nothing added.
    sample = read_sample()
    assert list(sample) == PACKET_KEYS
    assert sample["content_version"] == 1
    content = sample["content"]
    assert set(content) == CONTENT_KEYS
    # It is the sample the spec asks for: two funds, a budget, a note, two
    # bank accounts and three payments, and a summary that follows its
    # parts.
    assert [fund["code"] for fund in content["balance_sheet"]["funds"]] == [
        "operating",
        "reserve",
    ]
    assert content["income_statement"]["budget"] is not None
    assert sample["note"] and "\n" in sample["note"]
    assert len(content["bank_accounts"]) == 2 and len(content["payments"]) == 3
    parts = {key: value for key, value in content.items() if key != "summary"}
    assert summarize(parts) == content["summary"]
    books = books_of(world.company.association_ids[1])
    saved = insert_packet(
        books,
        "2025-01",
        2,
        note=sample["note"],
        content=json.dumps(content),
        made_by_type="staff",
        made_by_id=world.staff_ids["accountant"],
    )
    answered = _packet(client, saved)
    assert answered["content"] == content
    assert answered["note"] == sample["note"]
    assert answered["content_version"] == sample["content_version"]
    # Each part on its own, so that a failure names the part.
    for key in sorted(CONTENT_KEYS):
        assert answered["content"][key] == content[key], key
    # What is not saved with the content is read when the packet is
    # opened: the association of the row, not the one the content names.
    assert answered["association"] == {
        "id": str(books.association_id),
        "name": "Alder Association 2",
    }
    assert answered["made_by"]["email"] == world.emails["accountant"]
    assert (answered["version"], answered["latest_version"]) == (2, 2)

    # A key the shape of version 1 does not have is not answered, and a
    # key it has cannot be missing: the saved content and the answer would
    # differ, which is what holds the shape to account.
    extra = copy.deepcopy(content)
    extra["summary"]["bank"]["reconciled"] = 2
    with_extra = insert_packet(books, "2025-01", 3, content=json.dumps(extra))
    assert _packet(client, with_extra)["content"] != extra
    assert _packet(client, with_extra)["content"] == content


@pytest.mark.django_db
def test_packet_list_endpoint(world: World) -> None:
    """The list endpoint returns the association and its packets, the
    latest month first and within a month the highest version first, with
    `has_note` true only for one with a note; and the association's name
    with an empty list for an association with no packet and for one with
    no ledger."""
    made = packet_books(world)
    association_id = made.association_id
    admin = world.admin
    # Made in an order that is not the order they are listed in.
    january_1 = make_packet(admin, association_id, "2025-01", "January's.")
    february_1 = make_packet(world.actors["manager"], association_id, "2025-02")
    january_2 = make_packet(world.actors["accountant"], association_id, "2025-01")
    february_2 = make_packet(admin, association_id, "2025-02", "x")
    february_3 = make_packet(admin, association_id, "2025-02", None)

    client = world.client("read_only")
    body = _listed(client, association_id)
    set_company(world.company.id)
    assert body["association"] == {
        "id": str(association_id),
        "name": february_1.content["balance_sheet"]["association"]["name"],
    }
    assert [
        (item["id"], item["period"]["label"], item["version"], item["has_note"])
        for item in body["items"]
    ] == [
        (str(february_3.id), "2025-02", 3, False),
        (str(february_2.id), "2025-02", 2, True),
        (str(february_1.id), "2025-02", 1, False),
        (str(january_2.id), "2025-01", 2, False),
        (str(january_1.id), "2025-01", 1, True),
    ]
    assert body["items"][0]["period"] == {
        "label": "2025-02",
        "first_day": "2025-02-01",
        "last_day": "2025-02-28",
    }
    assert body["items"][-1]["period"] == {
        "label": "2025-01",
        "first_day": "2025-01-01",
        "last_day": "2025-01-31",
    }
    assert [item["made_by"] for item in body["items"]][1:4] == [
        {
            "type": "staff",
            "id": str(world.staff_ids[role]),
            "email": world.emails[role],
        }
        for role in ("admin", "manager", "accountant")
    ]
    # The list holds no content and no note.
    assert "content" not in json.dumps(body) and "January's." not in json.dumps(body)

    # An association with a ledger and no packet, and one with no ledger:
    # its name and an empty list.
    no_packet = new_books(admin)
    no_ledger = new_association(admin, "No Ledger Association")
    for other, name in (
        (no_packet.association_id, None),
        (no_ledger, "No Ledger Association"),
        (world.association_id, "Alder Association 1"),
    ):
        answered = _listed(client, other)
        assert answered["items"] == []
        assert answered["association"]["id"] == str(other)
        if name is not None:
            assert answered["association"]["name"] == name
    # The ledger's own endpoints answer 404 for the association with no
    # ledger.
    assert client.get(f"/api/associations/{no_ledger}/periods").status_code == 404
    # The fixture's second association lists the fixture's one packet.
    fixture = _listed(client, world.company.association_ids[1])
    assert [
        (item["id"], item["version"], item["has_note"]) for item in fixture["items"]
    ] == [(str(world.company.board_packet_id), 1, True)]


@pytest.mark.django_db
def test_packet_makers_are_named(world: World) -> None:
    """`made_by` is a staff member with an email, an agent with a null
    email, and the system actor with a null id and a null email, in the
    list and in the packet."""
    association_id = world.company.association_ids[1]
    payload = packet_payload(association_id, "2025-01")
    executed(
        "set_autonomy_level",
        {"command_name": "make_board_packet", "level": "auto"},
        world.admin,
    )
    by_agent = run_command("make_board_packet", payload, world.agent)
    assert by_agent.outcome == "executed" and by_agent.result is not None
    by_system = run_command(
        "make_board_packet", payload, system_actor(world.company.id)
    )
    assert by_system.outcome == "executed" and by_system.result is not None
    by_staff = make_packet(world.actors["accountant"], association_id, "2025-01")

    expected = {
        str(by_staff.id): {
            "type": "staff",
            "id": str(world.staff_ids["accountant"]),
            "email": world.emails["accountant"],
        },
        by_system.result["board_packet_id"]: {
            "type": "system",
            "id": None,
            "email": None,
        },
        by_agent.result["board_packet_id"]: {
            "type": "agent",
            "id": str(world.company.agent_id),
            "email": None,
        },
        # The fixture's, made by the admin.
        str(world.company.board_packet_id): {
            "type": "staff",
            "id": str(world.company.admin_id),
            "email": world.company.admin_email,
        },
    }
    client = world.client("manager")
    listed = _listed(client, association_id)
    assert {item["id"]: item["made_by"] for item in listed["items"]} == expected
    assert [item["version"] for item in listed["items"]] == [4, 3, 2, 1]
    for packet_id, maker in expected.items():
        assert _packet(client, packet_id)["made_by"] == maker
    # A staff member's id that names no staff member has no email: an
    # agent's id is never looked up as one.
    set_company(world.company.id)
    books = books_of(association_id)
    stray = insert_packet(
        books,
        "2025-01",
        5,
        content=json.dumps(by_staff.content),
        made_by_type="agent",
        made_by_id=world.staff_ids["admin"],
    )
    assert _packet(client, stray)["made_by"] == {
        "type": "agent",
        "id": str(world.staff_ids["admin"]),
        "email": None,
    }


@pytest.mark.django_db
def test_packet_endpoint_names_the_latest_version(world: World) -> None:
    """Every version of a month names the highest version of that month and
    the packet that has it; another month's and another association's
    versions do not count."""
    made = packet_books(world)
    association_id = made.association_id
    admin = world.admin
    february = [make_packet(admin, association_id, "2025-02") for _ in range(3)]
    january = make_packet(admin, association_id, "2025-01")
    client = world.client("accountant")
    for packet in february:
        body = _packet(client, packet.id)
        assert (body["version"], body["latest_version"], body["latest_id"]) == (
            packet.version,
            3,
            str(february[-1].id),
        )
    body = _packet(client, january.id)
    assert (body["version"], body["latest_version"], body["latest_id"]) == (
        1,
        1,
        str(january.id),
    )
    assert body["period"]["label"] == "2025-01"
    fixture = _packet(client, world.company.board_packet_id)
    assert (fixture["version"], fixture["latest_version"], fixture["latest_id"]) == (
        1,
        1,
        str(world.company.board_packet_id),
    )
    assert fixture["note"] == "For the board."
    # One more version of February: the earlier ones name it at once.
    set_company(world.company.id)
    fourth = make_packet(world.actors["manager"], association_id, "2025-02")
    body = _packet(client, february[0].id)
    assert (body["version"], body["latest_version"], body["latest_id"]) == (
        1,
        4,
        str(fourth.id),
    )


# --- Who may read, and what is not found ----------------------------------------


@pytest.mark.django_db
def test_packet_endpoints_answer_401_404_and_every_role(
    world: World, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """Both endpoints answer 401 without a session, 200 to each of the four
    roles, 404 for another company's association or packet and for an
    unknown one, and 422 for an id that is not one."""
    a, b = world.company, two_companies.b
    association_id, packet_id = a.association_ids[1], a.board_packet_id
    for url in (_list_url(association_id), _url(packet_id)):
        response = api_client.get(url)
        assert response.status_code == 401
        assert response.json() == {"detail": "Unauthorized"}

    for role in ROLES:
        client = world.client(role)
        listed = _listed(client, association_id)
        assert [item["id"] for item in listed["items"]] == [str(packet_id)], role
        assert listed["association"] == {
            "id": str(association_id),
            "name": "Alder Association 2",
        }
        body = _packet(client, packet_id)
        assert (body["id"], body["note"], body["version"]) == (
            str(packet_id),
            "For the board.",
            1,
        ), role
        assert body["association"] == listed["association"]

    client = world.client("read_only")
    for other in (b.association_ids[0], b.association_ids[1], MISSING):
        response = client.get(_list_url(other))
        assert response.status_code == 404, other
        assert response.json() == NOT_FOUND
    # An association's id is not a packet's, and the other way round.
    for other_packet in (b.board_packet_id, MISSING, association_id):
        response = client.get(_url(other_packet))
        assert response.status_code == 404, other_packet
        assert response.json() == NOT_FOUND
    assert client.get(_list_url(packet_id)).status_code == 404
    assert client.get(_url("not-an-id")).status_code == 422
    assert client.get(_list_url("not-an-id")).status_code == 422


# --- A figure too large -----------------------------------------------------------


def _with_figure(
    path: tuple[Any, ...], key: str, figure: int
) -> Callable[..., dict[str, Any]]:
    """A stand-in for the whole function that builds the content: the real
    content with `figure` at that place, and no check of its size."""

    def stub(*arguments: Any) -> dict[str, Any]:
        content = build_content(*arguments)
        target: Any = content
        for step in path:
            target = target[step]
        assert isinstance(target[key], int)
        target[key] = figure
        return content

    return stub


@pytest.mark.parametrize(
    ("path", "key"),
    [
        (("summary", "payments"), "total_cents"),
        # Three levels down in a statement: a fund, its net, a figure.
        (("income_statement", "funds", 1, "net"), "ytd_actual_cents"),
        (("balance_sheet", "funds", 0, "fund_balance"), "end_cents"),
        (("bank_accounts", 0), "difference_cents"),
    ],
    ids=["summary", "income statement", "balance sheet", "bank account"],
)
@pytest.mark.django_db
def test_packet_figure_too_large(
    world: World, monkeypatch: pytest.MonkeyPatch, path: tuple[Any, ...], key: str
) -> None:
    """protects=a figure a browser cannot read exactly is never sent;
    fails_when=a packet with such a figure answers 200;
    no_claim=the figure comes from a stub.
    """
    made = packet_books(world)
    client = world.client("admin")
    set_company(world.company.id)
    assert MAX_SAFE_CENTS == 9_007_199_254_740_991

    def stored_with(figure: int) -> UUID:
        """A packet made while a stub stands in for the function that
        builds the content."""
        monkeypatch.setattr(
            make_board_packet, "build_content", _with_figure(path, key, figure)
        )
        packet = make_packet(world.admin, made.association_id)
        monkeypatch.undo()
        target: Any = packet.content
        for step in path:
            target = target[step]
        assert target[key] == figure
        return packet.id

    for sign in (1, -1):
        too_large = client.get(_url(stored_with(sign * (MAX_SAFE_CENTS + 1))))
        assert too_large.status_code == 500, sign
        assert too_large.json() == {"detail": "figure too large"}
        set_company(world.company.id)
        largest = _packet(client, stored_with(sign * MAX_SAFE_CENTS))
        target: Any = largest["content"]
        for step in path:
            target = target[step]
        assert target[key] == sign * MAX_SAFE_CENTS
        set_company(world.company.id)
    # The list still answers: it holds no figure of a packet.
    listed = _listed(client, made.association_id)
    assert [item["version"] for item in listed["items"]] == [4, 3, 2, 1]
    # With the real function the packet is made and answered as before.
    set_company(world.company.id)
    assert (
        _packet(client, make_packet(world.admin, made.association_id).id)["version"]
        == 5
    )


# --- Nothing is changed, and the exported schema ---------------------------------


@pytest.mark.django_db
def test_the_packet_endpoints_change_nothing(world: World) -> None:
    """Reading the list and a packet writes no row, and the endpoints
    accept no POST."""
    association_id, packet_id = (
        world.company.association_ids[1],
        world.company.board_packet_id,
    )
    client = world.client("admin")
    set_company(world.company.id)
    counts = table_counts()
    with CaptureQueriesContext(connection) as captured:
        _listed(client, association_id)
        _packet(client, packet_id)
    statements = [query["sql"] for query in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    # A packet is answered from its own row: no statement is computed
    # again, so no journal line is read.
    assert not any("journal_" in sql or "ledger_account" in sql for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert client.post(_list_url(association_id), {}).status_code == 405
    assert client.post(_url(packet_id), {}).status_code == 405


def _free_objects(schemas: dict[str, Any], name: str, seen: set[str]) -> list[str]:
    """Every property under the schema `name` that is typed as a free
    object: an object with no named properties, or one that takes any
    other property. Follows every reference once."""
    if name in seen:
        return []
    seen.add(name)
    found = []

    def walk(node: Any, where: str) -> None:
        if isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, f"{where}[{index}]")
            return
        if not isinstance(node, dict):
            return
        if "$ref" in node:
            target = node["$ref"].removeprefix("#/components/schemas/")
            assert target in schemas, target
            found.extend(_free_objects(schemas, target, seen))
            return
        if node.get("type") == "object" and not node.get("properties"):
            found.append(where)
        if node.get("additionalProperties") not in (None, False):
            found.append(where)
        # A property with no type at all takes anything.
        if where != name and not (
            {"type", "anyOf", "allOf", "oneOf", "enum", "const"} & set(node)
        ):
            found.append(where)
        for key, value in node.get("properties", {}).items():
            walk(value, f"{where}.{key}")
        for key in ("items", "anyOf", "allOf", "oneOf"):
            if key in node:
                walk(node[key], f"{where}.{key}")

    walk(schemas[name], name)
    return found


def test_the_exported_schema_holds_the_packet_operations() -> None:
    """P2-10: `web/openapi.json` and `web/src/api/schema.d.ts`, which `make
    types` writes and the gate requires to be committed as generated, hold
    the two operations and the command, and `content` is typed with named
    schemas, with no property typed as a free object."""
    schema = json.loads((REPO_ROOT / "web" / "openapi.json").read_bytes())
    generated = (REPO_ROOT / "web" / "src" / "api" / "schema.d.ts").read_text()
    schemas = schema["components"]["schemas"]
    operations = {
        "/api/associations/{association_id}/board-packets": (
            "association_id",
            "BoardPacketList",
            {"200", "404"},
        ),
        "/api/board-packets/{board_packet_id}": (
            "board_packet_id",
            "BoardPacketOut",
            {"200", "404", "500"},
        ),
    }
    for path, (parameter, body, statuses) in operations.items():
        assert set(schema["paths"][path]) == {"get"}
        operation = schema["paths"][path]["get"]
        assert {
            (item["name"], item["in"], item["required"])
            for item in operation["parameters"]
        } == {(parameter, "path", True)}
        assert set(operation["responses"]) == statuses
        answer = operation["responses"]["200"]["content"]["application/json"]["schema"]
        assert answer == {"$ref": f"#/components/schemas/{body}"}
        assert f'"{path}"' in generated
        assert f'components["schemas"]["{body}"]' in generated
        # No property of the answer is a free object.
        assert _free_objects(schemas, body, set()) == [], body

    # The content: the four statements' own response types, and a named
    # schema for each of the other four keys.
    content = schemas["PacketContentOut"]
    assert set(content["properties"]) == CONTENT_KEYS
    assert set(content["required"]) == CONTENT_KEYS
    assert schemas["BoardPacketOut"]["properties"]["content"] == {
        "$ref": "#/components/schemas/PacketContentOut"
    }
    references = {
        "balance_sheet": "BalanceSheetOut",
        "income_statement": "IncomeStatementOut",
        "receivables_aging": "ReceivablesAgingOut",
        "payables_aging": "PayablesAgingOut",
        "summary": "PacketSummaryOut",
    }
    for key, name in references.items():
        assert content["properties"][key]["$ref"] == f"#/components/schemas/{name}"
    lists = {
        "cash_accounts": "PacketCashAccountOut",
        "bank_accounts": "PacketBankAccountOut",
        "payments": "PacketPaymentOut",
    }
    for key, name in lists.items():
        assert content["properties"][key]["type"] == "array"
        assert content["properties"][key]["items"] == {
            "$ref": f"#/components/schemas/{name}"
        }
    # The walk above is able to find a free object: the proposals list has
    # one, its stored payload.
    assert _free_objects(schemas, "ProposalOut", set()) == ["ProposalOut.payload"]
    # A bank account of a packet requires its statement, its difference and
    # its reconciliation, and none of the three may be null.
    bank = schemas["PacketBankAccountOut"]
    for key in ("statement", "difference_cents", "reconciliation"):
        assert key in bank["required"]
        assert "anyOf" not in bank["properties"][key], key

    # The command.
    command = schema["paths"]["/api/commands/make_board_packet"]["post"]
    assert set(command["responses"]) == {"200", "403", "404", "409", "422", "500"}
    payload = schemas["MakeBoardPacketPayload"]
    assert set(payload["properties"]) == {"association_id", "period", "note"}
    assert set(payload["required"]) == {"association_id", "period"}
    assert set(schemas["MakeBoardPacketResult"]["properties"]) == {
        "board_packet_id",
        "version",
    }
    assert '"/api/commands/make_board_packet"' in generated
    assert 'components["schemas"]["MakeBoardPacketPayload"]' in generated


# --- U5-7 of docs/specs/u5-rows-that-name-the-thing.md ---------------------------

_NO_TOKENS = {
    "model": "stand-in",
    "prompt_version": "stand-in",
    "input_tokens": 0,
    "output_tokens": 0,
    "cache_read_tokens": 0,
    "cache_write_tokens": 0,
}


def _month_out(month: str, last_day: str) -> dict[str, str]:
    """A month as the list writes one."""
    return {"label": month, "first_day": f"{month}-01", "last_day": last_day}


def _drafted_report(world: World, association_id: UUID, month: str) -> UUID:
    """A drafted report of a closed month that waits for a decision, as
    the board report agent's runner leaves one: the agent's proposal to
    make the month's packet with the report as its note, and the system
    actor's log of the draft. Returns the proposal's id."""
    note = f"The books of {month} are in order."
    proposal_id = world.propose(
        "make_board_packet",
        {"association_id": str(association_id), "period": month, "note": note},
    )
    executed(
        "log_board_report_draft",
        {
            "association_id": str(association_id),
            "period": month,
            "outcome": "drafted",
            "proposal_id": str(proposal_id),
            "note": note,
            "statements": [{"kind": "cash", "text": note, "figures": [], "bills": []}],
            "figures_sha256": "0" * 64,
            **_NO_TOKENS,
        },
        system_actor(world.company.id),
    )
    return proposal_id


def _report_that_needs_a_person(world: World, association_id: UUID, month: str) -> None:
    """A month the board report agent could not draft, as its runner logs
    one: no proposal comes of it."""
    executed(
        "log_board_report_draft",
        {
            "association_id": str(association_id),
            "period": month,
            "outcome": "needs_person",
            "disposition": "refused",
            "reason": "The model refused to write this month's report.",
            "statements": [],
            "figures_sha256": "0" * 64,
            **_NO_TOKENS,
        },
        system_actor(world.company.id),
    )


def _closed_through(world: World, last_month: int) -> UUID:
    """A new association whose months of 2025 are closed through one."""
    books = new_books(world.admin)
    for month in range(1, last_month + 1):
        close(world.admin, books.association_id, f"2025-{month:02d}")
    return books.association_id


@pytest.mark.django_db
def test_the_list_says_which_drafted_reports_wait(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U5-7: the Board packets page can say that a drafted
    report waits for a decision, for the months whose draft is to decide
    and for no other;
    fails_when=`drafts_to_decide` lacks the month of a draft whose proposal
    is pending, holds the month of a draft that was made as drafted, was
    not used or needs a person, holds a month of another association,
    writes a month otherwise than `{label, first_day, last_day}`, puts two
    months in another order than the earliest first, is not empty for an
    association with no ledger or with no draft, has another key beside it
    than the two the list had, or does not follow when the name
    `report_run_outcome` the reading reads is replaced;
    no_claim=the drafts are made by the commands the agent's runner
    issues, the agent's proposal and the system actor's log, and not by
    the runner; five closed months of one association and one of a second.
    """
    admin = world.admin
    first = _closed_through(world, 5)
    second = _closed_through(world, 1)
    # May's draft is made first of all and waits: the order the drafts
    # were made in is never the order of their months.
    _drafted_report(world, first, "2025-05")
    # One made as drafted, one not used, and one that needs a person.
    executed(
        "approve_proposal",
        {"proposal_id": str(_drafted_report(world, first, "2025-01"))},
        world.actors["manager"],
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(_drafted_report(world, first, "2025-02"))},
        world.actors["accountant"],
    )
    _report_that_needs_a_person(world, first, "2025-03")
    # A draft that waits in the second association.
    _drafted_report(world, second, "2025-01")
    client = world.client("read_only")

    body = _listed(client, first)

    # The answer's keys are the three, and the one month that waits.
    assert list(body) == ["association", "items", "drafts_to_decide"]
    assert body["drafts_to_decide"] == [
        {"label": "2025-05", "first_day": "2025-05-01", "last_day": "2025-05-31"}
    ]
    # The month made as drafted has its packet, and is no month to decide.
    assert [(item["period"]["label"], item["version"]) for item in body["items"]] == [
        ("2025-01", 1)
    ]
    # The second association's own month, and nothing of the first's.
    assert _listed(client, second)["drafts_to_decide"] == [
        _month_out("2025-01", "2025-01-31")
    ]

    # A second draft that waits, of an earlier month and made last: the
    # two stand earliest first.
    set_company(world.company.id)
    _drafted_report(world, first, "2025-04")
    assert _listed(client, first)["drafts_to_decide"] == [
        _month_out("2025-04", "2025-04-30"),
        _month_out("2025-05", "2025-05-31"),
    ]

    # An association with no ledger, one with a ledger and no draft, and
    # the fixture's second, whose one draft needs a person: nothing waits.
    set_company(world.company.id)
    for association_id in (
        new_association(admin),
        new_books(admin).association_id,
        world.company.association_ids[1],
    ):
        listed = _listed(client, association_id)
        assert listed["drafts_to_decide"] == [], association_id

    # The one rule for what a drafted report has come to is asked by its
    # name: replaced by a function that gives `pending` to none, no month
    # waits; by one that gives it to all, every drafted month does.
    monkeypatch.setattr(
        packets_api, "report_run_outcome", lambda outcome, status: "approved"
    )
    assert _listed(client, first)["drafts_to_decide"] == []
    monkeypatch.setattr(
        packets_api, "report_run_outcome", lambda outcome, status: "pending"
    )
    assert [month["label"] for month in _listed(client, first)["drafts_to_decide"]] == [
        "2025-01",
        "2025-02",
        "2025-03",
        "2025-04",
        "2025-05",
    ]


@pytest.mark.django_db
def test_the_list_with_its_drafts_reads(world: World, api_client: ApiClient) -> None:
    """protects=U5-7, U5-12 and work rule 1: the packets' list with the
    months whose draft waits reads: it writes no row and takes no lock,
    every staff role may read it, and the drafts cost it one statement;
    fails_when=the list answers anything but 401 with no session or
    anything but 200 to one of the four roles, it accepts a POST, a
    request runs a statement that changes a row other than the session's
    or takes a lock, a fenced table holds another row afterwards, or the
    drafts are read with another number of statements than one, or with
    more statements for four drafts than for one;
    no_claim=one association with one draft that waits and then four; the
    two counts are made inside this test and compared with each other.
    """
    association_id = _closed_through(world, 4)
    _drafted_report(world, association_id, "2025-01")
    assert api_client.get(_list_url(association_id)).status_code == 401
    for role in ROLES:
        client = world.client(role)
        assert len(_listed(client, association_id)["drafts_to_decide"]) == 1, role
        assert client.post(_list_url(association_id), {}).status_code == 405, role

    client = world.client("admin")

    def asked() -> list[str]:
        with CaptureQueriesContext(connection) as captured:
            _listed(client, association_id)
        set_company(world.company.id)
        return [query["sql"] for query in captured.captured_queries]

    set_company(world.company.id)
    with_one = asked()
    for month in ("2025-02", "2025-03", "2025-04"):
        _drafted_report(world, association_id, month)
    counts = table_counts()
    entries = AuditEntry.objects.count()
    with_four = asked()

    assert len(_listed(client, association_id)["drafts_to_decide"]) == 4
    assert len(with_four) == len(with_one)
    # One statement reads the association's drafts, with their proposals'
    # status by a join.
    for statements in (with_one, with_four):
        of_drafts = [sql for sql in statements if '"board_report_draft"' in sql]
        assert len(of_drafts) == 1
        assert '"proposal"."status"' in of_drafts[0]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    statements = [*with_one, *with_four]
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert AuditEntry.objects.count() == entries
