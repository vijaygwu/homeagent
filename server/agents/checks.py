"""The blind check of what the invoice agent read
(docs/specs/a1-agent-track-record.md).

Five things, each written here once:

- `differences`: the comparison of what a person entered with what the
  agent proposed, and of a bill in the books with the answer that stands.
  It is exact.
- `state_of`: what a picked coding has come to.
- `booked_bills` and `books_differ`: the bill the books hold for an email,
  and in what it is not the answer of the ruling that stands.
- What is covered: `covered_emails`, `covered_proposals`, `covered_ids`,
  `covered_entries`, `entry_is_covered` and `covered_count`, over one
  condition, `_covered`. A picked coding whose
  proposal is pending and whose email nobody has checked hides its answer.
  Whoever adds a reading that shows a proposal of the invoice agent, or
  anything worked out from one, its association among them, asks here.
- `lock_record`: the lock under which the record is judged and changed.

A known limit: a possible duplicate of a covered email that was not picked
itself shows the same answer on its own page, in its own row and in its entries of
the Audit log, while it waits and after. The covered email shows nothing of it.

It imports no API module: the readings, the commands and the work items all
ask it.
"""

import datetime
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from django.db.models import Count, Exists, OuterRef, Q, QuerySet, TextField
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast
from django.db.models.lookups import In, IsNull

from actions.models import Agent, Proposal
from agents import handling
from agents.invoice import AGENT_NAME
from agents.models import EmailHandling, InvoiceCheck, InvoiceCoding
from audit.models import AuditEntry
from ledger.models import VendorBill

# The names of CHECK_FIELDS of agents/models.py, for a payload and an
# answer. A test holds the two to one list.
CheckField = Literal[
    "association",
    "vendor",
    "invoice_number",
    "invoice_date",
    "amount",
    "account",
    "not_a_bill",
]
Verdict = Literal["agent_right", "agent_wrong"]
CheckState = Literal["skipped", "to_check", "wrong", "to_settle", "right"]


# --- The comparison ----------------------------------------------------------------


@dataclass(frozen=True)
class BillValues:
    """The six parts of a bill that are compared. The description is none
    of them: two people word it differently."""

    association_id: UUID
    vendor_id: UUID
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int
    expense_account_id: UUID


def proposed_values(payload: Mapping[str, Any]) -> BillValues:
    """What the agent proposed, from the payload its proposal stored."""
    return BillValues(
        association_id=UUID(payload["association_id"]),
        vendor_id=UUID(payload["vendor_id"]),
        invoice_number=payload["invoice_number"],
        invoice_date=datetime.date.fromisoformat(payload["invoice_date"]),
        amount_cents=payload["amount_cents"],
        expense_account_id=UUID(payload["expense_account_id"]),
    )


def booked_values(bill: VendorBill) -> BillValues:
    """What a bill in the books holds."""
    return BillValues(
        association_id=bill.association_id,
        vendor_id=bill.vendor_id,
        invoice_number=bill.invoice_number,
        invoice_date=bill.invoice_date,
        amount_cents=bill.amount_cents,
        expense_account_id=bill.expense_account_id,
    )


def entered_values(check: InvoiceCheck) -> BillValues | None:
    """What a person entered in a check; None where the person said that
    the email holds no bill. The database holds the six to be set together."""
    if (
        check.association_id is None
        or check.vendor_id is None
        or check.invoice_number is None
        or check.invoice_date is None
        or check.amount_cents is None
        or check.expense_account_id is None
    ):
        return None
    return BillValues(
        association_id=check.association_id,
        vendor_id=check.vendor_id,
        invoice_number=check.invoice_number,
        invoice_date=check.invoice_date,
        amount_cents=check.amount_cents,
        expense_account_id=check.expense_account_id,
    )


def differences(answer: BillValues | None, other: BillValues) -> list[CheckField]:
    """In what a bill differs from an answer, by the names a check stores
    and in their order; none where the two are the same. An answer that is
    no bill differs in `not_a_bill` alone. An invoice number is compared as
    it was typed, but for the white space at its two ends."""
    if answer is None:
        return ["not_a_bill"]
    pairs: list[tuple[CheckField, object, object]] = [
        ("association", answer.association_id, other.association_id),
        ("vendor", answer.vendor_id, other.vendor_id),
        (
            "invoice_number",
            answer.invoice_number.strip(),
            other.invoice_number.strip(),
        ),
        ("invoice_date", answer.invoice_date, other.invoice_date),
        ("amount", answer.amount_cents, other.amount_cents),
        ("account", answer.expense_account_id, other.expense_account_id),
    ]
    return [name for name, one, another in pairs if one != another]


