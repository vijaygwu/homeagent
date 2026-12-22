"""The readings of the invoices vendors send, for the vendor and for staff
(criteria 2, 10, 12, 13 and 14 of
docs/specs/m3-6-a-vendor-sends-an-invoice.md). Every test is rolled back.
"""

import datetime
import json
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.models import StaffUser
from actions.tests.world import ROLES, World, audit_entry_of
from conftest import (
    PASSWORD,
    ApiClient,
    TwoCompanies,
    executed,
    run_command,
)
from ledger.chart import ACCOUNTS
from ledger.models import VendorBill
from ledger.tests.actors import system_actor
from ledger.tests.documents import invoice_payload
from portal.tests.support import read_today
from tenancy.context import set_company
from vendorportal.models import VendorSubmission
from vendorportal.submissions import trade_account_code
from vendorportal.tests.submission_support import (
    FORM,
    REASON,
    RECORD,
    SENT,
    STAFF,
    TYPED,
    Sender,
    give_back,
    new_sender,
    post_invoice,
    record,
    sent,
)
from vendorportal.tests.support import NOT_FOUND
from vendors.tests.support import cover_payload, hold_to, record_certificate
from vendors.tests.support import record_tax_form as record_form

pytestmark = pytest.mark.django_db

DAY = "2025-03-20"


@pytest.fixture
def sender(world: World) -> Sender:
    return new_sender(world)


def _many(world: World, sender: Sender, count: int) -> None:
    """Submissions of one vendor of the day before, written through the
    ORM: a day takes twenty by the command."""
    day = read_today().date - datetime.timedelta(days=1)
    for number in range(count):
        VendorSubmission.objects.create(
            company_id=world.company.id,
            login_id=sender.login_id,
            vendor_id=sender.vendor.vendor_id,
            association_id=sender.books.association_id,
            invoice_number=f"MANY-{number}",
            invoice_date=day,
            amount_cents=100 + number,
            description="Made-up work",
            sent_on=day,
        )


def _ids(client: ApiClient, **query: Any) -> list[str]:
    return [row["id"] for row in client.get(STAFF, query).json()["items"]]


# --- The vendor's ---------------------------------------------------------------------


def test_the_vendors_answers_hold_nothing_of_the_staff(
    world: World, sender: Sender
) -> None:
    """protects=criterion 12: no id, no staff member's name or address, no
    account, no fund and nothing of another vendor in any of the three
    answers;
    fails_when=a name is added to one, or a value of those is in it;
    no_claim=an id a person typed into a field would be shown as text.
    """
    manager = StaffUser.objects.get(pk=world.staff_ids["manager"])
    executed(
        "set_staff_name",
        {"staff_user_id": str(manager.id), "name": "Marguerite Example"},
        world.admin,
    )
    other = new_sender(world)
    sent(world, other, invoice_number="THEIRS-1", description="Their own work")
    submission_id = sent(world, sender)
    give_back(world, submission_id)
    posted = post_invoice(world, sender)
    listed = sender.client.get(SENT)
    form = sender.client.get(FORM)
    set_company(world.company.id)
    item = {
        "association_name",
        "invoice_number",
        "invoice_date",
        "amount_cents",
        "description",
        "state",
        "reason",
    }
    assert set(posted.json()) == item
    assert set(listed.json()) == {"items", "more"}
    assert [set(row) for row in listed.json()["items"]] == [item, item]
    assert set(form.json()) == {"can_send", "associations"}
    held = "".join(response.content.decode() for response in (posted, listed, form))
    ids = [
        submission_id,
        sender.login_id,
        sender.vendor.vendor_id,
        sender.books.association_id,
        manager.id,
    ]
    for word in (
        *map(str, ids),
        "Marguerite",
        manager.email,
        "THEIRS-1",
        "Their own work",
        other.association_name,
        other.vendor.name,
        "account",
        "fund",
        "_id",
    ):
        assert word not in held, word


def test_the_vendors_list_holds_the_last_hundred(world: World, sender: Sender) -> None:
    """protects=criterion 14: 100 and `more` for 101, sent last first;
    fails_when=another number is given, or `more` is said of 100;
    no_claim=the page says that only the last 100 are shown.
    """
    _many(world, sender, 100)
    body = sender.client.get(SENT).json()
    assert (len(body["items"]), body["more"]) == (100, False)
    set_company(world.company.id)
    sent(world, sender, invoice_number="THE-LAST")
    body = sender.client.get(SENT).json()
    assert (len(body["items"]), body["more"]) == (100, True)
    assert [row["invoice_number"] for row in body["items"][:2]] == [
        "THE-LAST",
        "MANY-99",
    ]
    assert body["items"][-1]["invoice_number"] == "MANY-1"


