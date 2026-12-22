"""A copy that takes in no document refuses one before its text is read, and
keeps none of it (docs/specs/m5-1-association-onboarding.md, decision 3 as
narrowed on 2026-12-22). `homeagent/middleware.py` does it.

The founder approved on 2026-12-22 that a hosted copy refuses a pasted document
before reading it and logs the attempt without its text. That the entry is
written by the middleware, outside the action layer, is this piece's way of
doing it.

The texts are made up, and each test marks its own with a word that stands
nowhere else. Every test is rolled back.
"""

import ast
import json
import logging
import re
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NoReturn
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction
from django.http import HttpRequest

from accounts.models import StaffUser
from actions.execute import CommandOutcome
from actions.tests.world import World, build_world, table_counts
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies
from homeagent import middleware
from tenancy.context import set_company

SERVER = Path(__file__).resolve().parents[2]
ADDRESS = "/api/commands/record_document"
OFF = "document_entry_off"
# The roles that may record a document, and those that may not.
MAY, MAY_NOT = "manager", "read_only"


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


@pytest.fixture
def off(settings: Any) -> None:
    settings.DOCUMENT_ENTRY = False


def _body(association_id: UUID, marker: str, **changed: Any) -> dict[str, Any]:
    """A call whose every free text holds the marker, its key among them."""
    return {
        "idempotency_key": f"key {marker}",
        "payload": {
            "association_id": str(association_id),
            "kind": "rules",
            "title": f"Pond rules {marker}",
            "effective_date": "2024-01-01",
            "amends_document_id": None,
            "sections": [
                {
                    "number": "1",
                    "heading": f"Boats {marker}",
                    "body": f"A boat is painted {marker}.",
                }
            ],
            **changed,
        },
    }


def _tables_that_hold(marker: str) -> list[str]:
    """Every table of the database, fenced or not, with a row that holds the
    marker in any column. The company must be set."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT c.relname FROM pg_class c "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') "
            "AND has_table_privilege(c.oid, 'SELECT') ORDER BY c.relname"
        )
        tables = [name for (name,) in cursor.fetchall()]
        assert {"audit_entry", "proposal", "command_result", "document"} <= set(tables)
        held = []
        for table in tables:
            cursor.execute(
                f'SELECT EXISTS (SELECT 1 FROM "{table}" AS one '
                "WHERE position(%s in one::text) > 0)",
                [marker],
            )
            if cursor.fetchone()[0]:
                held.append(table)
    return held


def _posted(
    client: ApiClient, body: Any, caplog: pytest.LogCaptureFixture
) -> tuple[Any, list[str]]:
    """The answer, and everything that was logged meanwhile by any logger at
    DEBUG: each line as it is written, its arguments and what it carries."""
    client.csrf_token()
    caplog.clear()
    with ExitStack() as levels:
        levels.enter_context(caplog.at_level(logging.DEBUG))
        # A logger with a level of its own would keep its lines back.
        for name, logger in list(logging.root.manager.loggerDict.items()):
            if isinstance(logger, logging.Logger):
                levels.enter_context(caplog.at_level(logging.DEBUG, logger=name))
        response = client.post(ADDRESS, body)
        lines = [caplog.text]
        for record in caplog.records:
            lines += [record.getMessage(), str(record.args), str(vars(record))]
    return response, lines


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("role", "sent"),
    [
        (MAY, "valid"),
        (MAY, "invalid"),
        (MAY, "no JSON"),
        (MAY_NOT, "valid"),
        (MAY, "unknown association"),
        (MAY, "another company's association"),
    ],
)
def test_a_pasted_text_is_refused_and_kept_nowhere(
    world: World,
    two_companies: TwoCompanies,
    off: None,
    caplog: pytest.LogCaptureFixture,
    role: str,
    sent: str,
) -> None:
    """protects=decision 3 as narrowed: on a copy that takes in no document
    the log says who tried, when, with which command and why it was refused,
    and nothing of what was sent, whatever was wrong with the call;
    fails_when=the answer is not 409 `document_entry_off` in the usual shape;
    more or less than one entry is added, or it holds a payload, an
    association, a key or another actor; a row of another table is added; or
    the marker stands in any row of any table or in any log line;
    no_claim=what a proxy or a web server in front of the app writes is not
    seen; the loggers are this process's.
    """
    marker = f"marigold{uuid4().hex}"
    body: Any = {
        "valid": _body(world.association_id, marker),
        "invalid": _body(world.association_id, marker, kind=marker, extra=marker),
        "no JSON": f"{{{marker}",
        "unknown association": _body(uuid4(), marker),
        "another company's association": _body(
            two_companies.b.association_ids[0], marker
        ),
    }[sent]
    client = world.client(role)
    set_company(world.company.id)
    before = table_counts()
    known = set(AuditEntry.objects.values_list("id", flat=True))

    response, lines = _posted(client, body, caplog)

    set_company(world.company.id)
    (entry,) = AuditEntry.objects.exclude(id__in=known)
    assert response.status_code == 409, response.content
    assert response.json() == {
        "outcome": "rejected_invalid",
        "error_code": OFF,
        "detail": OFF,
        "audit_id": str(entry.id),
    }
    assert (entry.command_name, entry.outcome) == (
        "record_document",
        "rejected_invalid",
    )
    assert (entry.error_code, entry.error_detail) == (OFF, OFF)
    assert (entry.actor_type, entry.actor_id) == ("staff", world.staff_ids[role])
    assert entry.payload == {}
    assert (entry.association_id, entry.proposal_id) == (None, None)
    assert entry.idempotency_key is None
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    assert _tables_that_hold(marker) == []
    # The refusal's own line was seen, by its address.
    assert any(ADDRESS in line for line in lines)
    assert not any(marker in line for line in lines)
    # And the page of the log shows it, to the next visitor too.
    shown = world.client(MAY_NOT).get("/api/audit", {"limit": 1}).json()["items"][0]
    assert (shown["id"], shown["payload"]) == (str(entry.id), {})
    set_company(two_companies.b.id)
    assert _tables_that_hold(marker) == []


class _Unreadable:
    """A request's body that says so when anything reads it."""

    def read(self, *_args: Any) -> NoReturn:
        raise AssertionError("the body was read")

    readline = read
    readlines = read


