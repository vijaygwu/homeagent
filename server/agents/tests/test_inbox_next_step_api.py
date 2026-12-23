"""What the inbox's readings send since its next step (I2-15 to I2-17 and
the reading's half of I2-41 of docs/specs/i2-a-next-step-in-the-inbox.md):
the list's possible duplicates and its two widened names, the four names an
opened email gains, and the choices of the form that records a bill by
hand, with each vendor's standing on a day handed in. Every test here is
rolled back.
"""

import datetime
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.execute import execute
from actions.models import CommandResult
from actions.tests.world import table_counts, table_rows
from agents.handling import bill_key
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import EmailHandling, InvoiceCoding
from agents.tests.support import DESCRIPTION, Inbox
from agents.tests.test_inbox_by_hand import (
    bill_payload,
    emails_in_seven_states,
    record_by_hand,
    record_under_key,
    set_email_aside,
)
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, staff_actor
from ledger.models import Account, VendorBill
from ledger.tests.books import new_association, new_books
from tenancy.context import set_company
from vendors import settings as vendor_settings
from vendors import standing
from vendors.standing import standing_facts, vendor_standing
from vendors.tests.support import ON, state_of, vendors_in_every_state

LIST = "/api/invoice-emails"
OPTIONS = "/api/bill-options"
RUNS = "/api/agent-runs"
STATES = (
    "new",
    "proposed",
    "needs_person",
    "approved",
    "rejected",
    "recorded_by_hand",
    "set_aside",
)
# The names of a bill as an opened email sends it.
BILL_NAMES = {
    "id",
    "association",
    "vendor",
    "account",
    "fund",
    "invoice_number",
    "invoice_date",
    "amount_cents",
    "description",
}
FOUR = ("association", "vendor", "amount_cents", "reason")


def listed(client: ApiClient, **query: Any) -> Any:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    return response.json()


def opened(client: ApiClient, email_id: UUID | str) -> Any:
    response = client.get(f"{LIST}/{email_id}")
    assert response.status_code == 200, response.content
    return response.json()


def _twin(inbox: Inbox, number: str, **parts: str) -> UUID:
    """A second email of the inbox's vendor that names `number`: a
    possible duplicate of the first, taken in after it."""
    return inbox.take_in(
        number=number,
        source_key=f"test:{number}:twin",
        subject=f"Invoice {number}, sent again",
        **parts,
    )


def _bill(bill_id: str | UUID) -> dict[str, Any]:
    """A bill as an opened email must send it, from the rows themselves."""
    bill = VendorBill.objects.select_related(
        "association", "vendor", "expense_account__fund"
    ).get(pk=bill_id)
    return {
        "id": str(bill.id),
        "association": {"id": str(bill.association_id), "name": bill.association.name},
        "vendor": {"id": str(bill.vendor_id), "name": bill.vendor.name},
        "account": {
            "code": bill.expense_account.code,
            "name": bill.expense_account.name,
        },
        "fund": {
            "code": bill.expense_account.fund.code,
            "name": bill.expense_account.fund.name,
        },
        "invoice_number": bill.invoice_number,
        "invoice_date": bill.invoice_date.isoformat(),
        "amount_cents": bill.amount_cents,
        "description": bill.description,
    }


# --- I2-15 ----------------------------------------------------------------------


