"""Test support for the inspections' readings, the image and the endpoint
that takes a file (docs/specs/m4-7-1-inspections.md, "Where the bytes
travel" and "Reading"): a home with a label a test chooses, a file as the
page sends it, an owner's session, an answer read as JSON, the statements
a reading sends, and the rows that would hold a file's text if one were
kept.

Not a test module. Every name here is made up, every address is at
example.com, and every picture is bytes a test writes out or one
`world/pictures.py` draws.
"""

import base64
import datetime
import hashlib
import json
from typing import Any
from uuid import UUID, uuid4

from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from conftest import PASSWORD, ApiClient, executed
from inspections.tests.support import WITHDRAW, run_sql
from portal.tests.support import signed_in
from tenancy.context import set_company

# An id no row has.
MISSING = UUID("01960000-0000-7000-8000-00000000dead")
# The one body of every "not found" answer, and of a refusal by the session
# check.
NOT_FOUND = {"detail": "not found"}
UNAUTHORIZED = {"detail": "Unauthorized"}

# The endpoint that takes a file, and the command's own.
UPLOAD = "/api/inspection-photographs"
GENERIC = "/api/commands/add_inspection_photograph"

# The three tables a call's payload or result is stored in.
STORED_TABLES = ("audit_entry", "proposal", "command_result")

# The words a statement that changes a row, or takes a lock on one, begins
# with or holds.
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "MERGE", "COPY", "LOCK")
LOCKING = ("FOR UPDATE", "FOR NO KEY UPDATE", "FOR SHARE", "FOR KEY SHARE")
# The names by which a statement reads a clock.
CLOCKS = (
    "now()",
    "current_date",
    "current_time",
    "current_timestamp",
    "localtime",
    "localtimestamp",
    "clock_timestamp",
    "statement_timestamp",
    "transaction_timestamp",
    "timeofday",
)


def home(
    world: World, label: str, street: str, association_id: UUID | None = None
) -> UUID:
    """One more home of the fixture's first association, or of another,
    with the label and the street the test gives it."""
    result = executed(
        "create_unit",
        {
            "association_id": str(association_id or world.association_id),
            "label": label,
            "street": street,
            "city": "Springfield",
            "postal_code": "00000",
        },
        world.admin,
    )
    return UUID(result["unit_id"])


def document(
    world: World,
    kind: str,
    title: str,
    effective_date: str,
    sections: list[tuple[str, str, str]],
    amends: UUID | None = None,
    association_id: UUID | None = None,
) -> UUID:
    """One more document of the fixture's first association, or of
    another: its sections are a number, a heading and a body each, in the
    order of the document. An amendment names the document it amends."""
    payload: dict[str, Any] = {
        "association_id": str(association_id or world.association_id),
        "kind": kind,
        "title": title,
        "effective_date": effective_date,
        "sections": [
            {"number": number, "heading": heading, "body": body}
            for number, heading, body in sections
        ],
    }
    if amends is not None:
        payload["amends_document_id"] = str(amends)
    return UUID(executed("record_document", payload, world.admin)["document_id"])


def name_staff(world: World, role: str, name: str) -> None:
    """Give the staff member of a role a name, so that the label a reading
    sends for them is no email address."""
    executed(
        "set_staff_name",
        {"staff_user_id": str(world.staff_ids[role]), "name": name},
        world.admin,
    )


def withdraw(
    world: World, photograph_id: UUID | str, why: str = "Added by mistake."
) -> UUID:
    """Withdraw a photograph, as the admin: the withdrawal's id."""
    result = executed(
        WITHDRAW, {"photograph_id": str(photograph_id), "why": why}, world.admin
    )
    return UUID(result["withdrawal_id"])


def letter_digest(letter: str, photograph_id: UUID | str) -> str:
    """What binds a draft to its notice, as the spec has it: the SHA-256
    of the letter followed by one line with the id of the notice's
    photograph."""
    return hashlib.sha256(f"{letter}\n{photograph_id}\n".encode()).hexdigest()


def pages(
    client: ApiClient, url: str, query: dict[str, Any], limit: int
) -> list[list[dict[str, Any]]]:
    """A list read to its end, `limit` rows at a time, by the cursor each
    page gives: the rows of each page. Every page but the last must be
    full."""
    read_so_far: list[list[dict[str, Any]]] = []
    asked: dict[str, Any] = {**query, "limit": limit}
    while True:
        page = read(client, url, asked)
        read_so_far.append(page["items"])
        if page["next_cursor"] is None:
            return read_so_far
        assert len(page["items"]) == limit, (url, asked)
        assert len(read_so_far) < 100, (url, asked)
        asked = {**query, "limit": limit, "cursor": page["next_cursor"]}


def text_of(content: bytes) -> str:
    """A file's bytes as the page sends them: standard base64."""
    return base64.b64encode(content).decode("ascii")


def upload_body(
    key: str, round_id: UUID | str, unit_id: UUID | str, content: bytes
) -> dict[str, str]:
    """What the page sends with a file: these four names and no other."""
    return {
        "idempotency_key": key,
        "round_id": str(round_id),
        "unit_id": str(unit_id),
        "image_base64": text_of(content),
    }


def upload(
    client: ApiClient,
    round_id: UUID | str,
    unit_id: UUID | str,
    content: bytes,
    key: str | None = None,
) -> Any:
    """POST a file to the endpoint that takes one, as the page does, under
    a fresh idempotency key unless one is given."""
    return client.post(
        UPLOAD, upload_body(key or uuid4().hex, round_id, unit_id, content)
    )


def owner_client(world: World) -> ApiClient:
    """A client signed in to the portal of the world's company as the
    owner the fixture gave a login: the first person, who owns the first
    association's home. The company is left set to the world's."""
    client = signed_in(world.company.id, world.company.owner_email, PASSWORD)
    set_company(world.company.id)
    return client


def read(client: ApiClient, url: str, query: dict[str, Any] | None = None) -> Any:
    """A reading's answer, which must be a 200, as JSON."""
    response = client.get(url, query or {})
    assert response.status_code == 200, (url, query, response.content)
    return response.json()


def utc(moment: datetime.datetime) -> str:
    """A stored time as a reading sends one: UTC, with all six digits of
    its microseconds and a `Z`."""
    return moment.astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def statements(
    client: ApiClient,
    url: str,
    query: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    status: int = 200,
) -> list[str]:
    """Every statement one GET sends to the database, in order, the
    session's own among them. The GET is sent with the headers given and
    must answer `status`."""
    with CaptureQueriesContext(connection) as captured:
        response = client.client.get(url, query or {}, headers=headers or {})
    assert response.status_code == status, (url, query, response.content)
    return [sent["sql"] for sent in captured.captured_queries]


def stored_text(company_id: UUID) -> dict[str, str]:
    """Everything the company's audit entries, proposals and stored
    command results hold, each table's rows as one text: every column of
    every row, a payload and a result among them, as JSON. Sets the
    company and leaves it set."""
    set_company(company_id)
    return {
        table: json.dumps(
            [row for (row,) in run_sql(f"SELECT to_jsonb(t) FROM {table} t")],
            sort_keys=True,
        )
        for table in STORED_TABLES
    }