# --- What a picked coding has come to ------------------------------------------------


def state_of(
    *,
    decided: bool,
    checked: bool,
    differs: bool,
    verdict: str | None,
    mistaken: bool,
) -> CheckState:
    """The state of a picked coding, the first that applies: whether its
    proposal was approved or rejected, whether its email was checked and
    came out different, the ruling that stands, or None, and whether a
    mistake was reported in its bill later. `skipped` and `wrong` count as
    wrong, `right` as right, and the two others as nothing yet."""
    if decided and not checked:
        return "skipped"
    if not checked:
        return "to_check"
    if verdict == "agent_wrong" or mistaken:
        return "wrong"
    if differs and verdict is None:
        return "to_settle"
    return "right"


# --- The books beside the ruling that stands ---------------------------------------------


def ruling_key(check_id: UUID, number: int) -> str:
    """The idempotency key of the ruling of this number on a check. The
    reading of an email sends it, and the page sends what it was given: a
    first ruling pressed while another person's went in is then refused,
    and is no second one."""
    return f"invoice-check:{check_id}:ruling:{number}"


def asked(ids: Iterable[UUID]) -> list[UUID]:
    """These ids, or the id of no row where there are none. A list with
    nothing in it sends no statement, and a reading that sends a fixed
    number of them sends this one too."""
    return list(ids) or [UUID(int=0)]


def booked_bills(email_ids: Iterable[UUID]) -> dict[UUID, VendorBill]:
    """The bill the books hold for each of these emails, and nothing for an
    email with none: the bill its handling names; or the one a person
    recorded under its key, which no handling names yet; or, where the
    agent's proposal was approved, the bill of that vendor and that number,
    which the ledger's key makes one. Four statements, whatever the number
    of emails, each bill with its association and its vendor."""
    ids = asked(email_ids)
    named: dict[UUID, UUID] = {
        **handling.bills_under_keys(ids),
        **dict(
            EmailHandling.objects.filter(
                email_id__in=ids, bill_id__isnull=False
            ).values_list("email_id", "bill_id")
        ),
    }
    approved: dict[UUID, tuple[UUID, str]] = {
        email_id: (UUID(payload["vendor_id"]), payload["invoice_number"])
        for email_id, payload in Proposal.objects.filter(
            invoicecoding__email_id__in=ids, status="approved"
        ).values_list("invoicecoding__email_id", "payload")
        if email_id not in named
    }
    bills = list(
        VendorBill.objects.filter(
            Q(pk__in=asked(named.values()))
            | Q(
                vendor_id__in=[vendor_id for vendor_id, _ in approved.values()],
                invoice_number__in=[number for _, number in approved.values()],
            )
        ).select_related("association", "vendor")
    )
    by_id = {bill.id: bill for bill in bills}
    by_number = {(bill.vendor_id, bill.invoice_number): bill for bill in bills}
    return {
        **{e: by_id[bill_id] for e, bill_id in named.items() if bill_id in by_id},
        **{e: by_number[key] for e, key in approved.items() if key in by_number},
    }


def books_differ(
    verdict: str,
    proposed: BillValues,
    entered: BillValues | None,
    bill: VendorBill,
) -> list[CheckField]:
    """In what the bill in the books is not the answer of the ruling that
    stands: the agent's where that says the agent was right, and otherwise
    what the person entered in the check."""
    answer = proposed if verdict == "agent_right" else entered
    return differences(answer, booked_values(bill))


# --- What is covered -------------------------------------------------------------------


def _covered() -> QuerySet[InvoiceCoding]:
    """The codings whose answer is hidden: picked, with a proposal that is
    pending, of an email nobody has checked. It is the one rule."""
    return InvoiceCoding.objects.filter(
        ~Exists(InvoiceCheck.objects.filter(email_id=OuterRef("email_id"))),
        drawn=True,
        proposal__status="pending",
    )


def covered_emails(email_ids: Iterable[UUID]) -> frozenset[UUID]:
    """Those of these emails whose answer is hidden: one statement for any
    number of them."""
    return frozenset(
        _covered()
        .filter(email_id__in=list(email_ids))
        .values_list("email_id", flat=True)
    )


