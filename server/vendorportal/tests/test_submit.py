"""Sending an invoice (criteria 2 to 5, 7 and 16 of
docs/specs/m3-6-a-vendor-sends-an-invoice.md): what the vendor's endpoint
and the command behind it carry out and refuse. Every test is rolled back;
two presses at once are test_submission_commit.py's.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import World, audit_entry_of, post_command, table_counts
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, TwoCompanies, executed, run_command
from ledger.tests.actors import system_actor
from ledger.tests.books import new_books
from ledger.tests.documents import invoice_payload
from portal.tests.support import read_today
from portal.tests.support import signed_in as owner_signed_in
from tenancy.context import set_company
from tenancy.models import Association
from vendorportal.models import (
    MAX_NUMBER_LENGTH,
    SUBMISSIONS_A_DAY,
    VendorSubmission,
)
from vendorportal.tests.submission_support import (
    FORM,
    RECORD,
    SENT,
    STAFF,
    SUBMIT,
    TYPED,
    Sender,
    ended,
    fields,
    give_back,
    new_sender,
    post_invoice,
    record,
    sent,
)
from vendorportal.tests.support import (
    UNAUTHORIZED,
    change_vendor,
    new_vendor,
    set_access,
    signed_up,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def sender(world: World) -> Sender:
    return new_sender(world)


def _payload(sender: Sender, **changes: Any) -> dict[str, Any]:
    return {"login_id": str(sender.login_id), **fields(sender, **changes)}


def _refused(world: World, sender: Sender, **changes: Any) -> str:
    """Send an invoice that must be refused, which stores nothing: the
    code."""
    before = VendorSubmission.objects.count()
    response = post_invoice(world, sender, **changes)
    assert response.status_code == 409, response.content
    assert VendorSubmission.objects.count() == before
    body = response.json()
    assert set(body) == {"error"}
    return str(body["error"])


def _tomorrow(days: int) -> str:
    return (read_today().date + datetime.timedelta(days=days)).isoformat()


def test_a_vendor_sends_an_invoice(world: World, sender: Sender) -> None:
    """protects="The commands" and criterion 7: what the vendor typed is
    stored, with its ends trimmed, for its own login and vendor, and the
    books are as they were;
    fails_when=a value is stored otherwise, the answer differs from the
    list's item, or a row of the ledger is added;
    no_claim=the text of the page is its own test's.
    """
    before = table_counts()
    response = post_invoice(
        world, sender, invoice_number="  INV 7 ", description=" <b>A valve</b> "
    )
    assert response.status_code == 200, response.content
    item = {
        "association_name": sender.association_name,
        "invoice_number": "INV 7",
        "invoice_date": "2025-03-10",
        "amount_cents": 12_500,
        "description": "<b>A valve</b>",
        "state": "sent",
        "reason": None,
    }
    assert response.json() == item
    assert "no-store" in response["Cache-Control"]
    listed = sender.client.get(SENT)
    assert listed.json() == {"items": [item], "more": False}
    assert "no-store" in listed["Cache-Control"]
    set_company(world.company.id)
    row = VendorSubmission.objects.get()
    assert (row.login_id, row.vendor_id, row.association_id) == (
        sender.login_id,
        sender.vendor.vendor_id,
        sender.books.association_id,
    )
    assert (row.other_association, row.sent_on) == (None, read_today().date)
    after = table_counts()
    changed = {name for name in after if after[name] != before[name]}
    assert changed == {"vendor_submission", "audit_entry", "command_result"}
    entry = AuditEntry.objects.filter(command_name=SUBMIT).get()
    assert (entry.actor_type, entry.association_id) == ("system", None)


def test_a_typed_association_is_kept_as_typed(world: World, sender: Sender) -> None:
    """protects=decision 4: a name the vendor typed is a text, and is
    matched to no association by code, not even one of that very name;
    fails_when=the row names an association, or the text differs;
    no_claim=the staff match it by hand.
    """
    for name in (TYPED, sender.association_name):
        submission_id = sent(
            world, sender, association_name=None, other_association=name
        )
        row = VendorSubmission.objects.get(pk=submission_id)
        assert (row.association_id, row.other_association) == (None, name)


def test_the_form_offers_the_associations_it_has_a_bill_of(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 3 and vendor portal rule: the form's list holds
    the associations the vendor has a bill of, by name, and no other;
    fails_when=another is listed, one is missing or listed twice, or an
    id is sent;
    no_claim=the names of the other company are fenced by the database.
    """
    fresh = signed_up(world, new_vendor(world))
    assert fresh.get(FORM).json() == {"can_send": True, "associations": []}
    set_company(world.company.id)
    sender = new_sender(world)
    second = new_books(world.admin)
    for _ in range(2):
        executed(RECORD, invoice_payload(second, sender.vendor.vendor_id), world.admin)
    names = sorted(
        Association.objects.filter(
            pk__in=[sender.books.association_id, second.association_id]
        ).values_list("name", flat=True)
    )
    response = sender.client.get(FORM)
    assert response.json() == {"can_send": True, "associations": names}
    assert "no-store" in response["Cache-Control"]


