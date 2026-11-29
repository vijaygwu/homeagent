"""The two read endpoints of the invoice inbox (A1-12)."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Agent
from actions.tests.world import table_counts, table_rows
from agents.invoice import AGENT_NAME, code_emails
from agents.model import StandInInvoiceModel
from agents.models import InvoiceCoding
from agents.tests.support import DESCRIPTION, Inbox, ScriptedInvoiceModel, needs_person
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed
from tenancy.context import set_company

LIST = "/api/invoice-emails"
STATUSES = ("new", "proposed", "needs_person", "approved", "rejected")


def one_of_each(inbox: Inbox) -> dict[str, UUID]:
    """An email in each of the five states, taken in in that order, so that
    the last is the newest. The fixture's own email, which needs a person,
    is older than all of them."""
    new = inbox.take_in(number="GW-N")
    proposed = inbox.take_in(number="GW-P")
    handed = inbox.take_in(number="GW-H", bill_to="Property Manager")
    approved = inbox.take_in(number="GW-A")
    rejected = inbox.take_in(number="GW-R")
    code_emails(
        inbox.company_id,
        [proposed, handed, approved, rejected],
        StandInInvoiceModel(),
    )
    proposals = dict(InvoiceCoding.objects.values_list("email_id", "proposal_id"))
    executed(
        "approve_proposal",
        {"proposal_id": str(proposals[approved])},
        inbox.world.actors["accountant"],
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(proposals[rejected])},
        inbox.world.actors["manager"],
    )
    return {
        "new": new,
        "proposed": proposed,
        "needs_person": handed,
        "approved": approved,
        "rejected": rejected,
    }


def listed(client: ApiClient, **query: Any) -> Any:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    return response.json()


@pytest.mark.django_db
def test_the_list_shows_each_email_with_its_status(inbox: Inbox) -> None:
    """The list returns the emails newest first, each with its id, received
    date, sender, subject and status, and nothing else; and filters by each
    of the five statuses."""
    emails = one_of_each(inbox)
    fixture_email = inbox.world.company.email_id
    client = inbox.world.client("admin")
    page = listed(client)
    assert page["next_cursor"] is None
    assert [item["id"] for item in page["items"]] == [
        str(emails[status])
        for status in ("rejected", "approved", "needs_person", "proposed", "new")
    ] + [str(fixture_email)]
    assert [item["status"] for item in page["items"]] == [
        "rejected",
        "approved",
        "needs_person",
        "proposed",
        "new",
        "needs_person",
    ]
    assert page["items"][3] == {
        "id": str(emails["proposed"]),
        "received_date": "2025-03-10",
        "from_address": inbox.sender,
        "subject": "Invoice GW-P",
        "status": "proposed",
        # What the agent found: the association it placed the email in,
        # the vendor it matched and the amount it read. No reason.
        "association": {"id": str(inbox.association_id), "name": "Alder Association 1"},
        "vendor": {"id": str(inbox.vendor_id), "name": "Greenway Lawn Care"},
        "amount_cents": 125_000,
        "reason": None,
    }
    for status in STATUSES:
        items = listed(client, status=status)["items"]
        expected = [str(emails[status])]
        if status == "needs_person":
            expected.append(str(fixture_email))
        assert [item["id"] for item in items] == expected, status
        assert {item["status"] for item in items} == {status}
    # Anything else is refused, and nothing is written for it.
    entries = AuditEntry.objects.count()
    for query in ({"status": "pending"}, {"status": ""}, {"limit": 0}, {"limit": 201}):
        assert client.get(LIST, query).status_code == 422, query
    assert client.get(LIST, {"cursor": "not-a-cursor"}).status_code == 422
    assert AuditEntry.objects.count() == entries


@pytest.mark.django_db
def test_the_list_is_paged_newest_first(inbox: Inbox) -> None:
    """Paging over the list with a limit returns every email once, newest
    first, with a cursor until the last page; with a filter as without."""
    taken = [inbox.take_in() for _ in range(7)]
    newest_first = [str(email_id) for email_id in reversed(taken)] + [
        str(inbox.world.company.email_id)
    ]
    client = inbox.world.client("read_only")
    seen: list[str] = []
    cursor = None
    pages = 0
    while pages < 6:
        query: dict[str, Any] = {"limit": 3}
        if cursor is not None:
            query["cursor"] = cursor
        page = listed(client, **query)
        seen += [item["id"] for item in page["items"]]
        pages += 1
        cursor = page["next_cursor"]
        if cursor is None:
            break
        assert len(page["items"]) == 3
    assert seen == newest_first
    assert pages == 3
    # The same with a filter: the seven new ones, three to a page.
    first = listed(client, status="new", limit=3)
    assert [item["id"] for item in first["items"]] == newest_first[:3]
    second = listed(client, status="new", limit=4, cursor=first["next_cursor"])
    assert [item["id"] for item in second["items"]] == newest_first[3:7]
    assert second["next_cursor"] is None
    assert listed(client, limit=200)["next_cursor"] is None
    assert len(listed(client, limit=8)["items"]) == 8


@pytest.mark.django_db
def test_one_email_is_shown_with_its_coding(inbox: Inbox) -> None:
    """The detail returns the email and its coding, with the proposal's
    payload turned into names: the association, the vendor, the account and
    its fund, and who proposed it."""
    emails = one_of_each(inbox)
    client = inbox.world.client("manager")
    agent = Agent.objects.get(name=AGENT_NAME)

    def detail(status: str) -> Any:
        response = client.get(f"{LIST}/{emails[status]}")
        assert response.status_code == 200, response.content
        return response.json()

    new = detail("new")
    assert new == {
        "id": str(emails["new"]),
        "received_date": "2025-03-10",
        "from_address": inbox.sender,
        "subject": "Invoice GW-N",
        "body": new["body"],
        "status": "new",
        "coding": None,
    }
    assert new["body"].startswith(f"Bill to: {inbox.association_name}\nInvoice number")

    handed = detail("needs_person")
    coding = InvoiceCoding.objects.get(email_id=emails["needs_person"])
    assert handed["status"] == "needs_person"
    assert handed["coding"] == {
        "outcome": "needs_person",
        "reason": "no association has the name on the Bill to line",
        "model": "stand-in",
        "coded_at": iso_utc(coding.created_at),
        "proposal": None,
    }

    proposed = detail("proposed")
    proposal_id = InvoiceCoding.objects.get(email_id=emails["proposed"]).proposal_id
    assert proposed["status"] == "proposed"
    assert proposed["coding"]["outcome"] == "proposed"
    assert proposed["coding"]["reason"] is None
    assert proposed["coding"]["proposal"] == {
        "id": str(proposal_id),
        "status": "pending",
        "proposed_by": {"agent_id": str(agent.id), "name": "Invoice agent"},
        "association": {
            "id": str(inbox.association_id),
            "name": "Alder Association 1",
        },
        "vendor": {"id": str(inbox.vendor_id), "name": "Greenway Lawn Care"},
        "account": {"code": "6100", "name": "Landscaping"},
        "fund": {"code": "operating", "name": "Operating fund"},
        "invoice_number": "GW-P",
        "invoice_date": "2025-03-10",
        "amount_cents": 125_000,
        "description": DESCRIPTION,
    }
    for status in ("approved", "rejected"):
        shown = detail(status)
        assert shown["status"] == status
        assert shown["coding"]["proposal"]["status"] == status
        assert shown["coding"]["outcome"] == "proposed"

    # An account of the reserve fund is shown with that fund.
    roof = inbox.take_in(number="GW-ROOF")
    code_emails(
        inbox.company_id,
        [roof],
        ScriptedInvoiceModel(inbox.coded(account_role="expense_roofing")),
    )
    shown = client.get(f"{LIST}/{roof}").json()["coding"]["proposal"]
    assert (shown["account"], shown["fund"]) == (
        {"code": "7100", "name": "Roofing"},
        {"code": "reserve", "name": "Reserve fund"},
    )
    # A decline keeps the model's own reason, and names no proposal.
    declined = inbox.take_in()
    code_emails(
        inbox.company_id,
        [declined],
        ScriptedInvoiceModel(needs_person("the vendor is not on file")),
    )
    shown = client.get(f"{LIST}/{declined}").json()
    assert (shown["status"], shown["coding"]["reason"], shown["coding"]["model"]) == (
        "needs_person",
        "the vendor is not on file",
        "scripted",
    )


@pytest.mark.django_db
def test_who_may_read_the_inbox(inbox: Inbox, api_client: ApiClient) -> None:
    """All four roles can read both endpoints. Without a session both
    answer 401. An id that is no email's answers 404, and one that is not
    an id 422."""
    emails = one_of_each(inbox)
    for role in ("admin", "manager", "accountant", "read_only"):
        client = inbox.world.client(role)
        assert len(listed(client)["items"]) == 6, role
        for email_id in emails.values():
            assert client.get(f"{LIST}/{email_id}").status_code == 200, role
    assert api_client.get(LIST).status_code == 401
    assert api_client.get(f"{LIST}/{emails['new']}").status_code == 401
    client = inbox.world.client("admin")
    missing = client.get(f"{LIST}/{uuid4()}")
    assert (missing.status_code, missing.json()) == (404, {"detail": "not found"})
    assert client.get(f"{LIST}/not-an-id").status_code == 422


@pytest.mark.django_db
def test_another_companys_emails_are_not_shown(two_companies: TwoCompanies) -> None:
    """A signed-in user sees the emails of their own company only: the list
    holds none of another company's, and another company's email answers
    404 like an id that is no email's."""
    a, b = two_companies.a, two_companies.b
    client = ApiClient()
    assert client.login(a.admin_email).status_code == 200
    assert [item["id"] for item in listed(client)["items"]] == [str(a.email_id)]
    assert client.get(f"{LIST}/{a.email_id}").status_code == 200
    other = client.get(f"{LIST}/{b.email_id}")
    assert (other.status_code, other.json()) == (404, {"detail": "not found"})
    set_company(b.id)
    assert InvoiceCoding.objects.filter(email_id=b.email_id).count() == 1


