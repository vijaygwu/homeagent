"""Test support for the invoices vendors send: a vendor signed in to its
portal with books it has a bill in, what it sends, and what the staff do
with it (docs/specs/m3-6-a-vendor-sends-an-invoice.md).

Not a test module. Every name and number here is made up.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from actions.execute import CommandOutcome
from actions.tests.world import World
from conftest import ApiClient, executed, run_command
from ledger.tests.books import Books, new_books
from ledger.tests.documents import invoice_payload
from tenancy.context import set_company
from tenancy.models import Association
from vendorportal.models import VendorPortalUser, VendorSubmission
from vendorportal.submissions import bill_key
from vendorportal.tests.support import VendorOf, new_vendor, signed_up

SUBMIT = "submit_vendor_invoice"
RETURN = "return_vendor_submission"
RECORD = "record_vendor_invoice"
FORM = "/api/vendor-portal/submission-form"
SENT = "/api/vendor-portal/submissions"
STAFF = "/api/vendor-submissions"
REASON = "The amount does not match the work order."
TYPED = "A Made-up Association"


@dataclass(frozen=True)
class Sender:
    """A vendor signed in to its portal, and the books of the one
    association it has a bill of."""

    vendor: VendorOf
    login_id: UUID
    client: ApiClient
    books: Books
    association_name: str
    # The number of the bill it has there.
    billed_number: str


def new_sender(world: World, books: Books | None = None) -> Sender:
    """A new vendor of the world's company, a plumber, with one bill and a
    login that is signed in. The company is left set."""
    vendor = new_vendor(world)
    books = books or new_books(world.admin)
    payload = invoice_payload(books, vendor.vendor_id, "expense_plumbing")
    executed(RECORD, payload, world.admin)
    client = signed_up(world, vendor)
    return Sender(
        vendor,
        VendorPortalUser.objects.values_list("id", flat=True).get(
            vendor_id=vendor.vendor_id
        ),
        client,
        books,
        Association.objects.values_list("name", flat=True).get(pk=books.association_id),
        payload["invoice_number"],
    )


def fields(sender: Sender, **changes: Any) -> dict[str, Any]:
    """What the vendor types, for its own association, under a number no
    other call used. A change to None takes the field away."""
    values = {
        "association_name": sender.association_name,
        "invoice_number": f"SENT-{uuid4().hex[:10]}",
        "invoice_date": "2025-03-10",
        "amount_cents": 12_500,
        "description": "A leaking valve",
        **changes,
    }
    return {name: value for name, value in values.items() if value is not None}


def post_invoice(
    world: World,
    sender: Sender,
    press_id: UUID | None = None,
    csrf: bool = True,
    **changes: Any,
) -> Any:
    """POST what the vendor typed, under a press of its own unless one is
    given. The world's company is left set."""
    response = sender.client.post(
        SENT,
        {"press_id": str(press_id or uuid4()), **fields(sender, **changes)},
        csrf=csrf,
    )
    set_company(world.company.id)
    return response


def sent(world: World, sender: Sender, **changes: Any) -> UUID:
    """An invoice that must be sent: its submission's id."""
    response = post_invoice(world, sender, **changes)
    assert response.status_code == 200, response.content
    found = (
        VendorSubmission.objects.filter(vendor_id=sender.vendor.vendor_id)
        .order_by("-id")
        .values_list("id", flat=True)
        .first()
    )
    assert found is not None
    return found


def record(
    world: World,
    submission_id: UUID,
    sender: Sender,
    invoice_number: str,
    role: str = "manager",
    **changes: Any,
) -> CommandOutcome:
    """Record the bill of a submission as a staff member's form does: the
    ledger's command, under the submission's key."""
    payload = invoice_payload(
        sender.books,
        sender.vendor.vendor_id,
        "expense_plumbing",
        invoice_date="2025-03-10",
        amount_cents=12_500,
        invoice_number=invoice_number,
        **changes,
    )
    return run_command(RECORD, payload, world.actors[role], key=bill_key(submission_id))


def give_back(
    world: World, submission_id: UUID, reason: str = REASON, role: str = "manager"
) -> CommandOutcome:
    """Return a submission to its vendor."""
    return run_command(
        RETURN,
        {"submission_id": str(submission_id), "reason": reason},
        world.actors[role],
    )


def status_of(world: World, submission_id: UUID) -> str:
    """The status the staff's reading of one submission gives, which must
    be the one the list gives it and the only status it is listed under."""
    client = world.client("admin")
    one = client.get(f"{STAFF}/{submission_id}").json()["status"]
    listed = {
        status: str(submission_id)
        in {
            row["id"]
            for row in client.get(STAFF, {"status": status, "limit": 200}).json()[
                "items"
            ]
        }
        for status in ("waiting", "returned", "recorded")
    }
    set_company(world.company.id)
    assert listed == {status: status == one for status in listed}, (one, listed)
    return str(one)


def ended(outcome: CommandOutcome) -> tuple[str, str | None]:
    return outcome.outcome, outcome.error_code
