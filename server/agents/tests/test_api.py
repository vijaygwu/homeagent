"""The two read endpoints of the invoice inbox (A1-12)."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Agent
from actions.tests.world import table_counts, table_rows
from agents import api as agents_api
from agents.invoice import AGENT_NAME, code_emails
from agents.model import StandInInvoiceModel
from agents.models import InvoiceCoding
from agents.tests.support import (
    DESCRIPTION,
    Inbox,
    ScriptedInvoiceModel,
    needs_person,
    plain_body,
)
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
    # The fixture's second email, which the admin set aside, is newer than
    # its first, so it stands before it.
    assert [item["id"] for item in page["items"]] == [
        str(emails[status])
        for status in ("rejected", "approved", "needs_person", "proposed", "new")
    ] + [str(inbox.world.company.set_aside_email_id), str(fixture_email)]
    assert [item["status"] for item in page["items"]] == [
        "rejected",
        "approved",
        "needs_person",
        "proposed",
        "new",
        "set_aside",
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
        # No other email has its sender and its invoice number.
        "possible_duplicates": [],
        # Not picked for a blind check.
        "to_check": False,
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
    # The fixture's two come last, its second email before its first.
    newest_first = [str(email_id) for email_id in reversed(taken)] + [
        str(inbox.world.company.set_aside_email_id),
        str(inbox.world.company.email_id),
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
        # The key of the bill a person may record from it by hand; and
        # nothing a person did, no bill under that key and no possible
        # duplicate.
        "bill_key": f"invoice-inbox:bill:{emails['new']}",
        "handling": None,
        "unlinked_bill": None,
        "duplicate_details": [],
        # And no blind check, no mistake reported and none to report.
        "to_check": False,
        "check_state": None,
        "check": None,
        "mistake": None,
        "can_report_mistake": False,
        "books_differ": None,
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
        assert len(listed(client)["items"]) == 7, role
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
    assert [item["id"] for item in listed(client)["items"]] == [
        str(a.set_aside_email_id),
        str(a.email_id),
    ]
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
    no_claim=seven emails, one in each of the five states and the
    fixture's two, the second of which a person set aside; the stand-in
    model codes them.
    """
    emails = one_of_each(inbox)
    fixture_email = str(inbox.world.company.email_id)
    set_aside_email = str(inbox.world.company.set_aside_email_id)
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
        "possible_duplicates": [],
        # Not picked for a blind check.
        "to_check": False,
    }
    # Exactly the emails the three statuses list.
    of_three = [
        item["id"]
        for status in ("new", "proposed", "needs_person")
        for item in listed(client, status=status)["items"]
    ]
    assert len(of_three) == 4
    assert {item["id"] for item in waiting["items"]} == set(of_three)
    # Every email is under `waiting`, `approved`, `rejected`,
    # `recorded_by_hand` or `set_aside`, and under one of the five only.
    everything = [item["id"] for item in listed(client)["items"]]
    assert len(everything) == 7
    under = {
        name: [item["id"] for item in listed(client, status=name)["items"]]
        for name in (
            "waiting",
            "approved",
            "rejected",
            "recorded_by_hand",
            "set_aside",
        )
    }
    assert under["approved"] == [str(emails["approved"])]
    assert under["rejected"] == [str(emails["rejected"])]
    assert under["recorded_by_hand"] == []
    # The fixture's second email, which a person set aside.
    assert under["set_aside"] == [set_aside_email]
    for email_id in everything:
        assert [name for name, ids in under.items() if email_id in ids] in (
            ["waiting"],
            ["approved"],
            ["rejected"],
            ["recorded_by_hand"],
            ["set_aside"],
        ), email_id
    # With one email to a page the cursor gives each once, in that order.
    assert _paged(client, status="waiting") == [item["id"] for item in waiting["items"]]
    assert _paged(client) == everything
    # No status still lists every email, the finished ones among them.
    assert set(everything) == {str(email_id) for email_id in emails.values()} | {
        fixture_email,
        set_aside_email,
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


# --- U5-5 of docs/specs/u5-rows-that-name-the-thing.md ---------------------------

# The four names a row of the list gains, with nothing in them.
FOUR_NULLS = {"association": None, "vendor": None, "amount_cents": None, "reason": None}


def _four(item: dict[str, Any]) -> dict[str, Any]:
    """What a row of the list says the agent found, or why it stopped."""
    return {name: item[name] for name in FOUR_NULLS}


def _of_one_email(client: ApiClient, email_id: UUID | str) -> dict[str, Any]:
    """The same four, as the reading of one email gives them under
    `coding`: the three of the proposal, and the coding's reason."""
    response = client.get(f"{LIST}/{email_id}")
    assert response.status_code == 200, response.content
    coding = response.json()["coding"]
    proposal = None if coding is None else coding["proposal"]
    return {
        "association": None if proposal is None else proposal["association"],
        "vendor": None if proposal is None else proposal["vendor"],
        "amount_cents": None if proposal is None else proposal["amount_cents"],
        "reason": None if coding is None else coding["reason"],
    }


@pytest.mark.django_db
def test_a_row_of_the_list_holds_what_the_agent_found_or_why_it_stopped(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U5-5: a row of the invoice inbox shows what an approver
    needs before opening it: the association, the vendor and the amount
    the agent found, or the reason it stopped, and nothing made up;
    fails_when=for an email in any of the five states, or the fixture's,
    a row's `association`, `vendor`, `amount_cents` or `reason` is not
    what the reading of that one email gives under `coding`; a proposed,
    an approved or a rejected email lacks one of the three or holds a
    reason; an email that needs a person holds an association, a vendor or
    an amount, or lacks its reason; a new email holds anything; of two
    proposed emails of two vendors and two amounts a row holds the
    other's; the same fails under `status=waiting`; or the four follow
    the status the list writes and not the coding's rows;
    no_claim=eight emails, coded by the stand-in but for the fixture's
    second, which a person set aside; the status is replaced
    by a function that answers `rejected` for every email, as
    server/work/tests/test_one_rule.py replaces it.
    """
    emails = one_of_each(inbox)
    # A second proposed email, of another vendor and another amount.
    executed(
        "create_vendor",
        {
            "name": "Hillside Paving",
            "trade": "landscaping",
            "email": "hillside-billing@example.com",
        },
        inbox.admin,
    )
    other = inbox.take_in(
        number="GW-Q",
        from_address="Hillside Paving <hillside-billing@example.com>",
        body=plain_body(
            inbox.association_name, "GW-Q", amount="$2,345.67", signed="Hillside Paving"
        ),
    )
    code_emails(inbox.company_id, [other], StandInInvoiceModel())
    fixture_email = inbox.world.company.email_id
    client = inbox.world.client("read_only")

    rows = {item["id"]: item for item in listed(client)["items"]}

    assert len(rows) == 8
    # Each row is what the reading of that one email gives.
    for email_id in (*emails.values(), other, fixture_email):
        assert _four(rows[str(email_id)]) == _of_one_email(client, email_id), email_id
    # Written out. What the stand-in found for the three whose coding
    # names a proposal, whatever became of it: the inbox's association, its
    # vendor and 1,250.00, and no reason.
    found = {
        "association": {"id": str(inbox.association_id), "name": "Alder Association 1"},
        "vendor": {"id": str(inbox.vendor_id), "name": "Greenway Lawn Care"},
        "amount_cents": 125_000,
        "reason": None,
    }
    for state in ("proposed", "approved", "rejected"):
        assert _four(rows[str(emails[state])]) == found, state
    # The other proposed email holds its own vendor and amount, and
    # neither row holds the other's.
    assert rows[str(other)]["vendor"]["name"] == "Hillside Paving"
    assert rows[str(other)]["vendor"]["id"] != str(inbox.vendor_id)
    assert rows[str(other)]["amount_cents"] == 234_567
    assert rows[str(other)]["association"] == found["association"]
    assert rows[str(other)]["reason"] is None
    # One that needs a person holds its reason, and nothing the agent
    # read: the server holds none.
    assert _four(rows[str(emails["needs_person"])]) == {
        **FOUR_NULLS,
        "reason": "no association has the name on the Bill to line",
    }
    assert _four(rows[str(fixture_email)]) == {
        **FOUR_NULLS,
        "reason": "no association is named",
    }
    # A new email holds four nulls.
    assert _four(rows[str(emails["new"])]) == FOUR_NULLS

    # The same under `waiting`, for the five of the seven that wait.
    waiting = {item["id"]: item for item in listed(client, status="waiting")["items"]}
    assert set(waiting) == {
        str(emails["new"]),
        str(emails["proposed"]),
        str(emails["needs_person"]),
        str(other),
        str(fixture_email),
    }
    for email_id, item in waiting.items():
        assert _four(item) == _four(rows[email_id]), email_id
    # And under one status.
    (handed,) = [
        item
        for item in listed(client, status="needs_person")["items"]
        if item["id"] == str(emails["needs_person"])
    ]
    assert _four(handed) == _four(rows[str(emails["needs_person"])])

    # The four are read from the rows, and not from the status: with the
    # status answered `rejected` for every email, the new email still holds
    # four nulls and the one that needs a person its reason alone.
    monkeypatch.setattr(
        agents_api, "email_status", lambda handling, outcome, proposal: "rejected"
    )
    renamed = {item["id"]: item for item in listed(client)["items"]}
    assert {item["status"] for item in renamed.values()} == {"rejected"}
    for email_id, item in renamed.items():
        assert _four(item) == _four(rows[email_id]), email_id
    assert _four(renamed[str(emails["new"])]) == FOUR_NULLS
    assert _four(renamed[str(emails["needs_person"])]) == {
        **FOUR_NULLS,
        "reason": "no association has the name on the Bill to line",
    }


@pytest.mark.django_db
def test_the_list_with_its_rows_reads_and_asks_as_often_for_fifty_as_for_two(
    inbox: Inbox, api_client: ApiClient
) -> None:
    """protects=U5-5, U5-12 and work rules 1 and 6: the list of the emails
    with what the agent found reads, and asks the database the same number
    of times for a page of two as for a page of fifty;
    fails_when=the list answers anything but 401 with no session or
    anything but 200 to one of the four roles, it accepts a POST, a
    request runs a statement that changes a row other than the session's
    or takes a lock, a fenced table holds another row afterwards, or a
    page of fifty runs a statement more than a page of two, with no status
    or with `waiting`: as one statement for each email to read its vendor;
    no_claim=fifty emails, a proposed one of two vendors in turn and one
    that needs a person in turn, so that a page of two holds one of each;
    the two counts are made inside this test and compared with each other.
    """
    world = inbox.world
    executed(
        "create_vendor",
        {
            "name": "Hillside Paving",
            "trade": "landscaping",
            "email": "hillside-billing@example.com",
        },
        inbox.admin,
    )
    senders = [
        (inbox.vendor_name, inbox.vendor_email),
        ("Hillside Paving", "hillside-billing@example.com"),
    ]
    taken = []
    for number in range(25):
        name, address = senders[number % 2]
        taken.append(
            inbox.take_in(
                number=f"GW-C{number}",
                from_address=f"{name} <{address}>",
                body=plain_body(
                    inbox.association_name,
                    f"GW-C{number}",
                    amount=f"${100 + number}.00",
                    signed=name,
                ),
            )
        )
        taken.append(inbox.take_in(number=f"GW-D{number}", bill_to="Property Manager"))
    code_emails(inbox.company_id, taken, StandInInvoiceModel())
    assert api_client.get(LIST).status_code == 401
    for role in ("admin", "manager", "accountant", "read_only"):
        client = world.client(role)
        page = listed(client, limit=50)
        assert len(page["items"]) == 50, role
        assert client.post(LIST, {}).status_code == 405, role

    client = world.client("accountant")
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    def asked(limit: int, **query: Any) -> list[str]:
        """The statements one page of that size runs."""
        with CaptureQueriesContext(connection) as captured:
            page = listed(client, limit=limit, **query)
        assert len(page["items"]) == limit
        # A page of two holds one that needs a person and one proposed.
        assert {item["status"] for item in page["items"]} == {
            "needs_person",
            "proposed",
        }
        return [entry["sql"] for entry in captured.captured_queries]

    every_statement: list[str] = []
    for query in ({}, {"status": "waiting"}):
        of_two, of_fifty = asked(2, **query), asked(50, **query)
        assert len(of_two) == len(of_fifty), query
        # The associations and the vendors are each read once.
        for table in ('"association"', '"vendor"'):
            assert len([sql for sql in of_fifty if table in sql]) == 1, (query, table)
        every_statement += [*of_two, *of_fifty]
    # Twenty-five amounts of two vendors, each in its own row.
    page = listed(client, limit=50)["items"]
    assert sorted(
        item["amount_cents"] for item in page if item["amount_cents"] is not None
    ) == [(100 + number) * 100 for number in range(25)]
    assert {item["vendor"]["name"] for item in page if item["vendor"] is not None} == {
        "Greenway Lawn Care",
        "Hillside Paving",
    }
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [
        sql for sql in every_statement if sql.lstrip().upper().startswith(changing)
    ]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any(
        "FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in every_statement
    )
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
