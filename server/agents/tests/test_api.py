"""The two read endpoints of the invoice inbox (A1-12)."""

from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.models import Agent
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