def test_a_name_outside_the_list_is_refused_alike(world: World, sender: Sender) -> None:
    """protects=criterion 3: a vendor is never told whether another
    association exists;
    fails_when=the answer for one the company has differs in any byte from
    the answer for one it has not;
    no_claim=how long each takes.
    """
    other = Association.objects.exclude(pk=sender.books.association_id).first()
    assert other is not None
    answers = {
        post_invoice(world, sender, association_name=name).content
        for name in (other.name, "No Such Association", sender.association_name.upper())
    }
    assert answers == {b'{"error": "not_your_association"}'}


# --- The seven refusals, one test each, and their order -----------------------------


def test_a_login_that_was_shut_sends_nothing(world: World, sender: Sender) -> None:
    """protects=criterion 4, `login_disabled`: a login a person turned off
    sends nothing, by its session or by the command;
    fails_when=the session still opens the endpoint, or the command is
    carried out;
    no_claim=the command is reached only where the login is shut between
    the session's check and the lock.
    """
    set_access(world.admin, sender.vendor.vendor_id, False)
    assert post_invoice(world, sender).status_code == 401
    outcome = run_command(SUBMIT, _payload(sender), system_actor(world.company.id))
    assert ended(outcome) == ("rejected_invalid", "login_disabled")


def test_an_inactive_vendor_reads_and_sends_nothing(
    world: World, sender: Sender
) -> None:
    """protects=criteria 4 and 16, `vendor_inactive`: a vendor marked
    inactive reads its invoices and its list as before, is offered no form
    and is refused;
    fails_when=a reading changes but for `can_send`, or it sends one;
    no_claim=the page's words are its own test's.
    """
    sent(world, sender)
    paths = (SENT, "/api/vendor-portal/invoices")
    before = [sender.client.get(path).json() for path in paths]
    set_company(world.company.id)
    change_vendor(world.admin, sender.vendor.vendor_id, is_active=False)
    assert [sender.client.get(path).json() for path in paths] == before
    assert sender.client.get(FORM).json() == {
        "can_send": False,
        "associations": [sender.association_name],
    }
    set_company(world.company.id)
    assert _refused(world, sender) == "vendor_inactive"


def test_a_day_after_tomorrow_is_refused(world: World, sender: Sender) -> None:
    """protects=criterion 4, `date_in_the_future`: tomorrow by the
    database's date is taken and the day after is not;
    fails_when=either ends otherwise;
    no_claim=a test that runs over midnight in UTC could read the day
    before: the date is read just before it is used.
    """
    assert post_invoice(world, sender, invoice_date=_tomorrow(1)).status_code == 200
    assert _refused(world, sender, invoice_date=_tomorrow(2)) == "date_in_the_future"


def test_an_association_it_has_no_bill_of_is_refused(
    world: World, sender: Sender
) -> None:
    """protects=criterion 4, `not_your_association`: a bill of another
    vendor there opens nothing to this one;
    fails_when=it is sent;
    no_claim=that the answers are alike is an earlier test's.
    """
    other = new_sender(world)
    code = _refused(world, sender, association_name=other.association_name)
    assert code == "not_your_association"


def test_a_number_on_a_bill_of_its_own_is_refused(world: World, sender: Sender) -> None:
    """protects=criterion 4, `already_on_record`: judged by the vendor's
    own bills, character for character;
    fails_when=its own number is taken, or another vendor's number or one
    that differs by a letter's case is refused;
    no_claim=numbers a person would call the same are two.
    """
    other = new_sender(world)
    assert (
        _refused(world, sender, invoice_number=sender.billed_number)
        == "already_on_record"
    )
    for number in (other.billed_number, sender.billed_number.lower()):
        assert post_invoice(world, sender, invoice_number=number).status_code == 200


def test_a_number_that_waits_is_refused(world: World, sender: Sender) -> None:
    """protects=criterion 4, `already_sent`: one of a number waits at a
    time, and one that was returned blocks nothing;
    fails_when=a second is sent while one waits, or refused after a
    return, or another vendor's waiting one blocks it;
    no_claim=two at once are test_submission_commit.py's.
    """
    other = new_sender(world)
    first = sent(world, sender, invoice_number="N-1")
    assert _refused(world, sender, invoice_number="N-1") == "already_sent"
    assert post_invoice(world, other, invoice_number="N-1").status_code == 200
    assert ended(give_back(world, first)) == ("executed", None)
    assert post_invoice(world, sender, invoice_number="N-1").status_code == 200