@pytest.mark.django_db
@pytest.mark.parametrize(
    "content_type",
    [
        "application/json",
        "application/x-www-form-urlencoded",
        "multipart/form-data; boundary=made-up",
        "text/plain",
    ],
)
def test_the_body_is_not_read(world: World, off: None, content_type: str) -> None:
    """protects=decision 3 as narrowed: the refusal comes before the text is
    read, so no part of the product can keep it;
    fails_when=anything reads the request's body, in any of the forms the
    forgery check or the API would parse;
    no_claim=the web server takes the bytes in from the network before the
    app is asked, and drops them.
    """
    client = world.client(MAY)
    unreadable: dict[str, Any] = {"wsgi.input": _Unreadable()}
    response = client.client.post(
        ADDRESS,
        data=b"text",
        content_type=content_type,
        headers={"X-CSRFToken": client.csrf_token()},
        **unreadable,
    )
    assert response.status_code == 409, response.content
    assert response.json()["error_code"] == OFF


@pytest.mark.django_db
def test_the_entry_is_written_in_a_transaction_of_its_own(
    world: World, off: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the company is set for one transaction alone, and a middleware
    runs outside the request's: so it opens its own before it asks who is
    signed in, and the entry is committed before the answer goes out;
    fails_when=the middleware's `transaction.atomic()` is removed, or is
    entered after the auth or left before the entry is written;
    no_claim=a test runs inside a transaction of its own, so nothing is really
    committed here: `scripts/check_prod.sh` reads a committed entry.
    """
    happened: list[str] = []
    auth, refused = vars(middleware)["StaffSessionAuth"], middleware._refused

    @contextmanager
    def atomic() -> Iterator[None]:
        happened.append("begun")
        with transaction.atomic():
            yield
        happened.append("ended")

    class Auth(auth):  # type: ignore[misc, valid-type]
        def __call__(self, request: HttpRequest) -> Any:
            happened.append("asked who")
            return super().__call__(request)

    def written(staff: StaffUser) -> CommandOutcome:
        happened.append("written")
        return refused(staff)

    client = world.client(MAY)
    client.csrf_token()
    # The middleware's own name for the module, and not the module's function,
    # which the whole product shares.
    monkeypatch.setattr(middleware, "transaction", SimpleNamespace(atomic=atomic))
    monkeypatch.setattr(middleware, "StaffSessionAuth", Auth)
    monkeypatch.setattr(middleware, "_refused", written)
    answer = client.post(ADDRESS, _body(world.association_id, "marigold"))
    assert answer.status_code == 409, answer.content
    assert happened == ["begun", "asked who", "written", "ended"]


@pytest.mark.django_db
def test_a_stranger_and_a_forged_call_get_what_they_got(
    world: World, settings: Any
) -> None:
    """protects=decision 3 as narrowed: whoever is not signed in, and a call
    that fails the forgery check, is answered as on any other copy and writes
    nothing;
    fails_when=the answer changes with the switch, says that documents are
    off, or an entry is added;
    no_claim=what the two answers are is server/accounts/tests/'s.
    """
    marker = f"marigold{uuid4().hex}"
    body = _body(world.association_id, marker)
    signed_in = world.client(MAY)
    set_company(world.company.id)
    before = table_counts()
    answers = []
    for is_open in (True, False):
        settings.DOCUMENT_ENTRY = is_open
        stranger = ApiClient().post(ADDRESS, body)
        no_token = ApiClient().post(ADDRESS, body, csrf=False)
        forged = signed_in.post(ADDRESS, body, csrf=False)
        answers.append(
            [
                (one.status_code, one.headers["Content-Type"], one.json())
                for one in (stranger, no_token, forged)
            ]
        )
    assert answers[0] == answers[1]
    assert [status for status, _, _ in answers[1]] == [401, 403, 403]
    assert OFF not in str(answers[1])
    set_company(world.company.id)
    assert table_counts() == before
    assert _tables_that_hold(marker) == []


@pytest.mark.django_db
def test_with_the_switch_on_nothing_changes(world: World, settings: Any) -> None:
    """protects=decision 3 as narrowed: on the laptop a document is recorded,
    and a refused call is logged with what was sent, as for every command;
    fails_when=either ends another way, or the look at the tables that the
    first test rests on does not see a text that is kept;
    no_claim=the command's own refusals are server/documents/tests/'s.
    """
    settings.DOCUMENT_ENTRY = True
    marker = f"marigold{uuid4().hex}"
    recorded = world.client(MAY).post(ADDRESS, _body(world.association_id, marker))
    assert recorded.status_code == 200, recorded.content
    set_company(world.company.id)
    assert {"audit_entry", "document", "document_section"} <= set(
        _tables_that_hold(marker)
    )
    refused = f"marigold{uuid4().hex}"
    answer = world.client(MAY_NOT).post(ADDRESS, _body(world.association_id, refused))
    assert answer.status_code == 403, answer.content
    set_company(world.company.id)
    assert _tables_that_hold(refused) == ["audit_entry"]


@pytest.mark.django_db
def test_no_other_address_is_closed(
    world: World, two_companies: TwoCompanies, off: None
) -> None:
    """protects=decision 3 as narrowed: one command is closed and no other,
    and each company's log holds its own attempts alone;
    fails_when=another command, or another method at this address, is
    answered with the refusal; or an attempt is written for another company;
    no_claim=that a text sent by hand to another command is kept is a known
    limit of the spec, and is not looked at here.
    """
    admin = world.client("admin")
    made = admin.post(
        "/api/commands/create_association",
        {
            "idempotency_key": uuid4().hex,
            "payload": {
                "name": f"Marigold {uuid4().hex[:8]}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": 1,
            },
        },
    )
    assert made.status_code == 200, made.content
    assert admin.get(ADDRESS).status_code == 405

    theirs = build_world(two_companies.b).client("admin")
    set_company(world.company.id)
    before = AuditEntry.objects.count()
    answer = theirs.post(ADDRESS, _body(world.association_id, "marigold"))
    assert answer.status_code == 409
    set_company(world.company.id)
    assert AuditEntry.objects.count() == before
    set_company(two_companies.b.id)
    entry = AuditEntry.objects.get(pk=answer.json()["audit_id"])
    assert (entry.payload, entry.error_code) == ({}, OFF)


def test_no_agent_can_put_a_documents_text_in_a_proposal() -> None:
    """protects=decision 3 as narrowed: a proposal keeps a call's whole
    payload, so no code of the product may make one of a document;
    fails_when=another file than these names the command, or one that sends
    it builds an agent's actor or none of the system's;
    no_claim=files are read as text, and tests are left out. The action layer
    itself would keep such a proposal, whatever the switch says: that no code
    makes one is what is held, and an agent has no address to call.
    """
    named = {}
    for path in sorted(SERVER.rglob("*.py")):
        inside = path.relative_to(SERVER)
        if "tests" in inside.parts or inside.name == "conftest.py":
            continue
        source = path.read_text()
        if "record_document" in source and any(
            isinstance(node, ast.Constant) and node.value == "record_document"
            for node in ast.walk(ast.parse(source))
        ):
            named[str(inside)] = source
    sends = {
        "agents/management/commands/seed_onboarding.py",
        "world/documents_load.py",
    }
    assert set(named) == sends | {
        # Its phrase's thing, the command, its package and the refusal.
        "audit/things.py",
        "documents/commands/__init__.py",
        "documents/commands/record_document.py",
        "homeagent/middleware.py",
    }
    # `world.replay.system_actor` is `Actor.system` under another name.
    assert "system_actor(" in named["agents/management/commands/seed_onboarding.py"]
    assert "Actor.system(" in named["world/documents_load.py"]
    for sender in sends:
        assert "for_agent" not in named[sender], sender
        assert not re.search(r"\bActor\(", named[sender]), sender


def test_the_marked_call_is_a_whole_one() -> None:
    """protects=the tests above send what a page would: a text in every place
    that takes one;
    fails_when=the marker is missing from the key, the title, the heading or
    the body of the call;
    no_claim=nothing is sent.
    """
    assert json.dumps(_body(uuid4(), "marigold")).count("marigold") == 4