def _paged(client: ApiClient, **query: Any) -> list[str]:
    """The ids of every page of the list, one email to a page, following
    each cursor."""
    seen: list[str] = []
    cursor = None
    for _ in range(100):
        asked = dict(query, limit=1)
        if cursor is not None:
            asked["cursor"] = cursor
        page = listed(client, **asked)
        assert len(page["items"]) <= 1
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    return seen


@pytest.mark.django_db
def test_waiting_lists_the_emails_that_are_not_finished(inbox: Inbox) -> None:
    """protects=U4-8: the inbox opens on the emails that are not finished,
    the new ones, those to decide and those that need a person, and an
    approved or a rejected one is behind the choice;
    fails_when=`status=waiting` lists another set of emails than
    `status=new`, `status=proposed` and `status=needs_person` list together,
    as when a new email is left out or an approved one is let through; the
    emails are not newest first; an item reads `waiting` and not its own
    status; an email is under none or under two of `waiting`, `approved`
    and `rejected`; a page of one loses an email or gives one twice; or no
    status no longer lists every email;
    no_claim=six emails, one in each of the five states and the fixture's;
    the stand-in model codes them.
    """
    emails = one_of_each(inbox)
    fixture_email = str(inbox.world.company.email_id)
    client = inbox.world.client("read_only")

    waiting = listed(client, status="waiting")

    assert waiting["next_cursor"] is None
    # Newest first, each with its own status: no item reads `waiting`.
    assert [(item["id"], item["status"]) for item in waiting["items"]] == [
        (str(emails["needs_person"]), "needs_person"),
        (str(emails["proposed"]), "proposed"),
        (str(emails["new"]), "new"),
        (fixture_email, "needs_person"),
    ]
    assert waiting["items"][1] == {
        "id": str(emails["proposed"]),
        "received_date": "2025-03-10",
        "from_address": inbox.sender,
        "subject": "Invoice GW-P",
        "status": "proposed",
        "association": {"id": str(inbox.association_id), "name": "Alder Association 1"},
        "vendor": {"id": str(inbox.vendor_id), "name": "Greenway Lawn Care"},
        "amount_cents": 125_000,
        "reason": None,
    }
    # Exactly the emails the three statuses list.
    of_three = [
        item["id"]
        for status in ("new", "proposed", "needs_person")
        for item in listed(client, status=status)["items"]
    ]
    assert len(of_three) == 4
    assert {item["id"] for item in waiting["items"]} == set(of_three)
    # Every email is under `waiting`, `approved` or `rejected`, and under
    # one of the three only.
    everything = [item["id"] for item in listed(client)["items"]]
    assert len(everything) == 6
    under = {
        name: [item["id"] for item in listed(client, status=name)["items"]]
        for name in ("waiting", "approved", "rejected")
    }
    assert under["approved"] == [str(emails["approved"])]
    assert under["rejected"] == [str(emails["rejected"])]
    for email_id in everything:
        assert [name for name, ids in under.items() if email_id in ids] in (
            ["waiting"],
            ["approved"],
            ["rejected"],
        ), email_id
    # With one email to a page the cursor gives each once, in that order.
    assert _paged(client, status="waiting") == [item["id"] for item in waiting["items"]]
    assert _paged(client) == everything
    # No status still lists every email, the finished ones among them.
    assert set(everything) == {str(email_id) for email_id in emails.values()} | {
        fixture_email
    }
    # The value is `waiting` and no other spelling of it.
    for query in ({"status": "Waiting"}, {"status": "open"}, {"status": "all"}):
        assert client.get(LIST, query).status_code == 422, query