def covered_proposals() -> Q:
    """The same rule as a condition on a proposal, by one list that is worked
    out once."""
    return Q(pk__in=_covered().values("proposal_id"))


def covered_ids(ids: Iterable[UUID]) -> frozenset[UUID]:
    """The ids of the hidden answers that one of these ids is of, each of a
    proposal or of an email: the proposal's and the email's both. One
    statement for any number of ids, and for none."""
    of = asked(ids)
    return frozenset(
        found
        for pair in _covered()
        .filter(Q(proposal_id__in=of) | Q(email_id__in=of))
        .values_list("proposal_id", "email_id")
        for found in pair
        if found is not None
    )


# The commands about what the agent read in an email whose payload names the
# email. An entry of one belongs to the email's hidden answer: a check that
# was refused holds what a person entered. A ruling names a check, and an
# email that has one hides nothing. The other commands of the inbox say
# nothing of the answer.
_ABOUT_THE_READING = (
    "check_invoice_coding",
    "log_invoice_coding",
    "report_invoice_mistake",
)


def covered_entries(entries: Iterable[AuditEntry]) -> frozenset[UUID]:
    """The ids of those of these entries of the Audit log that belong to a
    hidden answer: the entry's proposal is that answer's, or its payload
    names that proposal, as an approval refused before the proposal was
    read does; or it is of a command about the reading and names the email.
    One statement for any number of entries."""
    named = {entry.id: _named_by(entry) for entry in entries}
    covered = covered_ids({found for ids in named.values() for found in ids})
    return frozenset(
        entry_id for entry_id, ids in named.items() if not covered.isdisjoint(ids)
    )


def _named_by(entry: AuditEntry) -> set[UUID]:
    """The proposal an entry belongs to, and the email."""
    names = ["proposal_id"]
    if entry.command_name in _ABOUT_THE_READING:
        names.append("email_id")
    held = entry.payload if isinstance(entry.payload, dict) else {}
    ids = {_uuid(held.get(name)) for name in names} | {entry.proposal_id}
    return {found for found in ids if found is not None}


def _uuid(value: object) -> UUID | None:
    """An id as a payload holds one. The payload of a refused call may hold
    anything there."""
    try:
        return UUID(value) if isinstance(value, str) else None
    except ValueError:
        return None


def entry_is_covered() -> Q:
    """What `covered_entries` says, as a condition on an entry, for a filter
    that must not tell of one. A payload's id is compared as the text the
    action layer stores: an entry whose payload was refused may hold another
    text, and has no association to be found by.

    Each part asks for one of a list that is worked out once, and not for a
    row that is looked for again at every entry: the log is long, and the
    planner prices the second by its length. A filter turns this condition
    round, and an entry that names no proposal or no email must then stay:
    so each part says first that there is a name. No list holds a null."""

    def named_in_the_payload(name: str) -> Q:
        named = KeyTextTransform(name, "payload")
        covered = _covered().annotate(as_text=Cast(name, TextField()))
        return Q(IsNull(named, False)) & Q(In(named, covered.values("as_text")))

    return (
        Q(
            proposal_id__isnull=False,
            proposal_id__in=_covered().values("proposal_id"),
        )
        | named_in_the_payload("proposal_id")
        | (Q(command_name__in=_ABOUT_THE_READING) & named_in_the_payload("email_id"))
    )


def without_covered(codings: QuerySet[InvoiceCoding]) -> QuerySet[InvoiceCoding]:
    """These codings but for those whose answer is hidden."""
    return codings.exclude(pk__in=_covered().values("pk"))


def covered_count() -> dict[UUID, int]:
    """How many answers of the company are hidden, under the company's id;
    empty where there are none. One statement."""
    return dict(
        _covered()
        .order_by()
        .values_list("company_id")
        .annotate(waiting=Count("id"))
        .values_list("company_id", "waiting")
    )


# --- The lock ----------------------------------------------------------------------------


def lock_record() -> None:
    """Lock the invoice agent's row. Each of the three commands that make
    the record takes it before it reads anything, so no two judge the
    record at once. It is no lock against the agent's own proposals: a
    reference to the agent is taken beside it. A company with no such agent
    has nothing to check, and nothing is locked."""
    Agent.objects.select_for_update(no_key=True).filter(name=AGENT_NAME).first()