def test_the_twenty_first_of_a_day_is_refused(world: World, sender: Sender) -> None:
    """protects=criterion 4 and decision 8, `too_many_today`: twenty a
    login a day, whatever became of them;
    fails_when=the twentieth is refused, the twenty-first is sent, or
    those of another day or another login count;
    no_claim=the day is the database's, in UTC.
    """
    yesterday = read_today().date - datetime.timedelta(days=1)

    def write(count: int, day: datetime.date) -> None:
        for number in range(count):
            VendorSubmission.objects.create(
                company_id=world.company.id,
                login_id=sender.login_id,
                vendor_id=sender.vendor.vendor_id,
                other_association=TYPED,
                invoice_number=f"{day}-{number}",
                invoice_date=day,
                amount_cents=100,
                description="Made-up work",
                sent_on=day,
            )

    write(SUBMISSIONS_A_DAY, yesterday)
    write(SUBMISSIONS_A_DAY - 1, read_today().date)
    give_back(world, VendorSubmission.objects.latest("id").id)
    assert post_invoice(world, sender).status_code == 200
    assert _refused(world, sender) == "too_many_today"
    assert post_invoice(world, new_sender(world)).status_code == 200


def test_the_refusals_stand_in_their_order(world: World, sender: Sender) -> None:
    """protects=criterion 4: where several hold, the first of the table is
    given;
    fails_when=a later one is given while an earlier one holds;
    no_claim=each is put right in turn, from the first to the last.
    """
    today = read_today().date
    # On a bill, and waiting: the two of a number hold together only where
    # the bill's own submission does not wait, so each is shown in turn.
    for number in range(SUBMISSIONS_A_DAY):
        VendorSubmission.objects.create(
            company_id=world.company.id,
            login_id=sender.login_id,
            vendor_id=sender.vendor.vendor_id,
            other_association=TYPED,
            invoice_number=f"ORDER-{number}",
            invoice_date=today,
            amount_cents=100,
            description="Made-up work",
            sent_on=today,
        )
    set_access(world.admin, sender.vendor.vendor_id, False)
    change_vendor(world.admin, sender.vendor.vendor_id, is_active=False)
    values = {
        "association_name": "No Such Association",
        "invoice_number": sender.billed_number,
        "invoice_date": _tomorrow(2),
    }

    def code() -> str | None:
        outcome = run_command(
            SUBMIT, _payload(sender, **values), system_actor(world.company.id)
        )
        assert outcome.outcome == "rejected_invalid"
        return outcome.error_code

    assert code() == "login_disabled"
    set_access(world.admin, sender.vendor.vendor_id, True)
    assert code() == "vendor_inactive"
    change_vendor(world.admin, sender.vendor.vendor_id, is_active=True)
    assert code() == "date_in_the_future"
    values["invoice_date"] = "2025-03-10"
    assert code() == "not_your_association"
    values["association_name"] = sender.association_name
    assert code() == "already_on_record"
    values["invoice_number"] = "ORDER-3"
    assert code() == "already_sent"
    values["invoice_number"] = "ORDER-NEW"
    assert code() == "too_many_today"


# --- The same press, sent again ------------------------------------------------------


def test_the_same_press_sent_twice_sends_one(world: World, sender: Sender) -> None:
    """protects=criterion 5: a press sent again is answered with what the
    submission now is: sent, returned with its reason, or recorded;
    fails_when=a second row is stored, or the second answer is a refusal
    or an older state;
    no_claim=two at the same moment are test_submission_commit.py's.
    """
    press, values = uuid4(), fields(sender)
    states = []
    for step in ("first", "again", "returned", "recorded"):
        if step == "returned":
            give_back(world, VendorSubmission.objects.get().id)
        if step == "recorded":
            done = record(
                world,
                VendorSubmission.objects.get().id,
                sender,
                "A-CORRECTED-NUMBER",
            )
            assert ended(done) == ("executed", None)
        response = post_invoice(world, sender, press, **values)
        assert response.status_code == 200, response.content
        body = response.json()
        states.append((body["state"], body["reason"] is not None))
        assert VendorSubmission.objects.count() == 1
    assert states == [
        ("sent", False),
        ("sent", False),
        ("returned", True),
        ("recorded", False),
    ]


def test_a_press_used_for_other_values_is_refused(world: World, sender: Sender) -> None:
    """protects="What the vendor sees", `key_reuse_mismatch`: one press
    holds one invoice;
    fails_when=the second values are stored, or the answer is a 200 for
    the first;
    no_claim=a refused press frees its key, which is shown here too.
    """
    press = uuid4()
    assert post_invoice(world, sender, press).status_code == 200
    assert _refused(world, sender, press_id=press) == "key_reuse_mismatch"
    late = uuid4()
    values = fields(sender, invoice_date=_tomorrow(2))
    assert _refused(world, sender, press_id=late, **values) == "date_in_the_future"
    values["invoice_date"] = "2025-03-10"
    assert post_invoice(world, sender, late, **values).status_code == 200