@pytest.mark.django_db
def test_the_list_under_waiting_reads_and_shows_one_company(
    inbox: Inbox, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=U4-10 and work rules 1, 6 and 7: the list of the emails
    that are not finished reads, every staff role may read it, it shows
    nothing of another company, and it asks the database as often for a
    page of two as for a page of fifty;
    fails_when=`status=waiting` answers anything but 401 with no session or
    anything but 200 to one of the four roles, a request writes a row or an
    audit entry, an email of another company is listed, or a page of fifty
    runs more statements than a page of two;
    no_claim=company A with 54 emails that wait and company B with one;
    the two counts are made inside this test and compared with each other.
    """
    world = inbox.world
    one_of_each(inbox)
    for _ in range(50):
        inbox.take_in()
    assert api_client.get(LIST, {"status": "waiting"}).status_code == 401
    for role in ("admin", "manager", "accountant", "read_only"):
        page = listed(world.client(role), status="waiting")
        assert len(page["items"]) == 50, role
        assert page["next_cursor"] is not None, role

    client = world.client("accountant")
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    def asked(limit: int) -> list[str]:
        """The statements one page of that size runs."""
        with CaptureQueriesContext(connection) as captured:
            page = listed(client, status="waiting", limit=limit)
        assert len(page["items"]) == limit
        return [entry["sql"] for entry in captured.captured_queries]

    of_two, of_fifty = asked(2), asked(50)
    assert len(of_two) == len(of_fifty)
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [
        sql for sql in (*of_two, *of_fifty) if sql.lstrip().upper().startswith(changing)
    ]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries

    # Company B sees its own one email that waits, and none of the 54.
    theirs = ApiClient()
    assert theirs.login(two_companies.b.admin_email).status_code == 200
    assert [item["id"] for item in listed(theirs, status="waiting")["items"]] == [
        str(two_companies.b.email_id)
    ]
    mine = _paged(client, status="waiting")
    assert len(mine) == 54 and str(two_companies.b.email_id) not in mine
