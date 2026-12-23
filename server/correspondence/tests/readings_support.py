"""What the tests of the readings of owners' emails share, beside
`support.py`: the four readings as a test asks them, an email of each
status, homes and people a sender's rule is asked about, an owner's
session, a staff member of the other company, the statements a request
sends, and Work, the shell's count and the Audit log as a test reads them.

Not a test module. Every name, address and text here is made up.

The lists of Work written out here are this app's own: the fourteen kinds
and the seven counts as they stand today. Nothing here is taken from
another app's test files but the portal's sign-in, which is its support's.
"""

from typing import Any
from uuid import UUID

from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from conftest import (
    PASSWORD,
    ApiClient,
    CompanyData,
    TwoCompanies,
    executed,
    staff_actor,
)
from correspondence.tests.support import (
    finalize,
    part,
    receive,
    reply_body,
    set_aside,
)
from portal.tests.support import portal_login
from tenancy.context import set_company

LIST = "/api/owner-emails"
BOARD = "/api/work/board"
QUEUE = "/api/work/queue"
WAITING = "/api/work/waiting"
AUDIT = "/api/audit"

# An id no row has.
MISSING = UUID("01960000-0000-7000-8000-00000000dead")
# The one body of every "not found" answer, and of a refusal by the session
# check.
NOT_FOUND = {"detail": "not found"}
UNAUTHORIZED = {"detail": "Unauthorized"}

# The fourteen kinds of work, in the order the queue gives them, written out
# here and not imported: an owner's request to change a home is the last.
KINDS = [
    "proposal",
    "invoice_email",
    "bill_to_approve",
    "bill_to_pay",
    "bank_to_reconcile",
    "month_to_close",
    "packet_to_make",
    "violation_to_notice",
    "photograph_to_look_at",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "bill_to_check",
]

# The words a statement that changes a row begins with, and those by which
# one takes a lock.
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "MERGE", "COPY", "LOCK")
LOCKING = ("FOR UPDATE", "FOR NO KEY UPDATE", "FOR SHARE", "FOR KEY SHARE")


# --- The readings ------------------------------------------------------------------


def listed(client: ApiClient, **query: Any) -> dict[str, Any]:
    """One page of the list, which must answer 200 with its two keys."""
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    return body


def every_page(client: ApiClient, limit: int, **query: Any) -> list[dict[str, Any]]:
    """Every row of the list under a query, `limit` to a page, following
    each cursor to the end."""
    rows: list[dict[str, Any]] = []
    cursor = None
    for _ in range(300):
        asked = dict(query, limit=limit)
        if cursor is not None:
            asked["cursor"] = cursor
        page = listed(client, **asked)
        assert len(page["items"]) <= limit
        rows += page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            return rows
    raise AssertionError("the list has no end")


def one_email(client: ApiClient, email_id: UUID | str) -> dict[str, Any]:
    """The reading of one email, which must answer 200."""
    response = client.get(f"{LIST}/{email_id}")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


def home_sheet_of(
    client: ApiClient, email_id: UUID | str, unit_id: UUID | str | None, **more: Any
) -> Any:
    """Ask the home's sheet of an email for a home; with no home the
    address holds no `unit_id`."""
    query = dict(more)
    if unit_id is not None:
        query["unit_id"] = str(unit_id)
    return client.get(f"{LIST}/{email_id}/home-sheet", query)


# --- Emails, people and homes --------------------------------------------------------


def one_of_each(world: World, client: ApiClient) -> dict[str, UUID]:
    """An email of each of the three statuses, taken in in the order new,
    replied, set aside, so that the last is the newest: the first two from
    the fixture's owner, the third from an address on no record. The
    manager replied to the second, with one answer that cites nothing, and
    set the third aside as needing no reply."""
    manager = world.actors["manager"]
    company = world.company
    new = receive(manager, company.owner_email, subject="A made-up new one")
    replied = receive(manager, company.owner_email, subject="A made-up replied one")
    aside = receive(
        manager, "nobody-on-record@example.com", subject="A made-up one set aside"
    )
    finalize(
        client, manager, replied, reply_body(company, [part("Thank you for writing.")])
    )
    outcome = set_aside(manager, aside)
    assert outcome.outcome == "executed", outcome
    return {"new": new, "replied": replied, "set_aside": aside}


def a_person(world: World, full_name: str, email: str | None = None) -> UUID:
    """One more person of the company, with an address or with none."""
    payload = {"full_name": full_name}
    if email is not None:
        payload["email"] = email
    return UUID(executed("create_person", payload, world.admin)["person_id"])


def an_association(world: World, name: str) -> UUID:
    """One more association of the company, with no books."""
    result = executed(
        "create_association", {"name": name, "kind": "hoa", "state": "TX"}, world.admin
    )
    return UUID(result["association_id"])


def a_home(
    world: World,
    label: str,
    owners: list[UUID],
    association_id: UUID | None = None,
    since: str = "2024-02-01",
) -> UUID:
    """One more home of the fixture's first association, or of another,
    owned by those people since a day far in the past."""
    unit_id = UUID(
        executed(
            "create_unit",
            {
                "association_id": str(association_id or world.association_id),
                "label": label,
                "street": f"{label} Made-up Lane",
                "city": "Springfield",
                "postal_code": "00000",
            },
            world.admin,
        )["unit_id"]
    )
    executed(
        "set_ownership",
        {
            "unit_id": str(unit_id),
            "person_ids": [str(person_id) for person_id in owners],
            "start_date": since,
        },
        world.admin,
    )
    return unit_id


