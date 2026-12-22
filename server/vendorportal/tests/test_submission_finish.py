"""What becomes of an invoice a vendor sent (criteria 6 to 8 and 15 of
docs/specs/m3-6-a-vendor-sends-an-invoice.md): the one rule of its status,
in each of its branches, and its return by a person. Every test is rolled
back.
"""

from uuid import UUID

import pytest

from actions.models import AutonomySetting
from actions.registry import get_command
from actions.tests.world import World, audit_entry_of, table_counts
from conftest import TwoCompanies, executed, run_command, staff_actor
from ledger.models import VendorBill
from ledger.tests.actors import system_actor
from ledger.tests.documents import invoice_payload
from tenancy.context import set_company
from vendorportal.models import (
    MAX_REASON_LENGTH,
    VendorSubmission,
    VendorSubmissionReturn,
)
from vendorportal.submissions import bill_key, with_status
from vendorportal.tests.submission_support import (
    REASON,
    RECORD,
    RETURN,
    SENT,
    TYPED,
    Sender,
    ended,
    give_back,
    new_sender,
    post_invoice,
    record,
    sent,
    status_of,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def sender(world: World) -> Sender:
    return new_sender(world)


def _own(world: World, sender: Sender) -> list[str]:
    """The numbers of the vendor's own list, as it stands."""
    items = sender.client.get(SENT).json()["items"]
    set_company(world.company.id)
    return [item["invoice_number"] for item in items]


# --- The status ----------------------------------------------------------------------


def test_what_nothing_was_done_with_waits(world: World, sender: Sender) -> None:
    """protects=criterion 6: a submission waits until a bill or a return;
    fails_when=another status is given, or a bill of another number or
    another vendor's of this number finishes it;
    no_claim=a word that is no status is refused.
    """
    submission_id = sent(world, sender, invoice_number="S-1")
    other = new_sender(world)
    for vendor_id, number in (
        (sender.vendor.vendor_id, "s-1"),
        (other.vendor.vendor_id, "S-1"),
    ):
        payload = invoice_payload(sender.books, vendor_id, invoice_number=number)
        executed(RECORD, payload, world.admin)
    assert status_of(world, submission_id) == "waiting"
    assert _own(world, sender) == ["S-1"]
    with pytest.raises(ValueError, match="is no status"):
        with_status("sent")


def test_a_bill_under_its_key_finishes_it_with_a_corrected_number(
    world: World, sender: Sender
) -> None:
    """protects=criterion 6: a bill a person recorded from the submission
    finishes it although its number was corrected, and an invoice with the
    number first typed can then be sent;
    fails_when=it still waits, stands on the vendor's list, or blocks the
    number;
    no_claim=nothing marks the two as one, which is a known limit.
    """
    submission_id = sent(world, sender, invoice_number="TYPED")
    assert ended(record(world, submission_id, sender, "CORRECTED"))[0] == "executed"
    assert status_of(world, submission_id) == "recorded"
    assert _own(world, sender) == []
    again = sent(world, sender, invoice_number="TYPED")
    assert status_of(world, again) == "waiting"
    assert status_of(world, submission_id) == "recorded"


@pytest.mark.parametrize("how", ["by a person", "as the system", "from an email"])
def test_a_bill_with_its_number_finishes_it(
    world: World, sender: Sender, how: str
) -> None:
    """protects=criterion 6: a bill made any other way finishes the
    submission by itself, an agent's approved proposal among them;
    fails_when=it still waits;
    no_claim=an email's bill is the approval of the agent's proposal of
    the ledger's command, which is what is run here.
    """
    submission_id = sent(world, sender, invoice_number="S-2")
    payload = invoice_payload(
        sender.books, sender.vendor.vendor_id, invoice_number="S-2"
    )
    if how == "from an email":
        proposed = run_command(RECORD, payload, world.agent)
        assert proposed.outcome == "proposed"
        assert status_of(world, submission_id) == "waiting"
        entry = audit_entry_of(proposed)
        executed(
            "approve_proposal", {"proposal_id": str(entry.proposal_id)}, world.admin
        )
    else:
        actor = (
            world.actors["accountant"]
            if how == "by a person"
            else system_actor(world.company.id)
        )
        executed(RECORD, payload, actor)
    assert status_of(world, submission_id) == "recorded"
    assert _own(world, sender) == []


def test_a_bill_wins_over_a_return(world: World, sender: Sender) -> None:
    """protects=criterion 6 and decision 10: a returned submission can
    still be recorded, and is then recorded;
    fails_when=it is refused, or the return still counts;
    no_claim=the return stays in the log and on the row.
    """
    submission_id = sent(world, sender)
    assert ended(give_back(world, submission_id)) == ("executed", None)
    assert status_of(world, submission_id) == "returned"
    assert ended(record(world, submission_id, sender, "LATER"))[0] == "executed"
    assert status_of(world, submission_id) == "recorded"
    assert VendorSubmissionReturn.objects.count() == 1


def test_only_a_staff_members_bill_of_this_vendor_counts_under_its_key(
    world: World, sender: Sender
) -> None:
    """protects=criterion 6: a bill of another vendor under the key, which
    no page sends, and one the system recorded under it with another
    number, finish nothing;
    fails_when=either makes the submission recorded, in the list's
    statement or for the row that was read;
    no_claim=neither call has a caller in the product.
    """
    other = new_sender(world)
    first, second = sent(world, sender), sent(world, sender)
    payload = invoice_payload(sender.books, other.vendor.vendor_id)
    outcome = run_command(RECORD, payload, world.admin, key=bill_key(first))
    assert outcome.outcome == "executed"
    payload = invoice_payload(sender.books, sender.vendor.vendor_id)
    outcome = run_command(
        RECORD, payload, system_actor(world.company.id), key=bill_key(second)
    )
    assert outcome.outcome == "executed"
    assert [status_of(world, each) for each in (first, second)] == ["waiting"] * 2


def test_a_returned_one_leaves_the_vendors_list_once_it_was_sent_again(
    world: World, sender: Sender
) -> None:
    """protects=criterion 15: the older of one number leaves the vendor's
    list and stays with the staff, linked to the newest;
    fails_when=it stays on the vendor's list, or the staff's reading does
    not name the newest later one;
    no_claim=one sent again under another number stays, a known limit.
    """
    first = sent(world, sender, invoice_number="S-3")
    give_back(world, first)
    sent(world, sender, invoice_number="S-3b")
    assert _own(world, sender) == ["S-3b", "S-3"]
    second = sent(world, sender, invoice_number="S-3")
    assert _own(world, sender) == ["S-3", "S-3b"]
    give_back(world, second)
    third = sent(world, sender, invoice_number="S-3")
    client = world.client("read_only")
    named = [
        client.get(f"/api/vendor-submissions/{each}").json()["sent_again_as"]
        for each in (first, second, third)
    ]
    assert named == [str(third), str(third), None]
    set_company(world.company.id)
    assert [status_of(world, each) for each in (first, second, third)] == [
        "returned",
        "returned",
        "waiting",
    ]
    # One bill of the number finishes all three.
    record(world, third, sender, "S-3")
    assert {status_of(world, each) for each in (first, second, third)} == {"recorded"}


# --- Recording -----------------------------------------------------------------------


def test_one_submission_leads_to_one_bill(world: World, sender: Sender) -> None:
    """protects=criterion 7: the submission's key holds one bill;
    fails_when=a second person's other values make a second bill, or the
    same values sent again do;
    no_claim=two at the same moment are test_submission_commit.py's.
    """
    submission_id = sent(world, sender)
    before = VendorBill.objects.count()
    first = record(world, submission_id, sender, "ONE", description="First")
    assert first.outcome == "executed"
    again = record(world, submission_id, sender, "ONE", description="First")
    assert again.result == first.result
    other = record(world, submission_id, sender, "TWO", role="accountant")
    assert ended(other) == ("rejected_invalid", "key_reuse_mismatch")
    assert VendorBill.objects.count() == before + 1


# --- A return -----------------------------------------------------------------------


def test_a_return_is_stored_with_its_person(world: World, sender: Sender) -> None:
    """protects=criterion 8: the reason, trimmed, and who returned it, for
    each role that may;
    fails_when=another person or text is stored, the log's entry lacks the
    association, or the books change;
    no_claim=what the vendor reads of it is test_submission_readings.py's.
    """
    for role in ("admin", "manager", "accountant"):
        submission_id = sent(world, sender)
        before = table_counts()
        outcome = give_back(world, submission_id, "  Not <i>ours</i>. ", role)
        assert ended(outcome) == ("executed", None)
        row = VendorSubmissionReturn.objects.get(submission_id=submission_id)
        assert (row.reason, row.staff_user_id) == (
            "Not <i>ours</i>.",
            world.actors[role].id,
        )
        assert audit_entry_of(outcome).association_id == sender.books.association_id
        after = table_counts()
        assert {name for name in after if after[name] != before[name]} == {
            "vendor_submission_return",
            "audit_entry",
            "command_result",
        }
    typed = sent(world, sender, association_name=None, other_association=TYPED)
    assert audit_entry_of(give_back(world, typed)).association_id is None


def test_only_a_person_returns_one(world: World, sender: Sender) -> None:
    """protects=criterion 8: an agent's call is never carried out,
    whatever its level, the system's is refused, and so is a read-only
    member's;
    fails_when=one of them stores a return;
    no_claim=an agent may propose one, and no runner does.
    """
    assert get_command(RETURN).agent_may_execute is False
    submission_id = sent(world, sender)
    payload = {"submission_id": str(submission_id), "reason": REASON}
    # The command refuses to store `auto` for this one, so the row is
    # written through the ORM.
    setting = AutonomySetting.objects.create(
        company_id=world.company.id, command_name=RETURN, level="off"
    )
    for level in ("off", "suggest", "auto"):
        setting.level = level
        setting.save(update_fields=["level"])
        outcome = run_command(RETURN, payload, world.agent)
        assert outcome.outcome == ("blocked_off" if level == "off" else "proposed"), (
            level,
            outcome,
        )
    for actor in (system_actor(world.company.id), world.actors["read_only"]):
        assert ended(run_command(RETURN, payload, actor)) == (
            "denied_permission",
            "forbidden",
        )
    assert not VendorSubmissionReturn.objects.exists()


def test_a_recorded_one_is_not_returned(world: World, sender: Sender) -> None:
    """protects=criterion 8: refused where a bill has its number and where
    its own bill has a corrected one, before it is asked whether it was
    returned;
    fails_when=a return is stored, or the code differs;
    no_claim=a return and a recording at one moment can both stand, a
    known limit.
    """
    by_number, by_key, returned = (
        sent(world, sender, invoice_number=number) for number in ("R-1", "R-2", "R-3")
    )
    payload = invoice_payload(
        sender.books, sender.vendor.vendor_id, invoice_number="R-1"
    )
    executed(RECORD, payload, world.admin)
    record(world, by_key, sender, "R-2-CORRECTED")
    give_back(world, returned)
    record(world, returned, sender, "R-3")
    for submission_id in (by_number, by_key, returned):
        assert ended(give_back(world, submission_id)) == (
            "rejected_invalid",
            "already_on_record",
        )
    assert VendorSubmissionReturn.objects.count() == 1


def test_one_is_returned_once(world: World, sender: Sender) -> None:
    """protects=criterion 8, `already_returned`;
    fails_when=a second return is stored or replaces the first;
    no_claim=two at once are test_submission_commit.py's.
    """
    submission_id = sent(world, sender)
    give_back(world, submission_id)
    assert ended(give_back(world, submission_id, "Again.", "admin")) == (
        "rejected_invalid",
        "already_returned",
    )
    assert VendorSubmissionReturn.objects.get().reason == REASON


def test_another_companys_submission_is_not_found(
    world: World, sender: Sender, two_companies: TwoCompanies
) -> None:
    """protects=criterion 8, `not_found`, and ledger rule 8;
    fails_when=a return of another company's submission, or of none, ends
    otherwise;
    no_claim=the fence itself is test_submission_tables.py's.
    """
    submission_id = sent(world, sender)
    set_company(two_companies.b.id)
    for missing in (submission_id, UUID(int=1)):
        outcome = run_command(
            RETURN,
            {"submission_id": str(missing), "reason": REASON},
            staff_actor(two_companies.b.admin_id),
        )
        assert ended(outcome) == ("rejected_invalid", "not_found")
    set_company(world.company.id)
    assert VendorSubmission.objects.count() == 1


@pytest.mark.parametrize("reason", ["", "  \n ", "r" * (MAX_REASON_LENGTH + 1)])
def test_a_return_has_a_reason(world: World, sender: Sender, reason: str) -> None:
    """protects=criterion 8: a reason of 1 to 500 characters;
    fails_when=an empty or a longer one is stored;
    no_claim=the longest is stored, shown here too.
    """
    submission_id = sent(world, sender)
    assert ended(give_back(world, submission_id, reason)) == (
        "rejected_invalid",
        "validation_error",
    )
    assert ended(give_back(world, submission_id, "r" * MAX_REASON_LENGTH)) == (
        "executed",
        None,
    )


def test_the_press_after_a_return_is_a_new_submission(
    world: World, sender: Sender
) -> None:
    """protects="What the vendor sees": the vendor corrects a returned
    invoice by sending it again, and both rows stand as they were typed;
    fails_when=the first row changes;
    no_claim=nothing takes a submission back.
    """
    first = sent(world, sender, invoice_number="S-9", amount_cents=100)
    give_back(world, first)
    response = post_invoice(world, sender, invoice_number="S-9", amount_cents=200)
    assert response.status_code == 200
    amounts = VendorSubmission.objects.order_by("id").values_list(
        "amount_cents", flat=True
    )
    assert list(amounts) == [100, 200]