@pytest.mark.django_db
def test_what_the_inboxs_readings_send(inbox: Inbox) -> None:
    """protects=I2-15 and look rule 13: a row of the inbox names its
    email's possible duplicates and, for an email a person recorded by
    hand, holds that bill's association, vendor and amount; an opened
    email holds its key, what a person did with it, the bill that it does
    not name yet, and each possible duplicate with the bill it led to;
    fails_when=a row's `possible_duplicates` are not the others the rule
    gives, oldest first, each with the status the list gives that email;
    a row holds `duplicate_details` or an opened email
    `possible_duplicates`; the row of an email recorded by hand lacks its
    bill's association, vendor or amount, or holds a reason; the row of an
    email that was set aside holds anything but four nulls; another row
    holds anything but what it held; an opened email lacks `bill_key`, or
    its `handling` does not hold the kind, the reason and the note, the
    person's email, the time and the bill; `unlinked_bill` is not the bill
    under the key for an email with no handling and for one set aside
    while a bill stood there, or is not null otherwise; a possible
    duplicate's bill is not its handling's, or for an approved email not
    the bill the approval's own result names; or a bill is sent with other
    names or values than its rows hold;
    no_claim=an email in each of the seven states, each with a second
    email of its sender and number; the stand-in codes; the bills are of
    one vendor, which so has several.
    """
    world = inbox.world
    manager = world.actors["manager"]
    manager_email = world.emails["manager"]
    emails = emails_in_seven_states(inbox)
    numbers = {
        "new": "GW-N",
        "proposed": "GW-P",
        "needs_person": "GW-H",
        "approved": "GW-A",
        "rejected": "GW-R",
        "recorded_by_hand": "GW-B",
        "set_aside": "GW-S",
    }
    assert set(numbers) == set(STATES) == set(emails)
    twins = {state: _twin(inbox, number) for state, number in numbers.items()}
    # One that needs a person, by its coding, and was then set aside with
    # a few words; and a bill recorded under its key afterwards, around
    # the page: set aside while a bill stood there.
    handed = inbox.take_in(number="GW-HS", bill_to="Property Manager")
    code_emails(inbox.company_id, [handed], StandInInvoiceModel())
    set_email_aside(handed, manager, "other", "Sent to us twice <b>")
    late_bill = record_under_key(handed, bill_payload(inbox, "GW-HS"), manager)
    assert late_bill.outcome == "executed" and late_bill.result is not None
    # A new email with a bill under its key that it does not name yet.
    unnamed = inbox.take_in(number="GW-UN")
    unnamed_bill = record_under_key(unnamed, bill_payload(inbox, "GW-UN"), manager)
    assert unnamed_bill.outcome == "executed" and unnamed_bill.result is not None
    # The bill the approval's own result names.
    approval = AuditEntry.objects.get(
        command_name="approve_proposal",
        proposal_id=InvoiceCoding.objects.get(email_id=emails["approved"]).proposal_id,
    )
    stored = CommandResult.objects.get(audit_id=approval.id).result
    assert stored is not None
    approved_bill = stored["result"]["bill_id"]
    by_hand_bill = EmailHandling.objects.get(
        email_id=emails["recorded_by_hand"]
    ).bill_id
    assert by_hand_bill is not None
    assert VendorBill.objects.filter(vendor_id=inbox.vendor_id).count() >= 4

    client = world.client("read_only")
    rows = {item["id"]: item for item in listed(client, limit=200)["items"]}
    assert len(rows) == 7 + 7 + 2 + 2

    # The names of a row, and no `duplicate_details`.
    for item in rows.values():
        assert set(item) == {
            "id",
            "received_date",
            "from_address",
            "subject",
            "status",
            *FOUR,
            "possible_duplicates",
            "to_check",
        }
    # Each of the seven names its twin, which is new, and each twin names
    # the first with the status the list gives it.
    for state in STATES:
        first, twin = rows[str(emails[state])], rows[str(twins[state])]
        assert first["status"] == state
        assert first["possible_duplicates"] == [
            {
                "id": str(twins[state]),
                "received_date": "2025-03-10",
                "subject": f"Invoice {numbers[state]}, sent again",
                "status": "new",
            }
        ], state
        assert twin["possible_duplicates"] == [
            {
                "id": str(emails[state]),
                "received_date": "2025-03-10",
                "subject": f"Invoice {numbers[state]}",
                "status": state,
            }
        ], state
    for alone in (handed, unnamed, world.company.email_id):
        assert rows[str(alone)]["possible_duplicates"] == []

    def four(email_id: UUID) -> dict[str, Any]:
        return {name: rows[str(email_id)][name] for name in FOUR}

    nothing = dict.fromkeys(FOUR)
    association = {"id": str(inbox.association_id), "name": "Alder Association 1"}
    vendor = {"id": str(inbox.vendor_id), "name": "Greenway Lawn Care"}
    # Recorded by hand: the bill's association, vendor and amount, which
    # is 430.00, and no reason.
    assert four(emails["recorded_by_hand"]) == {
        "association": association,
        "vendor": vendor,
        "amount_cents": 43_000,
        "reason": None,
    }
    # Set aside: four nulls, though the coding of the second has a reason.
    assert four(emails["set_aside"]) == nothing
    assert four(handed) == nothing
    assert opened(client, handed)["coding"]["reason"] == (
        "no association has the name on the Bill to line"
    )
    # Every other row holds what it held: what the agent found, or why it
    # stopped.
    found = {
        "association": association,
        "vendor": vendor,
        "amount_cents": 125_000,
        "reason": None,
    }
    for state in ("proposed", "approved", "rejected"):
        assert four(emails[state]) == found, state
    assert four(emails["needs_person"]) == {
        **nothing,
        "reason": "no association has the name on the Bill to line",
    }
    assert four(emails["new"]) == nothing
    # A bill under the key names nothing in a row until the email names
    # it.
    assert four(unnamed) == nothing

    # --- One email ---
    details = {state: opened(client, emails[state]) for state in STATES}
    for state, shown in details.items():
        assert set(shown) == {
            "id",
            "received_date",
            "from_address",
            "subject",
            "body",
            "status",
            "coding",
            "bill_key",
            "handling",
            "unlinked_bill",
            "duplicate_details",
            "to_check",
            "check_state",
            "check",
            "mistake",
            "can_report_mistake",
            "books_differ",
        }, state
        assert shown["status"] == state
        assert shown["bill_key"] == f"invoice-inbox:bill:{emails[state]}"
        # The same emails as the row's, in its order, each with its bill.
        assert [detail["email"] for detail in shown["duplicate_details"]] == rows[
            str(emails[state])
        ]["possible_duplicates"]
        assert [detail["bill"] for detail in shown["duplicate_details"]] == [None]
        assert shown["unlinked_bill"] is None
        if state not in ("recorded_by_hand", "set_aside"):
            assert shown["handling"] is None, state

    by_hand = EmailHandling.objects.get(email_id=emails["recorded_by_hand"])
    assert details["recorded_by_hand"]["handling"] == {
        "kind": "recorded_by_hand",
        "reason": None,
        "note": None,
        "by": manager_email,
        "at": iso_utc(by_hand.created_at),
        "bill": _bill(by_hand_bill),
    }
    assert set(details["recorded_by_hand"]["handling"]["bill"]) == BILL_NAMES
    # Written out: the bill the helper recorded.
    assert details["recorded_by_hand"]["handling"]["bill"] == {
        "id": str(by_hand_bill),
        "association": association,
        "vendor": vendor,
        "account": {"code": "6100", "name": "Landscaping"},
        "fund": {"code": "operating", "name": "Operating fund"},
        "invoice_number": "GW-B",
        "invoice_date": "2025-03-10",
        "amount_cents": 43_000,
        "description": "Mowing, recorded by hand",
    }
    aside = EmailHandling.objects.get(email_id=emails["set_aside"])
    assert details["set_aside"]["handling"] == {
        "kind": "set_aside",
        "reason": "not_invoice",
        "note": None,
        "by": manager_email,
        "at": iso_utc(aside.created_at),
        "bill": None,
    }
    # The note of `other`, character for character, and the bill that was
    # recorded while the email was set aside.
    shown = opened(client, handed)
    assert (
        shown["status"],
        shown["handling"]["reason"],
        shown["handling"]["note"],
    ) == (
        "set_aside",
        "other",
        "Sent to us twice <b>",
    )
    assert shown["handling"]["bill"] is None
    assert shown["unlinked_bill"] == _bill(late_bill.result["bill_id"])
    # A new email with a bill under its key and no handling.
    shown = opened(client, unnamed)
    assert (shown["status"], shown["handling"]) == ("new", None)
    assert shown["unlinked_bill"] == _bill(unnamed_bill.result["bill_id"])
    assert shown["unlinked_bill"]["description"] == DESCRIPTION

    # The bill each twin's possible duplicate led to: the handling's for
    # the one recorded by hand, the approval's own for the approved one,
    # and none for the five others.
    led_to = {
        state: opened(client, twins[state])["duplicate_details"] for state in STATES
    }
    for state, (detail,) in led_to.items():
        assert detail["email"]["id"] == str(emails[state])
        assert detail["email"]["status"] == state
    assert led_to["recorded_by_hand"][0]["bill"] == _bill(by_hand_bill)
    assert led_to["approved"][0]["bill"] == _bill(approved_bill)
    assert led_to["approved"][0]["bill"]["invoice_number"] == "GW-A"
    for state in ("new", "proposed", "needs_person", "rejected", "set_aside"):
        assert led_to[state][0]["bill"] is None, state