def sold(world: World, unit_id: UUID, on: str = "2024-06-01") -> UUID:
    """The home passes to a person with no address on a day far in the
    past, so that whoever owned it until then owns it no more today. No
    clock is set: the day is written out. Gives the buyer."""
    buyer = a_person(world, "A Made-up Buyer")
    executed(
        "set_ownership",
        {"unit_id": str(unit_id), "person_ids": [str(buyer)], "start_date": on},
        world.admin,
    )
    return buyer


def their_email(two_companies: TwoCompanies, **fields: Any) -> UUID:
    """An email of company B, taken in by its admin from its own owner's
    address. The company is left set to A."""
    b = two_companies.b
    set_company(b.id)
    email_id = receive(staff_actor(b.admin_id), b.owner_email, **fields)
    set_company(two_companies.a.id)
    return email_id


# --- Sessions ----------------------------------------------------------------------


def owner_session(company: CompanyData) -> ApiClient:
    """A client signed in to the company's portal as the fixture's owner,
    whose record holds `owner_email` and who owns the first home."""
    client = ApiClient()
    response = portal_login(client, company.id, company.owner_email, PASSWORD)
    assert response.status_code == 200, response.content
    assert client.get("/api/portal/me").status_code == 200
    return client


def staff_session(company: CompanyData) -> ApiClient:
    """A client signed in as a company's admin."""
    client = ApiClient()
    assert client.login(company.admin_email).status_code == 200
    return client


# --- The statements a request sends ---------------------------------------------------


def statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """Every statement one GET sends, which must answer 200."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


def own(sent: list[str]) -> list[str]:
    """A reading's statements without the five every signed-in request
    sends: the savepoint and its release, the session's row, the company's
    setting and the signed-in person's row."""
    assert len(sent) >= 5, sent
    assert sent[0].startswith("SAVEPOINT "), sent[0]
    assert '"django_session"' in sent[1], sent[1]
    assert sent[2].startswith("SELECT set_config('app.company_id'"), sent[2]
    assert '"staff_user"' in sent[3] and '"password"' in sent[3], sent[3]
    assert sent[-1].startswith("RELEASE SAVEPOINT "), sent[-1]
    return sent[4:-1]


def naming(sent: list[str], table: str) -> list[str]:
    """The statements that are a reading of a table: those whose first
    `FROM` names it, as the ORM quotes it. `"owner_email"` is not
    `"owner_email_handling"`, and a statement that names a table only in a
    condition, as the emails' under a status name their handlings, is not
    a reading of it."""
    return [
        sql
        for sql in sent
        if " FROM " in sql and sql.split(" FROM ", 1)[1].startswith(f'"{table}"')
    ]


def writes(sent: list[str]) -> list[str]:
    """The statements that change a row other than the session's, or take
    a lock."""
    return [
        sql
        for sql in sent
        if (sql.lstrip().upper().startswith(CHANGING) and "django_session" not in sql)
        or any(lock in sql for lock in LOCKING)
    ]


# --- Work, the shell's count and the Audit log ----------------------------------------


def queue_of(client: ApiClient, **query: Any) -> dict[str, Any]:
    """The queue, which must answer 200 with the fourteen kinds in order."""
    response = client.get(QUEUE, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"scope", "association", "kinds"}
    assert [kind["kind"] for kind in body["kinds"]] == KINDS
    for kind in body["kinds"]:
        assert set(kind) == {"kind", "count", "items"}
    return body


def kind_of(body: dict[str, Any], kind: str = "owner_email") -> dict[str, Any]:
    """One kind of the queue: its count and its items."""
    (found,) = [entry for entry in body["kinds"] if entry["kind"] == kind]
    of_kind: dict[str, Any] = found
    return of_kind


def board_of(client: ApiClient, **query: Any) -> dict[str, Any]:
    """The board, which must answer 200 with its four keys."""
    response = client.get(BOARD, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"scope", "items", "unplaced", "totals"}
    return body


def waiting_of(client: ApiClient) -> dict[str, int]:
    """The shell's counts, which must answer 200 with their seven keys."""
    response = client.get(WAITING)
    assert response.status_code == 200, response.content
    body: dict[str, int] = response.json()
    assert set(body) == {
        "work",
        "invoice_emails",
        "questionnaires",
        "owner_emails",
        "owner_questions",
        "vendor_submissions",
        "architectural_requests",
    }
    return body


def entries_of(client: ApiClient, **query: Any) -> dict[str, dict[str, Any]]:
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


def email_thing(
    email_id: UUID | str | None, name: str | None, day: str | None
) -> dict[str, Any]:
    """The thing of an owner's email as the log and Work send it, every
    name written out: the kind, the subject as its name, the received day,
    and the email's own address as its target, or no target for no id."""
    return {
        "kind": "owner_email",
        "command_name": None,
        "name": name,
        "name_set": None,
        "home": None,
        "invoice_number": None,
        "amount_cents": None,
        "day": day,
        "period": None,
        "version": None,
        "rule_kind": None,
        "target": None
        if email_id is None
        else {
            "page": "owner_email",
            "association_id": None,
            "period": None,
            "bank_account_id": None,
            "packet_id": None,
            "questionnaire_id": None,
            "email_id": str(email_id),
            "vendor_id": None,
            "document_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
            "reserve_plan_id": None,
        },
    }
