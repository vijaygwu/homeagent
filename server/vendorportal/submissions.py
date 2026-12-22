"""A vendor's submission's status: the one rule, and what it rests on
(docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The status: one rule").

A status is not stored. A submission is `recorded` where a staff member
recorded a bill of its vendor under the submission's key, or its vendor has
a bill with its number, character for character; else `returned` where a
person returned it; else `waiting`. So a bill made any other way finishes a
submission by itself, one whose number a person corrected while recording
is finished too, and a bill always wins over a return. A bill of another
vendor under the key counts for nothing.

`with_status` is the rule for a statement, and `submission_status` the same
rule for a row whose bill and return were read. Whoever shows or counts a
status calls it here. The key a submission's bill is recorded under is
written here and nowhere else.
"""

from collections.abc import Iterable
from typing import Literal
from uuid import UUID

from django.db.models import Exists, OuterRef, Q, QuerySet, TextField, UUIDField, Value
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, Concat

from actions.models import CommandResult
from ledger.chart import ACCOUNTS
from ledger.models import VendorBill
from tenancy.models import Association
from vendorportal.models import VendorSubmission, VendorSubmissionReturn

SubmissionStatus = Literal["waiting", "returned", "recorded"]

# The ledger's command a person's bill is recorded by, as it is.
RECORD_COMMAND = "record_vendor_invoice"
_KEY_PREFIX = "vendor-submission:bill:"


def bill_key(submission_id: UUID) -> str:
    """The idempotency key of the one call of `record_vendor_invoice` that
    records a submission's bill. The reading of one submission sends it, and
    the page sends what it was given."""
    return f"{_KEY_PREFIX}{submission_id}"


# --- The rule, for a statement ----------------------------------------------------


def _recorded() -> Exists:
    """Whether a bill finishes a submission: one of its vendor's that has
    its number, or that a staff member recorded under its key."""
    under_key = (
        CommandResult.objects.filter(
            idempotency_key=Concat(
                Value(_KEY_PREFIX),
                Cast(OuterRef(OuterRef("pk")), TextField()),
                output_field=TextField(),
            ),
            command_name=RECORD_COMMAND,
            outcome="executed",
            actor_type="staff",
        )
        .annotate(bill=Cast(KeyTextTransform("bill_id", "result"), UUIDField()))
        .values("bill")
    )
    return Exists(
        VendorBill.objects.filter(
            Q(invoice_number=OuterRef("invoice_number")) | Q(pk__in=under_key),
            vendor_id=OuterRef("vendor_id"),
        )
    )


def _returned() -> Exists:
    return Exists(VendorSubmissionReturn.objects.filter(submission_id=OuterRef("pk")))


def with_status(status: str) -> Q:
    """The one rule as a condition on a submission."""
    if status == "recorded":
        return Q(_recorded())
    if status == "returned":
        return Q(_returned()) & ~Q(_recorded())
    if status == "waiting":
        return ~Q(_returned()) & ~Q(_recorded())
    raise ValueError(f"{status!r} is no status of a vendor's submission")


def submissions_not_finished() -> Q:
    """The submissions that wait for a person: those with the status
    `waiting`, and no condition of its own. The staff's list under that
    status, the shell's count and Work all ask it."""
    return with_status("waiting")


def _sent_again() -> Exists:
    """Whether its vendor sent another with the same number after it. An id
    is given in the order the rows are written, and a vendor's submissions
    take turns on its login's row."""
    return Exists(
        VendorSubmission.objects.filter(
            vendor_id=OuterRef("vendor_id"),
            invoice_number=OuterRef("invoice_number"),
            id__gt=OuterRef("pk"),
        )
    )


def still_with_vendor() -> Q:
    """What a vendor's own list holds: what is no bill yet, but for a
    returned one that the vendor has sent again with the same number."""
    return with_status("waiting") | (with_status("returned") & ~Q(_sent_again()))


# --- The rule, for rows that were read ---------------------------------------------


def submission_status(
    bill: VendorBill | None, returned: VendorSubmissionReturn | None
) -> SubmissionStatus:
    """A submission's status, from the bill that finishes it and its
    return, each None where there is none."""
    if bill is not None:
        return "recorded"
    return "waiting" if returned is None else "returned"


def bills_of(submissions: Iterable[VendorSubmission]) -> dict[UUID, VendorBill]:
    """For each submission a bill finishes, that bill: the one under its key
    first, and else the one with its number. Two statements, whatever the
    number of submissions."""
    rows = list(submissions)
    by_key = {bill_key(row.id): row for row in rows}
    under_key = {
        by_key[key].id: UUID(result["bill_id"])
        for key, result in CommandResult.objects.filter(
            idempotency_key__in=list(by_key),
            command_name=RECORD_COMMAND,
            outcome="executed",
            actor_type="staff",
        ).values_list("idempotency_key", "result")
        if result is not None
    }
    bills = list(
        VendorBill.objects.filter(
            Q(pk__in=list(under_key.values()))
            | Q(invoice_number__in={row.invoice_number for row in rows}),
            vendor_id__in={row.vendor_id for row in rows},
        ).select_related("association")
    )
    by_id = {bill.id: bill for bill in bills}
    by_number = {(bill.vendor_id, bill.invoice_number): bill for bill in bills}
    found: dict[UUID, VendorBill] = {}
    for row in rows:
        keyed = by_id.get(under_key[row.id]) if row.id in under_key else None
        # A bill of another vendor under the key counts for nothing.
        if keyed is not None and keyed.vendor_id != row.vendor_id:
            keyed = None
        bill = keyed or by_number.get((row.vendor_id, row.invoice_number))
        if bill is not None:
            found[row.id] = bill
    return found


def returns_of(
    submissions: Iterable[VendorSubmission],
) -> dict[UUID, VendorSubmissionReturn]:
    """The return of each submission that has one: one statement."""
    return {
        row.submission_id: row
        for row in VendorSubmissionReturn.objects.filter(
            submission_id__in=[submission.id for submission in submissions]
        )
    }


def sent_again_as(submission: VendorSubmission) -> UUID | None:
    """The newest submission of the same vendor and number sent after this
    one, or None."""
    later: UUID | None = (
        VendorSubmission.objects.filter(
            vendor_id=submission.vendor_id,
            invoice_number=submission.invoice_number,
            id__gt=submission.id,
        )
        .order_by("-id")
        .values_list("id", flat=True)
        .first()
    )
    return later


# --- What the vendor may choose, and what its trade suggests -------------------------


def associations_of(vendor_id: UUID) -> QuerySet[Association]:
    """The associations a vendor may choose by name: those it has a bill
    of, by name."""
    return Association.objects.filter(
        Exists(
            VendorBill.objects.filter(
                association_id=OuterRef("pk"), vendor_id=vendor_id
            )
        )
    ).order_by("name", "id")


def trade_account_code(trade: str) -> str | None:
    """The code of the expense account of a vendor's trade, which is the
    same in every association's chart."""
    return next(
        (account.code for account in ACCOUNTS if account.role == f"expense_{trade}"),
        None,
    )