# --- The staff's ----------------------------------------------------------------------


def test_every_role_reads_the_list(world: World, sender: Sender) -> None:
    """protects="Endpoints": a row holds what the vendor typed and the
    vendor's standing on the day handed in, for every role;
    fails_when=a value or a name of the row differs, or a role is refused;
    no_claim=who may record or return is the commands' own.
    """
    chosen = sent(world, sender)
    typed = sent(world, sender, association_name=None, other_association=TYPED)
    row = VendorSubmission.objects.get(pk=chosen)
    for role in ROLES:
        client = world.client(role)
        items = client.get(STAFF, {"status": "waiting", "on": DAY}).json()["items"]
        assert [item["id"] for item in items] == [str(chosen), str(typed)]
        standing = items[0]["vendor"].pop("standing")
        assert standing is not None
        assert items[0] == {
            "id": str(chosen),
            "sent_on": read_today().iso,
            "status": "waiting",
            "vendor": {
                "id": str(sender.vendor.vendor_id),
                "name": sender.vendor.name,
            },
            "association": {
                "id": str(sender.books.association_id),
                "name": sender.association_name,
            },
            "invoice_number": row.invoice_number,
            "invoice_date": "2025-03-10",
            "amount_cents": 12_500,
        }
        assert items[1]["association"] == {"id": None, "name": TYPED}
        without = client.get(STAFF).json()["items"]
        assert [item["vendor"]["standing"] for item in without] == [None, None]


def test_the_list_gives_what_insurance_is_required(
    world: World, sender: Sender
) -> None:
    """protects=criterion 12 of docs/specs/v3-insurance-required.md: the
    staff's list and one submission give both states of a requirement;
    fails_when=a vendor with no certificate, or with too low an amount, is
    given another standing in either;
    no_claim=one vendor, first with no certificate and then with one.
    """
    chosen = sent(world, sender)
    record_form(world.admin, sender.vendor.vendor_id)
    client = world.client("read_only")

    def states() -> list[str]:
        listed = client.get(STAFF, {"on": DAY}).json()["items"][0]
        read = client.get(f"{STAFF}/{chosen}", {"on": DAY}).json()
        set_company(world.company.id)
        return [body["vendor"]["standing"]["state"] for body in (listed, read)]

    assert states() == ["good"] * 2
    hold_to(world.admin)
    assert states() == ["insurance_missing"] * 2
    vendor_id = sender.vendor.vendor_id
    record_certificate(world.admin, vendor_id, cover_payload(total_cents=1))
    assert states() == ["insurance_below"] * 2
    record_certificate(world.admin, vendor_id, cover_payload())
    assert states() == ["good"] * 2


def test_the_list_is_in_the_order_they_were_sent(world: World, sender: Sender) -> None:
    """protects="Endpoints": oldest first under `waiting` and newest first
    otherwise, page by page, by the row's id;
    fails_when=the order differs, or a page leaves one out or repeats one;
    no_claim=rows written at one moment still have ids in their order.
    """
    ids = [str(sent(world, sender)) for _ in range(5)]
    client = world.client("manager")
    for query, expected in (
        ({"status": "waiting"}, ids),
        ({}, ids[::-1]),
    ):
        assert _ids(client, **query) == expected
        found: list[str] = []
        cursor: str | None = None
        for _ in range(3):
            page = client.get(
                STAFF,
                {**query, "limit": 2, **({"cursor": cursor} if cursor else {})},
            ).json()
            found += [row["id"] for row in page["items"]]
            cursor = page["next_cursor"]
        assert (found, cursor) == (expected, None)
    set_company(world.company.id)
    for each in ids[:2]:
        give_back(world, UUID(each))
    assert _ids(client, status="returned") == ids[:2][::-1]