@pytest.mark.django_db
def test_who_may_read_the_inbox_and_whose(
    inbox: Inbox, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=I2-15 and work rule 7: both readings of the inbox need a
    session and no role, and show and name nothing of another company;
    fails_when=either reading answers anything but 401 with no session or
    anything but 200 to one of the four roles; a row or an opened email of
    company A names an email or a bill of company B, also where B holds
    an email of the same sender and number and a bill under its key; or
    B's email is opened from A;
    no_claim=the two companies of the fixture; company B's email is taken
    in and its bill recorded here.
    """
    world = inbox.world
    emails = emails_in_seven_states(inbox)
    twin = _twin(inbox, "GW-B")
    assert api_client.get(LIST).status_code == 401
    assert api_client.get(f"{LIST}/{emails['new']}").status_code == 401
    for role in ("admin", "manager", "accountant", "read_only"):
        client = world.client(role)
        assert len(listed(client)["items"]) == 10, role
        for email_id in emails.values():
            assert client.get(f"{LIST}/{email_id}").status_code == 200, role

    # Company B: an email of the same sender and number as A's, with a
    # bill recorded under its key.
    a, b = two_companies.a, two_companies.b
    set_company(b.id)
    their_admin = staff_actor(b.admin_id)
    theirs = UUID(
        executed(
            "receive_invoice_email",
            {**inbox.email(number="GW-B"), "source_key": "theirs:1"},
            their_admin,
        )["email_id"]
    )
    their_bill = execute(
        "record_vendor_invoice",
        {
            "association_id": str(b.association_ids[0]),
            "vendor_id": str(b.vendor_id),
            "invoice_number": "GW-B",
            "invoice_date": "2025-03-10",
            "amount_cents": 43_000,
            "expense_account_id": str(
                Account.objects.values_list("id", flat=True).get(
                    association_id=b.association_ids[0], role="expense_landscaping"
                )
            ),
            "description": "Mowing, recorded by hand",
        },
        bill_key(theirs),
        their_admin,
    )
    assert their_bill.outcome == "executed" and their_bill.result is not None
    set_company(a.id)
    client = world.client("read_only")
    mine = {item["id"]: item for item in listed(client)["items"]}
    assert str(theirs) not in mine
    assert their_bill.result["bill_id"] not in str(mine)
    assert their_bill.result["bill_id"] not in str(opened(client, twin))
    assert mine[str(twin)]["possible_duplicates"] == [
        {
            "id": str(emails["recorded_by_hand"]),
            "received_date": "2025-03-10",
            "subject": "Invoice GW-B",
            "status": "recorded_by_hand",
        }
    ]
    assert [
        detail["email"]["id"] for detail in opened(client, twin)["duplicate_details"]
    ] == [str(emails["recorded_by_hand"])]
    assert client.get(f"{LIST}/{theirs}").status_code == 404
    other = ApiClient()
    assert other.login(b.admin_email).status_code == 200
    shown = opened(other, theirs)
    assert shown["duplicate_details"] == []
    assert shown["unlinked_bill"]["id"] == their_bill.result["bill_id"]
    assert {item["id"] for item in listed(other)["items"]} == {
        str(theirs),
        str(b.email_id),
        str(b.set_aside_email_id),
    }


@pytest.mark.django_db
def test_the_list_asks_as_often_for_fifty_as_for_two(inbox: Inbox) -> None:
    """protects=I2-15 and work rule 6: the list with its marks and its
    bills asks the database the same number of times for a page of two as
    for a page of fifty;
    fails_when=a page of fifty runs a statement more than a page of two,
    as one statement for each email to find its possible duplicates, its
    handling or its bill; the associations or the vendors are read more
    than once for a page, as when the bills' vendors are read with a
    statement of their own; or the two pages do not each hold a pair, a
    proposed email and one recorded by hand;
    no_claim=twenty-five pairs of emails of one sender, the older of each
    coded by the stand-in and the newer recorded by hand for a second
    vendor; the two counts are made inside this test and compared with
    each other.
    """
    world = inbox.world
    manager = world.actors["manager"]
    other_vendor = executed(
        "create_vendor",
        {"name": "Hillside Paving", "trade": "landscaping"},
        inbox.admin,
    )["vendor_id"]
    coded = []
    for number in range(25):
        coded.append(inbox.take_in(number=f"GW-L{number}"))
        newer = _twin(inbox, f"GW-L{number}")
        record_by_hand(
            inbox,
            newer,
            manager,
            f"GW-L{number}",
            vendor_id=other_vendor,
            amount_cents=10_000 + number,
        )
    code_emails(inbox.company_id, coded, StandInInvoiceModel())
    client = world.client("accountant")

    def asked(limit: int) -> list[str]:
        """The statements one page of that size runs."""
        with CaptureQueriesContext(connection) as captured:
            page = listed(client, limit=limit)["items"]
        assert len(page) == limit
        # The page holds a pair, a proposed email and one recorded by
        # hand, with its bill's vendor and amount.
        assert {item["status"] for item in page} == {"proposed", "recorded_by_hand"}
        assert all(len(item["possible_duplicates"]) == 1 for item in page)
        assert {item["vendor"]["name"] for item in page} == {
            "Greenway Lawn Care",
            "Hillside Paving",
        }
        return [entry["sql"] for entry in captured.captured_queries]

    of_two, of_fifty = asked(2), asked(50)

    assert len(of_two) == len(of_fifty)
    for statements in (of_two, of_fifty):
        for table in ('"association"', '"vendor"'):
            assert len([sql for sql in statements if table in sql]) == 1, table
        # Each of the tables the marks and the handlings are read from,
        # once.
        for table in ('"different_invoices"', '"email_handling"', '"vendor_bill"'):
            assert len([sql for sql in statements if f"FROM {table}" in sql]) == 1, (
                table
            )
    page = listed(client, limit=50)["items"]
    assert sorted(
        item["amount_cents"] for item in page if item["status"] == "recorded_by_hand"
    ) == [10_000 + number for number in range(25)]


# --- I2-16 ----------------------------------------------------------------------


def options(client: ApiClient, **query: Any) -> Any:
    response = client.get(OPTIONS, query)
    assert response.status_code == 200, response.content
    return response.json()


@pytest.mark.django_db
def test_the_forms_choices(
    inbox: Inbox, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=I2-16: the form that records a bill by hand offers what
    the ledger's command can take: an association that has a ledger, an
    expense account of one of its funds, and an active vendor;
    fails_when=the answer holds an association with no ledger, an account
    that is no expense account, an inactive vendor, or anything of another
    company; the associations or the vendors are not in the order of
    their names, the funds or a fund's accounts not in the order of their
    codes; the reading answers anything but 401 with no session or
    anything but 200 to one of the four roles; or it asks the database
    more often for thirty associations and thirty vendors than for three
    of each, with a day or without one;
    no_claim=associations made by commands, each with the chart of
    twenty-six accounts; names are unique in a company, so the order by
    id after the name is never asked for; the counts are made inside this
    test and compared with each other.
    """
    world = inbox.world
    admin = world.admin
    assert api_client.get(OPTIONS).status_code == 401
    dormant = executed(
        "create_vendor", {"name": "Dormant Paving", "trade": "landscaping"}, admin
    )["vendor_id"]
    executed("update_vendor", {"vendor_id": dormant, "is_active": False}, admin)
    books = new_books(admin)

    for role in ("admin", "manager", "accountant", "read_only"):
        assert world.client(role).get(OPTIONS).status_code == 200, role
    client = world.client("read_only")
    answer = options(client)

    assert set(answer) == {"associations", "vendors", "default_terms_days"}
    # The days a bill is due after its invoice day when nobody gave it a
    # due day: the setting, which the form writes into its line
    # (docs/specs/w1-when-it-is-due.md).
    assert answer["default_terms_days"] == 30
    # The associations that have a ledger, by name: the fixture's two and
    # the one made here. The inbox's bare association has none.
    names = [association["name"] for association in answer["associations"]]
    assert names == sorted(names)
    assert {association["id"] for association in answer["associations"]} == {
        str(world.company.association_ids[0]),
        str(world.company.association_ids[1]),
        str(books.association_id),
    }
    assert str(inbox.bare_association_id) not in str(answer)
    for association in answer["associations"]:
        assert set(association) == {"id", "name", "funds"}
        # Its two funds in the order of their codes, each with its expense
        # accounts in the order of their codes, and no other account.
        assert [fund["code"] for fund in association["funds"]] == [
            "operating",
            "reserve",
        ]
        assert [fund["name"] for fund in association["funds"]] == [
            "Operating fund",
            "Reserve fund",
        ]
        operating, reserve = (fund["accounts"] for fund in association["funds"])
        assert [(account["code"], account["name"]) for account in operating] == [
            ("6100", "Landscaping"),
            ("6110", "Pool"),
            ("6120", "Janitorial"),
            ("6130", "Pest control"),
            ("6200", "Plumbing"),
            ("6210", "Electrical"),
            ("6220", "Heating and cooling"),
            ("6230", "General repairs"),
            ("6240", "Tree service"),
            ("6300", "Bank fees"),
        ]
        assert [(account["code"], account["name"]) for account in reserve] == [
            ("7100", "Roofing"),
            ("7200", "Painting"),
            ("7300", "Paving"),
        ]
        for account in (*operating, *reserve):
            assert set(account) == {"id", "code", "name"}
    # The ids are the accounts' own.
    first = next(
        association
        for association in answer["associations"]
        if association["id"] == str(inbox.association_id)
    )
    assert first["funds"][0]["accounts"][0]["id"] == str(
        inbox.account_id("expense_landscaping")
    )
    assert first["funds"][1]["accounts"][0]["id"] == str(
        inbox.account_id("expense_roofing")
    )
    # The active vendors by name, with no standing where no day is asked.
    assert answer["vendors"] == [
        {
            "id": str(world.company.vendor_id),
            "name": "Alder Landscaping",
            "standing": None,
        },
        {"id": str(inbox.vendor_id), "name": "Greenway Lawn Care", "standing": None},
    ]
    assert dormant not in str(answer)

    # Nothing of another company.
    b = two_companies.b
    for theirs in (b.association_ids[0], b.association_ids[1], b.vendor_id):
        assert str(theirs) not in str(answer)
    assert "Birch" not in str(answer)

    # Three associations and three vendors, and then thirty of each.
    executed("create_vendor", {"name": "Options Plumbing", "trade": "plumbing"}, admin)

    def asked(**query: Any) -> int:
        with CaptureQueriesContext(connection) as captured:
            body = options(client, **query)
        assert len(body["associations"]) == len(body["vendors"])
        return len(captured.captured_queries)

    assert len(options(client)["associations"]) == 3
    of_three = asked(), asked(on="2026-12-15")
    for number in range(27):
        new_books(admin)
        executed(
            "create_vendor",
            {"name": f"Options Vendor {number:02d}", "trade": "plumbing"},
            admin,
        )
    assert len(options(client)["vendors"]) == 30
    of_thirty = asked(), asked(on="2026-12-15")
    assert of_three == of_thirty
    # One statement more with a day than without.
    assert of_three[1] == of_three[0] + 1
    names = [vendor["name"] for vendor in options(client)["vendors"]]
    assert names == sorted(names)
    # One more association with no ledger is not among them.
    new_association(admin)
    assert len(options(client)["associations"]) == 30


# --- I2-41, the reading's half ---------------------------------------------------


@pytest.mark.django_db
def test_a_vendors_standing_in_the_forms_choices(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=I2-41 and vendor record rules 4 and 5: the form's choices
    tell each vendor's standing by the one rule, on the day the request
    hands in, and read no date of today;
    fails_when=a vendor's `standing` is not the state `vendor_standing`
    gives its facts on the day asked, with the days that count as soon; a
    day later the states are not that day's; a standing is sent without
    `on`; a text that is no day is taken; or the reading does not follow
    `vendor_standing` when that function is replaced, as when it works a
    standing out by a rule of its own or tells it against the server's
    date;
    no_claim=vendors made by commands, one in each of the eight states on
    the fixed day 2026-12-15, as vendors/tests/support.py makes them, and
    the fixture's two; no test here reads a clock.
    """
    world = inbox.world
    client = world.client("read_only")
    vendors = vendors_in_every_state(world.admin)
    by_id = {str(vendor_id): label for label, vendor_id in vendors.items()}
    facts = standing_facts(vendors.values())
    assert {state_of(label) for label in vendors} == set(standing.STANDINGS)

    def standings(**query: Any) -> dict[str, Any]:
        return {
            by_id[vendor["id"]]: vendor["standing"]
            for vendor in options(client, **query)["vendors"]
            if vendor["id"] in by_id
        }

    on_the_day = standings(on=ON.isoformat())
    assert set(on_the_day) == set(vendors)
    for label, vendor_id in vendors.items():
        assert on_the_day[label] == {
            "state": vendor_standing(facts[vendor_id], ON),
            "soon_days": vendor_settings.SOON_DAYS,
        }, label
        assert on_the_day[label]["state"] == state_of(label)
    assert vendor_settings.SOON_DAYS == 30
    # The fixture's own vendor, whose cover ended on 2025-12-31, and the
    # inbox's, which has nothing on file.
    others = {
        vendor["name"]: vendor["standing"]
        for vendor in options(client, on=ON.isoformat())["vendors"]
    }
    assert others["Alder Landscaping"] == {
        "state": "insurance_expired",
        "soon_days": 30,
    }
    assert others["Greenway Lawn Care"] == {"state": "no_tax_form", "soon_days": 30}

    # A day later: the states of that day. The license that ended on the
    # day itself has expired.
    next_day = ON + datetime.timedelta(days=1)
    a_day_later = standings(on=next_day.isoformat())
    for label, vendor_id in vendors.items():
        assert a_day_later[label]["state"] == vendor_standing(
            facts[vendor_id], next_day
        ), label
    assert on_the_day["license_expiring"]["state"] == "license_expiring"
    assert a_day_later["license_expiring"]["state"] == "license_expired"
    # A day long before any record ends: the same vendors read otherwise,
    # so nothing is told against a date of today.
    long_before = standings(on="2024-06-01")
    assert long_before["insurance_expired"]["state"] == "good"

    # Without a day every standing is null.
    assert set(standings().values()) == {None}
    # A text that is no day.
    for text in ("yesterday", "2025-02-30", "12/15/2026", ""):
        assert client.get(OPTIONS, {"on": text}).status_code == 422, text

    # The reading follows the one rule.
    monkeypatch.setattr(
        standing, "vendor_standing", lambda facts, on: "license_expired"
    )
    assert {
        vendor["standing"]["state"]
        for vendor in options(client, on=ON.isoformat())["vendors"]
    } == {"license_expired"}


# --- I2-17 ----------------------------------------------------------------------


@pytest.mark.django_db
def test_the_readings_read(inbox: Inbox) -> None:
    """protects=I2-17 and work rule 1: the list, the reading of one email,
    the form's choices and the two readings of the runs write nothing and
    take no lock;
    fails_when=one of them runs a statement that changes a row other than
    the session's, takes a lock, or leaves a fenced table or the audit
    entries otherwise than they were;
    no_claim=emails in every state, with a pair and a bill under a key;
    the statements are read as text.
    """
    world = inbox.world
    manager = world.actors["manager"]
    emails = emails_in_seven_states(inbox)
    twin = _twin(inbox, "GW-B")
    unnamed = inbox.take_in(number="GW-UN")
    assert (
        record_under_key(unnamed, bill_payload(inbox, "GW-UN"), manager).outcome
        == "executed"
    )
    needs = inbox.take_in(number="GW-HS", bill_to="Property Manager")
    code_emails(inbox.company_id, [needs], StandInInvoiceModel())
    set_email_aside(needs, manager, "duplicate")
    client = world.client("accountant")
    runs = client.get(RUNS).json()["items"]
    assert {run["outcome"] for run in runs if run["kind"] == "invoice_coding"} >= {
        "set_aside",
        "needs_person",
        "proposed",
        "approved",
        "rejected",
    }
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    with CaptureQueriesContext(connection) as captured:
        for status in (None, "waiting", *STATES):
            listed(client, **({} if status is None else {"status": status}))
        for email_id in (*emails.values(), twin, unnamed, needs):
            opened(client, email_id)
        options(client)
        options(client, on="2026-12-15")
        assert client.get(RUNS).status_code == 200
        for run in runs:
            assert client.get(f"{RUNS}/{run['id']}").status_code == 200
    statements = [entry["sql"] for entry in captured.captured_queries]

    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    assert not any("LOCK TABLE" in sql.upper() for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