# --- What cannot be sent -------------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {"association_name": None},
        {"other_association": TYPED},
        {"association_name": None, "other_association": "   "},
        {"association_name": None, "other_association": "a" * 201},
        {"association_name": "with a \x00"},
        {"invoice_number": None},
        {"invoice_number": " \t "},
        {"invoice_number": "1" * (MAX_NUMBER_LENGTH + 1)},
        {"invoice_number": "1\x002"},
        {"invoice_date": "10/03/2025"},
        {"invoice_date": "2025-02-30"},
        {"amount_cents": 0},
        {"amount_cents": -5},
        {"amount_cents": 12.5},
        {"amount_cents": "12500"},
        {"amount_cents": 10**12 + 1},
        {"description": ""},
        {"description": "a" * 201},
        {"description": "a\x00b"},
        {"vendor_id": str(UUID(int=1))},
        {"login_id": str(UUID(int=1))},
        {"association_id": str(UUID(int=1))},
    ],
)
def test_a_field_that_cannot_be_used_is_refused(
    world: World, sender: Sender, changes: dict[str, Any]
) -> None:
    """protects=criterion 2 and "The tables": the limits, exactly one
    association, no NUL, and no name of a vendor, a login or an id;
    fails_when=it answers anything but 422, or a call reaches the log;
    no_claim=the database's own limits are test_submission_tables.py's.
    """
    before = AuditEntry.objects.count()
    assert post_invoice(world, sender, **changes).status_code == 422
    assert AuditEntry.objects.count() == before
    assert not VendorSubmission.objects.exists()


def test_a_missing_csrf_token_is_refused(world: World, sender: Sender) -> None:
    """protects="Endpoints": the post is held to the CSRF check;
    fails_when=it is carried out without the token, or the answer may be
    stored;
    no_claim=the two readings change nothing and need none.
    """
    response = post_invoice(world, sender, csrf=False)
    assert response.status_code == 403
    assert "no-store" in response["Cache-Control"]
    assert not VendorSubmission.objects.exists()


# --- Who sends -----------------------------------------------------------------------


def test_neither_staff_nor_an_agent_sends_for_a_vendor(
    world: World, sender: Sender, two_companies: TwoCompanies
) -> None:
    """protects="The commands": only the system sends, so nobody can put
    an invoice in a vendor's name;
    fails_when=a staff role or an agent is let through, an agent's call is
    proposed, or the command names the other company's login;
    no_claim=the one module that builds the system actor is held by
    actions/tests/test_permissions.py.
    """
    assert SUBMIT in CONTROL_COMMANDS
    assert get_command(SUBMIT).permission_roles == frozenset()
    for role in world.actors:
        response = post_command(world.client(role), SUBMIT, _payload(sender))
        assert response.status_code == 403, role
    set_company(world.company.id)
    outcome = run_command(SUBMIT, _payload(sender), world.agent)
    assert ended(outcome) == ("denied_permission", "forbidden")
    assert audit_entry_of(outcome).proposal_id is None
    for missing in (UUID(int=1), uuid4()):
        outcome = run_command(
            SUBMIT,
            {**_payload(sender), "login_id": str(missing)},
            system_actor(world.company.id),
        )
        assert ended(outcome) == ("rejected_invalid", "not_found")
    # The other company's system actor finds no login of this one.
    set_company(two_companies.b.id)
    outcome = run_command(SUBMIT, _payload(sender), system_actor(two_companies.b.id))
    assert ended(outcome) == ("rejected_invalid", "not_found")
    set_company(world.company.id)
    assert not VendorSubmission.objects.exists()


def test_no_other_session_opens_either_sides_endpoints(
    world: World, sender: Sender
) -> None:
    """protects=criterion 2 and vendor portal rule 2: a staff session, an
    owner's and none open none of the vendor's three endpoints, and the
    vendor's, an owner's and none open neither of the staff's;
    fails_when=one answers anything but 401;
    no_claim=what each session does read is other tests'.
    """
    submission_id = sent(world, sender)
    owner = owner_signed_in(world.company.id, world.company.owner_email, PASSWORD)
    body = {"press_id": str(uuid4()), **fields(sender)}
    for client in (world.client("admin"), owner, ApiClient()):
        for response in (
            client.get(FORM),
            client.get(SENT),
            client.post(SENT, body),
        ):
            assert (response.status_code, response.json()) == (401, UNAUTHORIZED)
    for client in (sender.client, owner, ApiClient()):
        for path in (STAFF, f"{STAFF}/{submission_id}"):
            response = client.get(path)
            assert (response.status_code, response.json()) == (401, UNAUTHORIZED)