@pytest.mark.parametrize(
    "query",
    [
        {"status": "sent"},
        {"status": ""},
        {"on": "20/03/2025"},
        {"cursor": "next"},
        {"limit": 0},
        {"limit": 201},
    ],
)
def test_a_query_that_cannot_be_used_is_refused(
    world: World, query: dict[str, Any]
) -> None:
    """protects="Endpoints": a parameter outside its values answers 422;
    fails_when=it is taken, or passed over;
    no_claim=the page sends nothing for an empty choice.
    """
    assert world.client("manager").get(STAFF, query).status_code == 422


def test_one_that_waits_opens_the_form(world: World, sender: Sender) -> None:
    """protects="The form that records the bill" and criterion 13: the
    reading holds what the form opens with, markup among it as text, the
    key and the account of the trade;
    fails_when=one of them is missing or differs, or an id that is not the
    company's opens one;
    no_claim=what the form does with them is its page's test's.
    """
    markup = "<script>alert(1)</script>"
    submission_id = sent(world, sender, description=markup)
    client = world.client("read_only")
    body = client.get(f"{STAFF}/{submission_id}", {"on": DAY}).json()
    assert body["vendor"]["standing"] is not None
    assert {
        name: body[name]
        for name in (
            "status",
            "description",
            "reason",
            "returned_by",
            "returned_on",
            "sent_again_as",
            "bill",
            "proposed_email_id",
            "bill_key",
            "suggested_account_code",
        )
    } == {
        "status": "waiting",
        "description": markup,
        "reason": None,
        "returned_by": None,
        "returned_on": None,
        "sent_again_as": None,
        "bill": None,
        "proposed_email_id": None,
        "bill_key": f"vendor-submission:bill:{submission_id}",
        "suggested_account_code": "6200",
    }
    response = client.get(f"{STAFF}/{uuid4()}")
    assert (response.status_code, response.json()) == (404, NOT_FOUND)


def test_each_trade_has_one_account() -> None:
    """protects="The form that records the bill": the account a vendor's
    trade suggests is the one expense account of that trade in every
    association's chart;
    fails_when=a trade has none, or the code is another role's;
    no_claim=a word that is no trade gives none.
    """
    trades = {
        account.role.removeprefix("expense_"): account.code
        for account in ACCOUNTS
        if account.role is not None and account.role.startswith("expense_")
    }
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'vendor'::regclass AND pg_get_constraintdef(oid) "
            "LIKE '%%plumbing%%'"
        )
        ((check,),) = cursor.fetchall()
    held = {trade for trade in trades if f"'{trade}'" in check}
    assert len(held) == 12 and check.count("::text") >= 12
    assert {trade: trade_account_code(trade) for trade in held} == {
        trade: trades[trade] for trade in held
    }
    assert trade_account_code("no such trade") is None


def test_a_returned_one_says_who_and_why(world: World, sender: Sender) -> None:
    """protects="What the staff's side says": the reason, the label of who
    returned it and the UTC day;
    fails_when=one is missing, or the label is worked out otherwise;
    no_claim=the vendor reads the reason alone, shown here too.
    """
    submission_id = sent(world, sender)
    give_back(world, submission_id)
    body = world.client("admin").get(f"{STAFF}/{submission_id}").json()
    assert (body["status"], body["reason"], body["returned_by"]) == (
        "returned",
        REASON,
        world.emails["manager"],
    )
    assert body["returned_on"] == read_today().iso
    (item,) = sender.client.get(SENT).json()["items"]
    assert (item["state"], item["reason"]) == ("returned", REASON)


def test_a_recorded_one_shows_its_bill(world: World, sender: Sender) -> None:
    """protects="What the staff see": the bill's own number, association,
    day and amount, the one under the key before one with the number;
    fails_when=a value is the submission's and not the bill's, or the
    other bill is shown;
    no_claim=the lines for what differs are the page's.
    """
    submission_id = sent(world, sender, invoice_number="AS-TYPED")
    outcome = record(world, submission_id, sender, "AS-RECORDED")
    assert outcome.result is not None
    payload = invoice_payload(
        sender.books, sender.vendor.vendor_id, invoice_number="AS-TYPED"
    )
    executed(RECORD, payload, world.admin)
    body = world.client("admin").get(f"{STAFF}/{submission_id}").json()
    assert body["status"] == "recorded"
    assert body["bill"] == {
        "id": outcome.result["bill_id"],
        "association_id": str(sender.books.association_id),
        "association_name": sender.association_name,
        "invoice_number": "AS-RECORDED",
        "invoice_date": "2025-03-10",
        "amount_cents": 12_500,
    }
    set_company(world.company.id)
    assert VendorBill.objects.filter(vendor_id=sender.vendor.vendor_id).count() == 3


def test_a_waiting_proposal_of_the_same_invoice_is_named(
    world: World, sender: Sender
) -> None:
    """protects=criterion 10: the email whose waiting proposal has the
    same vendor and number is named, and no other;
    fails_when=another vendor's, or a number that differs by a character,
    is named, or one that was decided still is;
    no_claim=the proposal's page names no submission, a known limit.
    """
    submission_id = sent(world, sender, invoice_number="P-1")
    client = world.client("manager")
    other = new_sender(world)

    def named() -> str | None:
        body = client.get(f"{STAFF}/{submission_id}").json()
        set_company(world.company.id)
        found: str | None = body["proposed_email_id"]
        return found

    def coded(vendor_id: UUID, number: str) -> tuple[str, str]:
        """An email the agent coded, whose proposal waits: both ids."""
        email = executed(
            "receive_invoice_email",
            {
                "source_key": f"named:{uuid4()}",
                "received_date": "2025-03-11",
                "from_address": "billing@example.com",
                "subject": f"Invoice {number}",
                "body": f"Invoice {number} for work done.",
            },
            world.admin,
        )["email_id"]
        proposed = run_command(
            RECORD,
            invoice_payload(sender.books, vendor_id, invoice_number=number),
            world.agent,
        )
        proposal_id = str(audit_entry_of(proposed).proposal_id)
        executed(
            "log_invoice_coding",
            {
                "email_id": email,
                "agent_id": str(world.company.agent_id),
                "outcome": "proposed",
                "disposition": "coded",
                "proposal_id": proposal_id,
                "model": "stand-in",
                "prompt_version": "stand-in",
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
            },
            system_actor(world.company.id),
        )
        return email, proposal_id

    coded(other.vendor.vendor_id, "P-1")
    coded(sender.vendor.vendor_id, "p-1")
    assert named() is None
    email_id, proposal_id = coded(sender.vendor.vendor_id, "P-1")
    assert named() == email_id
    executed("reject_proposal", {"proposal_id": proposal_id}, world.admin)
    assert named() is None


def test_another_companys_staff_read_none(
    world: World, sender: Sender, two_companies: TwoCompanies
) -> None:
    """protects=ledger rule 8: no query crosses management companies;
    fails_when=the other company's admin lists or opens one;
    no_claim=the fence itself is test_submission_tables.py's.
    """
    submission_id = sent(world, sender)
    client = ApiClient()
    client.login(two_companies.b.admin_email, PASSWORD)
    assert _ids(client) == []
    response = client.get(f"{STAFF}/{submission_id}")
    assert (response.status_code, response.json()) == (404, NOT_FOUND)


def test_the_lists_send_as_many_statements_for_fifty_as_for_two(
    world: World,
) -> None:
    """protects=criterion 14: the number of statements does not grow with
    the page, on either side;
    fails_when=a page of fifty, of several vendors, with bills and
    returns, sends more than a page of two;
    no_claim=nothing of how long one takes.
    """
    few, many = new_sender(world), new_sender(world)
    for sender, count in ((few, 2), (many, 55)):
        _many(world, sender, count)
        first = VendorSubmission.objects.filter(
            vendor_id=sender.vendor.vendor_id
        ).order_by("id")[0]
        give_back(world, first.id)
        recorded = sent(world, sender)
        record(world, recorded, sender, f"DONE-{count}")
    client = world.client("manager")
    counted = {}
    for limit in (2, 50):
        for query in ({}, {"status": "waiting"}):
            with CaptureQueriesContext(connection) as captured:
                body = client.get(STAFF, {"limit": limit, "on": DAY, **query}).json()
            assert len(body["items"]) == limit
            counted[limit, json.dumps(query)] = len(captured)
    assert counted[2, "{}"] == counted[50, "{}"]
    waiting = json.dumps({"status": "waiting"})
    assert counted[2, waiting] == counted[50, waiting]
    own = []
    for sender in (few, many):
        with CaptureQueriesContext(connection) as captured:
            body = sender.client.get(SENT).json()
        own.append((len(body["items"]) > 50, len(captured)))
    assert own == [(False, own[0][1]), (True, own[0][1])]
