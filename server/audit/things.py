"""What a call of a command names (docs/specs/u5-rows-that-name-the-thing.md).

A call is a command's name, a payload and, where the call made something,
the result stored for it. For each command one rule says what such a call
is about, as a thing: a kind, a few values and a target, and no sentence.
The page words it. A proposal is a call with no result, and an audit entry
is a call with the result stored for it, so a proposal reads on Work as its
entries read in the Audit log.

Four things hold for every rule.

Nothing is guessed. A value is read from a payload only where it has the
type the command's payload gives it: an id that is no id, a number where a
text belongs and a key that is missing each leave that value out, and never
fail the reading. A name is sent only for a row that was read. A call that
was refused as not valid names nothing.

Nothing crosses the fence. Every row is read inside the company's fence,
and nothing here filters by a company. An id of a payload or of a result is
never sent on unread: a target holds only ids of rows the reading found.

A result is its call's own: the caller hands it in, and this module reads
none.

The number of statements does not grow with the calls. The rows of each
table are read once for all the calls together: at most one statement for
each of the proposals, the associations, the vendors, the bills, the bank
accounts, the statements, the bank lines, the units, the people, the staff,
the questionnaires, the emails, the packets, the documents, the
reconciliations, the answer sheets, the inspection rounds, the inspection
photographs, the violations, the owners' emails, the owners' questions, the
invoices vendors sent, the architectural requests, the requests to read an
association's documents, the reserve plans and the checks of what the
invoice agent read. A statement's month and a bank line's statement are read
in the statement that reads the row, by a join, and so are a
reconciliation's bank account and month, a packet's month, a reserve plan's
month, an answer sheet's questionnaire with its lender and its home, a
photograph's round with its day, its home and whether it was withdrawn, a
violation's home, and a check's email with its subject.

This module reads. At its head it imports models, two tables of names that
are plain code, and nothing of an API;
its reader of the staff imports `audit.api` inside the function, since that
module imports this one, and reaches the one rule of a person's label
there at the time it is asked. It writes no row and no entry of the log.
"""

import dataclasses
import datetime
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from django.db.models import Exists, OuterRef
from ninja import Schema

from accounts.models import StaffUser
from actions.models import Proposal
from agents.models import (
    InboundEmail,
    InvoiceCheck,
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
)
from architectural.models import ArchitecturalRequest
from assistant.models import OwnerQuestion
from correspondence.models import OwnerEmail
from documents.models import Document
from inspections.kinds import RULE_KINDS
from inspections.models import (
    InspectionPhotograph,
    InspectionPhotographWithdrawal,
    InspectionRound,
    Violation,
)
from ledger.models import (
    BankAccount,
    BankLine,
    BankReconciliation,
    BankStatement,
    VendorBill,
)
from onboarding.models import SheetRequest
from onboarding.rules import rule_of
from packets.models import BoardPacket
from reserves.models import ReservePlan
from tenancy.models import Association, Person, Unit, Vendor
from vendorportal.models import VendorSubmission

ThingKind = Literal[
    "bill",
    "bank_month",
    "bank_line",
    "named",
    "month",
    "year",
    "packet",
    "report",
    "close",
    "questionnaire",
    "email",
    "home",
    "entry",
    "transfer",
    "command",
    "inspection_rule",
    "inspection_round",
    "inspection_photograph",
    "violation",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "rule_sheet",
    "reserve_plan",
]
# The pages a thing is shown on by itself, or as the one subject of the
# page.
ThingPage = Literal[
    "bank",
    "trial-balance",
    "board-packet",
    "board-reports",
    "close",
    "questionnaire",
    "invoices",
    "vendor",
    "document",
    "inspections",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "rule_sheet",
    "reserve-plan",
]
# The kinds of rule an inspection holds a home to
# (docs/specs/m4-7-1-inspections.md, docs/specs/m4-7-3-three-more-kinds.md),
# as `inspections/kinds.py` has them.
RuleKind = Literal["lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox"]


class ThingTargetOut(Schema):
    """Where a thing is shown: a page, and what its address needs. Null
    for what it has not."""

    page: ThingPage
    association_id: UUID | None
    # Written YYYY-MM.
    period: str | None
    bank_account_id: UUID | None
    packet_id: UUID | None
    questionnaire_id: UUID | None
    email_id: UUID | None
    vendor_id: UUID | None
    document_id: UUID | None
    # For the page `inspections`: a round, a photograph in its round, or a
    # violation. With none of the three the target is the association's
    # rule lines.
    round_id: UUID | None
    photograph_id: UUID | None
    violation_id: UUID | None
    # For the page `owner_question`: a question an owner asked in the
    # portal.
    question_id: UUID | None
    # For the page `vendor_submission`: an invoice a vendor sent.
    submission_id: UUID | None
    # For the page `architectural_request`: a request to change a home.
    architectural_request_id: UUID | None
    # For the page `reserve-plan`: a reserve plan of an association.
    reserve_plan_id: UUID | None


class ThingOut(Schema):
    """What a call of a command names: a kind and a few values, and no
    sentence. A value the rule cannot read is null."""

    kind: ThingKind
    # For a decision on a proposal and for a limit set on a command, the
    # command it is about.
    command_name: str | None
    # A stored name: a vendor's, a lender's, a bank account's, a person's,
    # an agent's, an association's, the company's; a staff member's label,
    # and the email address of a login that was made or named; an email's
    # subject, an owner's email's among them; a document's title; a journal
    # entry's memo. For the kind `rule_sheet` the key of the group of rules a
    # call is of, as `onboarding/rules.py` has it: the page words it.
    name: str | None
    # The name a call gave a staff member, for `set_staff_name` alone, and
    # null for every other thing and for a call that removed the name.
    name_set: str | None = None
    # A unit's label.
    home: str | None
    invoice_number: str | None
    amount_cents: int | None
    day: datetime.date | None
    # A month, written YYYY-MM.
    period: str | None
    # A packet's version, or a reserve plan's.
    version: int | None
    # The kind of rule a rule line, a finding, a notice or a closing is
    # of, and null for every other thing.
    rule_kind: RuleKind | None = None
    # Where the thing is shown, or null: a thing that is one row among many
    # on its page has none.
    target: ThingTargetOut | None


@dataclass(frozen=True)
class Target:
    """A target as the rules make one."""

    page: str
    association_id: UUID | None = None
    period: str | None = None
    bank_account_id: UUID | None = None
    packet_id: UUID | None = None
    questionnaire_id: UUID | None = None
    email_id: UUID | None = None
    vendor_id: UUID | None = None
    document_id: UUID | None = None
    round_id: UUID | None = None
    photograph_id: UUID | None = None
    violation_id: UUID | None = None
    question_id: UUID | None = None
    submission_id: UUID | None = None
    architectural_request_id: UUID | None = None
    reserve_plan_id: UUID | None = None


@dataclass(frozen=True)
class Thing:
    """A thing as the rules make one."""

    kind: str
    command_name: str | None = None
    name: str | None = None
    name_set: str | None = None
    home: str | None = None
    invoice_number: str | None = None
    amount_cents: int | None = None
    day: datetime.date | None = None
    period: str | None = None
    version: int | None = None
    rule_kind: str | None = None
    target: Target | None = None

    def out(self) -> dict[str, Any]:
        """The thing as `ThingOut` is sent."""
        return dataclasses.asdict(self)

    def says_something(self) -> bool:
        """Whether the thing holds a value or a target. One that holds
        neither is not sent."""
        held = dataclasses.asdict(self)
        del held["kind"]
        return any(value is not None for value in held.values())


@dataclass(frozen=True)
class Call:
    """One call of a command: a proposal, or an audit entry."""

    command_name: str
    # As it was stored.
    payload: Any
    # The result stored for the call, where it made something; None for a
    # proposal, and for an entry no stored result names.
    result: Any = None
    # Whether the call was refused as not valid. Such a call names nothing.
    not_valid: bool = False


# --- What a payload holds, read by its type --------------------------------------

_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _value(held: Any, key: str) -> Any:
    """What a payload, or a result, holds under a key; None for one that
    is no object and for a key that is missing."""
    return held.get(key) if isinstance(held, dict) else None


def _text(held: Any, key: str) -> str | None:
    """A text, and None for anything else and for an empty one."""
    value = _value(held, key)
    return value if isinstance(value, str) and value != "" else None


def _id(held: Any, key: str) -> UUID | None:
    """An id as a payload stores one, and None for anything else: a number
    is no id, and neither is a text of another shape."""
    value = _value(held, key)
    if not isinstance(value, str) or not _ID.fullmatch(value):
        return None
    return UUID(value)


def _cents(held: Any, key: str) -> int | None:
    """A whole number of cents, and None for anything else."""
    value = _value(held, key)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _month(held: Any, key: str) -> str | None:
    """A month written YYYY-MM, and None for anything else."""
    value = _value(held, key)
    return value if isinstance(value, str) and _MONTH.fullmatch(value) else None


def _day(held: Any, key: str) -> datetime.date | None:
    """A day written YYYY-MM-DD, and None for anything else."""
    value = _value(held, key)
    if not isinstance(value, str) or not _DAY.fullmatch(value):
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def _month_of(first_day: datetime.date) -> str:
    """A month as it is written everywhere: YYYY-MM."""
    return first_day.isoformat()[:7]


# --- The rows the calls name, each table read once -----------------------------


def _read_associations(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row for row in Association.objects.filter(pk__in=ids).values_list("id")
    }


def _read_vendors(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in Vendor.objects.filter(pk__in=ids).values_list("id", "name")
    }


def _read_bills(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in VendorBill.objects.filter(pk__in=ids).values_list(
            "id", "vendor__name", "invoice_number", "amount_cents"
        )
    }


def _read_bank_accounts(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in BankAccount.objects.filter(pk__in=ids).values_list(
            "id", "name", "association_id"
        )
    }


def _read_statements(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The bank account's name and the month are read here, by a join.
    return {
        row[0]: row
        for row in BankStatement.objects.filter(pk__in=ids).values_list(
            "id",
            "bank_account__name",
            "bank_account_id",
            "association_id",
            "period__first_day",
        )
    }


def _read_bank_lines(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The line's statement, its bank account and its month are read here,
    # by a join.
    return {
        row[0]: row
        for row in BankLine.objects.filter(pk__in=ids).values_list(
            "id",
            "statement__bank_account__name",
            "statement__bank_account_id",
            "association_id",
            "statement__period__first_day",
            "posted_date",
            "amount_cents",
        )
    }


def _read_units(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in Unit.objects.filter(pk__in=ids).values_list("id", "label")
    }


def _read_people(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in Person.objects.filter(pk__in=ids).values_list("id", "full_name")
    }


def _read_staff(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # A row holds the id, the email and the label. The label is the one
    # rule's, `staff_label` of audit/api.py, which imports this module at
    # its head: so that module is imported here, inside the function, and
    # the rule is reached through it each time the staff are read.
    from audit import api as audit_api

    return {
        staff_id: (staff_id, email, audit_api.staff_label(name, email))
        for staff_id, email, name in StaffUser.objects.filter(pk__in=ids).values_list(
            "id", "email", "name"
        )
    }


def _read_questionnaires(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The home's label is read here, by a join.
    return {
        row[0]: row
        for row in LenderQuestionnaire.objects.filter(pk__in=ids).values_list(
            "id", "lender_name", "unit__label"
        )
    }


def _read_emails(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in InboundEmail.objects.filter(pk__in=ids).values_list("id", "subject")
    }


def _read_checks(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The check's email, with its subject, is read here, by a join, and
    # nothing a person entered.
    return {
        row[0]: row
        for row in InvoiceCheck.objects.filter(pk__in=ids).values_list(
            "id", "email_id", "email__subject"
        )
    }


def _read_owner_emails(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # An owner's email's subject and the day it was received, and nothing
    # of its text or of its sender's line.
    return {
        row[0]: row
        for row in OwnerEmail.objects.filter(pk__in=ids).values_list(
            "id", "subject", "received_date"
        )
    }


def _read_owner_questions(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The home's label, by a join, and the day it was asked; nothing of the
    # question's text, of a reply or of who asked.
    return {
        row[0]: row
        for row in OwnerQuestion.objects.filter(pk__in=ids).values_list(
            "id", "unit__label", "asked_on"
        )
    }


def _read_submissions(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The vendor's name, by a join, the number and the amount; nothing else
    # the vendor typed, and nothing of a return.
    return {
        row[0]: row
        for row in VendorSubmission.objects.filter(pk__in=ids).values_list(
            "id", "vendor__name", "invoice_number", "amount_cents"
        )
    }


def _read_architectural_requests(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The home's label, by a join, and the day it was sent; nothing of the
    # request's text or kind, of a decision or of who sent it.
    return {
        row[0]: row
        for row in ArchitecturalRequest.objects.filter(pk__in=ids).values_list(
            "id", "unit__label", "sent_on"
        )
    }


def _read_sheet_requests(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in SheetRequest.objects.filter(pk__in=ids).values_list(
            "id", "association_id"
        )
    }


def _read_packets(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The month's first day is read here, by a join.
    return {
        row[0]: row
        for row in BoardPacket.objects.filter(pk__in=ids).values_list(
            "id", "association_id", "version", "period__first_day"
        )
    }


def _read_reserve_plans(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The month's first day is read here, by a join.
    return {
        row[0]: row
        for row in ReservePlan.objects.filter(pk__in=ids).values_list(
            "id", "association_id", "name", "version", "period__first_day"
        )
    }


def _read_documents(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in Document.objects.filter(pk__in=ids).values_list(
            "id", "association_id", "title"
        )
    }


def _read_rounds(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in InspectionRound.objects.filter(pk__in=ids).values_list(
            "id", "association_id", "walked_on"
        )
    }


def _read_photographs(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The photograph's round, with its association and the day it was
    # walked, and its home's label are read here, by a join, and so is
    # whether the photograph was withdrawn.
    withdrawn = InspectionPhotographWithdrawal.objects.filter(
        photograph_id=OuterRef("pk")
    )
    return {
        row[0]: row
        for row in InspectionPhotograph.objects.filter(pk__in=ids)
        .annotate(withdrawn=Exists(withdrawn))
        .values_list(
            "id",
            "round_id",
            "round__association_id",
            "round__walked_on",
            "unit__label",
            "withdrawn",
        )
    }


def _read_violations(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The home's label is read here, by a join.
    return {
        row[0]: row
        for row in Violation.objects.filter(pk__in=ids).values_list(
            "id", "association_id", "kind", "unit__label"
        )
    }


def _read_reconciliations(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The reconciliation's statement's bank account, with its name, and the
    # statement's month are read here, by a join.
    return {
        row[0]: row
        for row in BankReconciliation.objects.filter(pk__in=ids).values_list(
            "id",
            "statement__bank_account__name",
            "statement__bank_account_id",
            "association_id",
            "statement__period__first_day",
        )
    }


def _read_answer_sheets(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The sheet's questionnaire, with its lender's name and its home's
    # label, is read here, by a join.
    return {
        row[0]: row
        for row in QuestionnaireAnswerSheet.objects.filter(pk__in=ids).values_list(
            "id",
            "questionnaire_id",
            "questionnaire__lender_name",
            "questionnaire__unit__label",
        )
    }


# One statement for a table, whatever the number of rows asked for.
_TABLES: dict[str, Callable[[set[UUID]], dict[UUID, tuple[Any, ...]]]] = {
    "association": _read_associations,
    "vendor": _read_vendors,
    "bill": _read_bills,
    "bank_account": _read_bank_accounts,
    "statement": _read_statements,
    "bank_line": _read_bank_lines,
    "unit": _read_units,
    "person": _read_people,
    "staff": _read_staff,
    "questionnaire": _read_questionnaires,
    "email": _read_emails,
    "packet": _read_packets,
    "document": _read_documents,
    "reconciliation": _read_reconciliations,
    "answer_sheet": _read_answer_sheets,
    "round": _read_rounds,
    "photograph": _read_photographs,
    "violation": _read_violations,
    "owner_email": _read_owner_emails,
    "owner_question": _read_owner_questions,
    "submission": _read_submissions,
    "architectural_request": _read_architectural_requests,
    "sheet_request": _read_sheet_requests,
    "reserve_plan": _read_reserve_plans,
    "invoice_check": _read_checks,
}


class _Rows:
    """The rows the calls name. The rules are asked twice: first each says
    which rows it wants, and is answered None for every one; then each
    table that was asked for is read with one statement, and the rules are
    asked again and answered with the rows that were found."""

    def __init__(self) -> None:
        self._wanted: dict[str, set[UUID]] = {table: set() for table in _TABLES}
        self._found: dict[str, dict[UUID, tuple[Any, ...]]] | None = None

    def row(self, table: str, row_id: UUID | None) -> tuple[Any, ...] | None:
        """The row of a table with that id, or None: for no id, for a row
        that was not found inside the fence, and while the rules are still
        being asked what they want."""
        if row_id is None:
            return None
        if self._found is None:
            self._wanted[table].add(row_id)
            return None
        return self._found[table].get(row_id)

    def read(self) -> None:
        """Read every table that was asked for, each with one statement."""
        self._found = {
            table: _TABLES[table](wanted) if wanted else {}
            for table, wanted in self._wanted.items()
        }


# --- The rules ---------------------------------------------------------------------

Rule = Callable[[Call, _Rows], Thing]


def _record_vendor_invoice(call: Call, rows: _Rows) -> Thing:
    vendor = rows.row("vendor", _id(call.payload, "vendor_id"))
    return Thing(
        "bill",
        name=None if vendor is None else vendor[1],
        invoice_number=_text(call.payload, "invoice_number"),
        amount_cents=_cents(call.payload, "amount_cents"),
    )


def _a_bill(call: Call, rows: _Rows) -> Thing:
    """The bill the payload names, read: its vendor's name, its number and
    its amount. A bill has no page of its own."""
    bill = rows.row("bill", _id(call.payload, "bill_id"))
    if bill is None:
        return Thing("bill")
    _, vendor_name, invoice_number, amount_cents = bill
    return Thing(
        "bill",
        name=vendor_name,
        invoice_number=invoice_number,
        amount_cents=amount_cents,
    )


def _a_bill_due_day(call: Call, rows: _Rows) -> Thing:
    """The bill the payload names, read as `_a_bill` reads it, and the day
    the call gives it, the payload's `due_date`
    (docs/specs/w1-when-it-is-due.md). So two due days recorded for one
    bill read apart, by their days. A bill has no page of its own."""
    bill = rows.row("bill", _id(call.payload, "bill_id"))
    day = _day(call.payload, "due_date")
    if bill is None:
        return Thing("bill", day=day)
    _, vendor_name, invoice_number, amount_cents = bill
    return Thing(
        "bill",
        name=vendor_name,
        invoice_number=invoice_number,
        amount_cents=amount_cents,
        day=day,
    )


def _import_bank_statement(call: Call, rows: _Rows) -> Thing:
    account_id = _id(call.payload, "bank_account_id")
    account = rows.row("bank_account", account_id)
    period = _month(call.payload, "period")
    if account is None:
        return Thing("bank_month", period=period)
    _, name, association_id = account
    return Thing(
        "bank_month",
        name=name,
        period=period,
        target=Target(
            "bank",
            association_id=association_id,
            bank_account_id=account_id,
            period=period,
        ),
    )


def _a_statement(call: Call, rows: _Rows) -> Thing:
    """The statement the payload names, read: its bank account's name and
    its month."""
    statement = rows.row("statement", _id(call.payload, "statement_id"))
    if statement is None:
        return Thing("bank_month")
    _, name, account_id, association_id, first_day = statement
    period = _month_of(first_day)
    return Thing(
        "bank_month",
        name=name,
        period=period,
        target=Target(
            "bank",
            association_id=association_id,
            bank_account_id=account_id,
            period=period,
        ),
    )


def _a_reconciliation(call: Call, rows: _Rows) -> Thing:
    """The reconciliation the payload names, read: its statement's bank
    account's name and its statement's month
    (docs/specs/r1-who-checked-and-what-was-sent.md). So a review reads as
    the entry of the reconciliation itself reads, and the two are told
    apart by their phrase."""
    reconciliation = rows.row("reconciliation", _id(call.payload, "reconciliation_id"))
    if reconciliation is None:
        return Thing("bank_month")
    _, name, account_id, association_id, first_day = reconciliation
    period = _month_of(first_day)
    return Thing(
        "bank_month",
        name=name,
        period=period,
        target=Target(
            "bank",
            association_id=association_id,
            bank_account_id=account_id,
            period=period,
        ),
    )


def _a_bank_line(call: Call, rows: _Rows) -> Thing:
    """The line the payload names, read: its statement's bank account's
    name, and the line's day and amount."""
    line = rows.row("bank_line", _id(call.payload, "bank_line_id"))
    if line is None:
        return Thing("bank_line")
    _, name, account_id, association_id, first_day, posted_date, amount_cents = line
    return Thing(
        "bank_line",
        name=name,
        amount_cents=amount_cents,
        day=posted_date,
        target=Target(
            "bank",
            association_id=association_id,
            bank_account_id=account_id,
            period=_month_of(first_day),
        ),
    )


def _open_bank_account(call: Call, rows: _Rows) -> Thing:
    account_id = _id(call.result, "bank_account_id")
    account = rows.row("bank_account", account_id)
    return Thing(
        "named",
        name=_text(call.payload, "name"),
        # The account the result names, and no month.
        target=None
        if account is None
        else Target("bank", association_id=account[2], bank_account_id=account_id),
    )


def _association_of(call: Call, rows: _Rows) -> UUID | None:
    """The association a payload names, where the reading found it."""
    association_id = _id(call.payload, "association_id")
    return None if rows.row("association", association_id) is None else association_id


def _close_period(call: Call, rows: _Rows) -> Thing:
    period = _month(call.payload, "period")
    association_id = _association_of(call, rows)
    return Thing(
        "month",
        period=period,
        target=None
        if association_id is None or period is None
        else Target("trial-balance", association_id=association_id, period=period),
    )


def _a_first_month(call: Call, rows: _Rows) -> Thing:
    return Thing("month", period=_month(call.payload, "first_period"))


def _adopt_budget(call: Call, rows: _Rows) -> Thing:
    return Thing("year", period=_month(call.payload, "first_month"))


def _close_fiscal_year(call: Call, rows: _Rows) -> Thing:
    return Thing("year", period=_month(call.payload, "fiscal_year"))


def _make_board_packet(call: Call, rows: _Rows) -> Thing:
    packet_id = _id(call.result, "board_packet_id")
    packet = rows.row("packet", packet_id)
    period = _month(call.payload, "period")
    if packet is None:
        return Thing("packet", period=period)
    # The version is the one of the packet the result names, as it was read.
    _, association_id, version, _ = packet
    return Thing(
        "packet",
        period=period,
        version=version,
        target=Target(
            "board-packet", association_id=association_id, packet_id=packet_id
        ),
    )


def _save_reserve_plan(call: Call, rows: _Rows) -> Thing:
    """The plan the result names, read. A call that made none is named by
    what its payload gives: the name and the month
    (docs/specs/f1-reserve-fund-planner.md)."""
    plan_id = _id(call.result, "reserve_plan_id")
    plan = rows.row("reserve_plan", plan_id)
    if plan is None:
        return Thing(
            "reserve_plan",
            name=_text(call.payload, "name"),
            period=_month(call.payload, "period"),
        )
    _, association_id, name, version, first_day = plan
    return Thing(
        "reserve_plan",
        name=name,
        period=_month_of(first_day),
        version=version,
        target=Target(
            "reserve-plan", association_id=association_id, reserve_plan_id=plan_id
        ),
    )


def _a_packet(call: Call, rows: _Rows) -> Thing:
    """The packet the payload names, read: its month and its version
    (docs/specs/r1-who-checked-and-what-was-sent.md). A record that a
    packet was given and one that its review was ratified both name the
    packet, and are told apart by their phrase."""
    packet_id = _id(call.payload, "board_packet_id")
    packet = rows.row("packet", packet_id)
    if packet is None:
        return Thing("packet")
    _, association_id, version, first_day = packet
    return Thing(
        "packet",
        period=_month_of(first_day),
        version=version,
        target=Target(
            "board-packet", association_id=association_id, packet_id=packet_id
        ),
    )


def _log_board_report_draft(call: Call, rows: _Rows) -> Thing:
    period = _month(call.payload, "period")
    association_id = _association_of(call, rows)
    return Thing(
        "report",
        period=period,
        target=None
        if association_id is None or period is None
        else Target("board-reports", association_id=association_id, period=period),
    )


def _log_close_preparation(call: Call, rows: _Rows) -> Thing:
    association_id = _association_of(call, rows)
    return Thing(
        "close",
        period=_month(call.payload, "period"),
        target=None
        if association_id is None
        else Target("close", association_id=association_id),
    )


def _receive_lender_questionnaire(call: Call, rows: _Rows) -> Thing:
    unit = rows.row("unit", _id(call.payload, "unit_id"))
    questionnaire_id = _id(call.result, "questionnaire_id")
    return Thing(
        "questionnaire",
        name=_text(call.payload, "lender_name"),
        home=None if unit is None else unit[1],
        target=None
        if rows.row("questionnaire", questionnaire_id) is None
        else Target("questionnaire", questionnaire_id=questionnaire_id),
    )


def _a_questionnaire(call: Call, rows: _Rows) -> Thing:
    """The questionnaire the payload names, read: its lender's name and
    its home's label."""
    questionnaire_id = _id(call.payload, "questionnaire_id")
    questionnaire = rows.row("questionnaire", questionnaire_id)
    if questionnaire is None:
        return Thing("questionnaire")
    _, lender_name, label = questionnaire
    return Thing(
        "questionnaire",
        name=lender_name,
        home=label,
        target=Target("questionnaire", questionnaire_id=questionnaire_id),
    )


def _an_answer_sheet(call: Call, rows: _Rows) -> Thing:
    """The answer sheet the payload names, read: its questionnaire's
    lender's name and that questionnaire's home's label
    (docs/specs/r1-who-checked-and-what-was-sent.md). The target is the
    sheet's questionnaire, as it was read."""
    sheet = rows.row("answer_sheet", _id(call.payload, "answer_sheet_id"))
    if sheet is None:
        return Thing("questionnaire")
    _, questionnaire_id, lender_name, label = sheet
    return Thing(
        "questionnaire",
        name=lender_name,
        home=label,
        target=Target("questionnaire", questionnaire_id=questionnaire_id),
    )


def _receive_invoice_email(call: Call, rows: _Rows) -> Thing:
    email_id = _id(call.result, "email_id")
    return Thing(
        "email",
        name=_text(call.payload, "subject"),
        target=None
        if rows.row("email", email_id) is None
        else Target("invoices", email_id=email_id),
    )


def _an_email(call: Call, rows: _Rows) -> Thing:
    """The email the payload names as `email_id`, read: its subject. For
    two emails a person called different it is the one that was open; the
    other's id stays in the payload."""
    email_id = _id(call.payload, "email_id")
    email = rows.row("email", email_id)
    if email is None:
        return Thing("email")
    # An email with no subject has its target and no name.
    return Thing(
        "email", name=email[1] or None, target=Target("invoices", email_id=email_id)
    )


def _a_check(call: Call, rows: _Rows) -> Thing:
    """The email of the check the payload names, read: its subject, as for
    the inbox's other commands."""
    check = rows.row("invoice_check", _id(call.payload, "check_id"))
    if check is None:
        return Thing("email")
    _, email_id, subject = check
    return Thing(
        "email", name=subject or None, target=Target("invoices", email_id=email_id)
    )


def _receive_owner_email(call: Call, rows: _Rows) -> Thing:
    """An owner's email that was taken in: the subject and the received
    day the call was sent, and the email's own address where the call made
    one. Nothing of its text or of its sender's line."""
    email_id = _id(call.result, "email_id")
    return Thing(
        "owner_email",
        name=_text(call.payload, "subject") or None,
        day=_day(call.payload, "received_date"),
        target=None
        if rows.row("owner_email", email_id) is None
        else Target("owner_email", email_id=email_id),
    )


def _an_owner_email(call: Call, rows: _Rows) -> Thing:
    """The owner's email the payload names as `email_id`, read: its subject
    and its received day. A finalized reply's call, a setting aside's and
    the record of the Owner reply agent's draft name their email, and
    nothing of an answer, a letter, a note, a point or a reason."""
    email_id = _id(call.payload, "email_id")
    email = rows.row("owner_email", email_id)
    if email is None:
        return Thing("owner_email")
    # An email with no subject has its day and its target and no name.
    return Thing(
        "owner_email",
        name=email[1] or None,
        day=email[2],
        target=Target("owner_email", email_id=email_id),
    )


def _ask_owner_question(call: Call, rows: _Rows) -> Thing:
    """A question an owner asked: the home the payload names, read, and the
    question's day and its own address where the call stored one. Nothing
    of its text or of the login that asked."""
    question_id = _id(call.result, "question_id")
    question = rows.row("owner_question", question_id)
    if question is not None:
        return _question_thing(question)
    unit = rows.row("unit", _id(call.payload, "unit_id"))
    return Thing("owner_question", home=None if unit is None else unit[1])


def _an_owner_question(call: Call, rows: _Rows) -> Thing:
    """The question the payload names, read: its home and its day. A
    reply's text is in the payload and is not named."""
    question = rows.row("owner_question", _id(call.payload, "question_id"))
    return Thing("owner_question") if question is None else _question_thing(question)


def _question_thing(question: tuple[Any, ...]) -> Thing:
    question_id, home, asked_on = question
    return Thing(
        "owner_question",
        home=home,
        day=asked_on,
        target=Target("owner_question", question_id=question_id),
    )


def _submit_vendor_invoice(call: Call, rows: _Rows) -> Thing:
    """An invoice a vendor sent: read where the call stored one, and else
    the number and the amount of the payload. The association's name and
    what it was for are in the payload and are not named."""
    submission = rows.row("submission", _id(call.result, "submission_id"))
    if submission is not None:
        return _submission_thing(submission)
    return Thing(
        "vendor_submission",
        invoice_number=_text(call.payload, "invoice_number"),
        amount_cents=_cents(call.payload, "amount_cents"),
    )


def _a_submission(call: Call, rows: _Rows) -> Thing:
    """The submission the payload names, read. The reason of a return is in
    the payload and is not named."""
    submission = rows.row("submission", _id(call.payload, "submission_id"))
    return (
        Thing("vendor_submission")
        if submission is None
        else _submission_thing(submission)
    )


def _submission_thing(submission: tuple[Any, ...]) -> Thing:
    submission_id, vendor_name, invoice_number, amount_cents = submission
    return Thing(
        "vendor_submission",
        name=vendor_name,
        invoice_number=invoice_number,
        amount_cents=amount_cents,
        target=Target("vendor_submission", submission_id=submission_id),
    )


def _submit_architectural_request(call: Call, rows: _Rows) -> Thing:
    """A request an owner sent: the request's home, day and own address
    where the call stored one, and else the home the payload names, read.
    Nothing of its text or of the login that sent it."""
    request = rows.row("architectural_request", _id(call.result, "request_id"))
    if request is not None:
        return _request_thing(request)
    unit = rows.row("unit", _id(call.payload, "unit_id"))
    return Thing("architectural_request", home=None if unit is None else unit[1])


def _an_architectural_request(call: Call, rows: _Rows) -> Thing:
    """The request the payload names, read: its home and the day it was
    sent. The day to decide by, what was decided with its text, and what the
    agent read with its quotations, are in the payload and are not named."""
    request = rows.row("architectural_request", _id(call.payload, "request_id"))
    return (
        Thing("architectural_request") if request is None else _request_thing(request)
    )


def _request_thing(request: tuple[Any, ...]) -> Thing:
    request_id, home, sent_on = request
    return Thing(
        "architectural_request",
        home=home,
        day=sent_on,
        target=Target("architectural_request", architectural_request_id=request_id),
    )


def _sheet_thing(association_id: UUID | None, group: str | None = None) -> Thing:
    return Thing(
        "rule_sheet",
        name=group,
        target=None
        if association_id is None
        else Target("rule_sheet", association_id=association_id),
    )


def _a_rule_sheet(call: Call, rows: _Rows) -> Thing:
    """The rule sheet of the association the payload names."""
    return _sheet_thing(_association_of(call, rows))


def _record_association_rules(call: Call, rows: _Rows) -> Thing:
    """The rule sheet of the association the payload names, and the group
    its rules are of, by the first of them: all of a call are of one. No
    rule's value and no sentence of a document is named."""
    rules = _value(call.payload, "rules")
    first = rules[0] if isinstance(rules, list) and rules else None
    rule = rule_of(_text(first, "rule"))
    return _sheet_thing(
        _association_of(call, rows), None if rule is None else rule.group
    )


def _log_sheet_reading(call: Call, rows: _Rows) -> Thing:
    """The rule sheet of the association whose documents the request the
    payload names asks to be read. What was read in them, with its
    sentences, is in the payload and is not named."""
    request = rows.row("sheet_request", _id(call.payload, "request_id"))
    return _sheet_thing(None if request is None else request[1])


def _create_vendor(call: Call, rows: _Rows) -> Thing:
    vendor_id = _id(call.result, "vendor_id")
    return Thing(
        "named",
        name=_text(call.payload, "name"),
        target=None
        if rows.row("vendor", vendor_id) is None
        else Target("vendor", vendor_id=vendor_id),
    )


def _a_vendor(call: Call, rows: _Rows) -> Thing:
    """The vendor the payload names, read: its name as it is today."""
    vendor_id = _id(call.payload, "vendor_id")
    vendor = rows.row("vendor", vendor_id)
    if vendor is None:
        return Thing("named")
    return Thing("named", name=vendor[1], target=Target("vendor", vendor_id=vendor_id))


def _record_document(call: Call, rows: _Rows) -> Thing:
    document_id = _id(call.result, "document_id")
    document = rows.row("document", document_id)
    return Thing(
        "named",
        name=_text(call.payload, "title"),
        target=None
        if document is None
        else Target("document", association_id=document[1], document_id=document_id),
    )


def _create_unit(call: Call, rows: _Rows) -> Thing:
    return Thing("home", home=_text(call.payload, "label"))


def _a_unit(call: Call, rows: _Rows) -> Thing:
    """The unit the payload names, read: its label."""
    unit = rows.row("unit", _id(call.payload, "unit_id"))
    return Thing("home", home=None if unit is None else unit[1])


def _a_unit_and_an_amount(call: Call, rows: _Rows) -> Thing:
    unit = rows.row("unit", _id(call.payload, "unit_id"))
    return Thing(
        "home",
        home=None if unit is None else unit[1],
        amount_cents=_cents(call.payload, "amount_cents"),
    )


def _create_person(call: Call, rows: _Rows) -> Thing:
    return Thing("named", name=_text(call.payload, "full_name"))


def _a_person(call: Call, rows: _Rows) -> Thing:
    """The person the payload names, read: their name."""
    person = rows.row("person", _id(call.payload, "person_id"))
    return Thing("named", name=None if person is None else person[1])


def _a_name(call: Call, rows: _Rows) -> Thing:
    return Thing("named", name=_text(call.payload, "name"))


def _assign_staff(call: Call, rows: _Rows) -> Thing:
    """The staff member the payload names, read: their label of today."""
    staff = rows.row("staff", _id(call.payload, "staff_user_id"))
    return Thing("named", name=None if staff is None else staff[2])


def _create_staff(call: Call, rows: _Rows) -> Thing:
    # The login that was made, by the email of the payload.
    return Thing("named", name=_text(call.payload, "email"))


def _set_staff_name(call: Call, rows: _Rows) -> Thing:
    """The staff member the payload names, read, by the email address: it
    is what a login is known by and no command changes it, so an entry
    names the person the same way on any day. And the name that call set,
    from its payload, so that the log shows every name a person has had; a
    call that removed the name has none. A staff member is one row among
    many on the Staff page, and has no target."""
    staff = rows.row("staff", _id(call.payload, "staff_user_id"))
    return Thing(
        "named",
        name=None if staff is None else staff[1],
        name_set=_text(call.payload, "name"),
    )


def _a_journal_entry(call: Call, rows: _Rows) -> Thing:
    return Thing(
        "entry",
        name=_text(call.payload, "memo"),
        day=_day(call.payload, "entry_date"),
    )


def _transfer_between_funds(call: Call, rows: _Rows) -> Thing:
    return Thing(
        "transfer",
        amount_cents=_cents(call.payload, "amount_cents"),
        day=_day(call.payload, "transfer_date"),
    )


def _rule_kind(held: Any) -> str | None:
    """A kind of rule as a payload stores one, and None for anything
    else."""
    value = _text(held, "kind")
    return value if value in RULE_KINDS else None


def _an_inspection_target(photograph: tuple[Any, ...]) -> Target | None:
    """Where a photograph that was read is shown: in its round. A
    photograph that was withdrawn is shown nowhere."""
    photograph_id, round_id, association_id, _, _, withdrawn = photograph
    if withdrawn:
        return None
    return Target(
        "inspections",
        association_id=association_id,
        round_id=round_id,
        photograph_id=photograph_id,
    )


def _record_inspection_rule(call: Call, rows: _Rows) -> Thing:
    """The kind the payload names and the title of the document it cites,
    read (docs/specs/m4-7-1-inspections.md). The target is the
    association's rule lines: a line is one row among them, and two lines
    of one kind and one document read alike."""
    document = rows.row("document", _id(call.payload, "document_id"))
    association_id = _association_of(call, rows)
    return Thing(
        "inspection_rule",
        rule_kind=_rule_kind(call.payload),
        name=None if document is None else document[2],
        target=None
        if association_id is None
        else Target("inspections", association_id=association_id),
    )


def _start_inspection_round(call: Call, rows: _Rows) -> Thing:
    round_id = _id(call.result, "round_id")
    walked = rows.row("round", round_id)
    return Thing(
        "inspection_round",
        day=_day(call.payload, "walked_on"),
        # The round the result names, as it was read.
        target=None
        if walked is None
        else Target("inspections", association_id=walked[1], round_id=round_id),
    )


def _add_inspection_photograph(call: Call, rows: _Rows) -> Thing:
    """The home and the round the payload names, read: the home's label
    and the day the round was walked. The target is the photograph the
    result names, in its round, and nothing once that photograph was
    withdrawn; for a call with no result, one the handler refused, it is
    the round."""
    unit = rows.row("unit", _id(call.payload, "unit_id"))
    round_id = _id(call.payload, "round_id")
    walked = rows.row("round", round_id)
    photograph_id = _id(call.result, "photograph_id")
    photograph = rows.row("photograph", photograph_id)
    target = None
    if photograph is not None:
        target = _an_inspection_target(photograph)
    elif photograph_id is None and walked is not None:
        target = Target("inspections", association_id=walked[1], round_id=round_id)
    return Thing(
        "inspection_photograph",
        home=None if unit is None else unit[1],
        day=None if walked is None else walked[2],
        target=target,
    )


def _withdraw_inspection_photograph(call: Call, rows: _Rows) -> Thing:
    """The photograph the payload names, read: its home's label and the
    day its round was walked. A photograph that is withdrawn, or is to be,
    is shown nowhere: the thing has no target."""
    photograph = rows.row("photograph", _id(call.payload, "photograph_id"))
    if photograph is None:
        return Thing("inspection_photograph")
    return Thing("inspection_photograph", home=photograph[4], day=photograph[3])


def _record_inspection_finding(call: Call, rows: _Rows) -> Thing:
    """The kind the payload names, and the photograph it names, read: its
    home's label and the day its round was walked. The target is the
    violation the result names, for an entry that was carried out, and
    the photograph in its round for a call with no result: a proposal,
    which is decided there."""
    photograph = rows.row("photograph", _id(call.payload, "photograph_id"))
    violation_id = _id(call.result, "violation_id")
    violation = rows.row("violation", violation_id)
    target = None
    if violation is not None:
        target = Target(
            "inspections", association_id=violation[1], violation_id=violation_id
        )
    elif violation_id is None and photograph is not None:
        target = _an_inspection_target(photograph)
    return Thing(
        "violation",
        rule_kind=_rule_kind(call.payload),
        home=None if photograph is None else photograph[4],
        day=None if photograph is None else photograph[3],
        target=target,
    )


def _a_violation(call: Call, rows: _Rows) -> Thing:
    """The violation the payload names, read: its kind and its home's
    label. A closing names it so, and is told apart from a notice by its
    phrase."""
    violation_id = _id(call.payload, "violation_id")
    violation = rows.row("violation", violation_id)
    if violation is None:
        return Thing("violation")
    _, association_id, kind, label = violation
    return Thing(
        "violation",
        rule_kind=kind,
        home=label,
        target=Target(
            "inspections", association_id=association_id, violation_id=violation_id
        ),
    )


def _make_violation_notice(call: Call, rows: _Rows) -> Thing:
    """The violation the payload names, read as `_a_violation` reads it,
    and the day the notice carries, the payload's `notice_date`. So two
    notices of one violation read apart, by their days."""
    thing = _a_violation(call, rows)
    return dataclasses.replace(thing, day=_day(call.payload, "notice_date"))


def _a_photograph(call: Call, rows: _Rows) -> Thing:
    """The photograph the payload names, read: its home's label and the
    day its round was walked (docs/specs/m4-7-2-photograph-reading.md).
    The record of a reading and a person's look name it so, and are told
    apart by their phrases. The target is the photograph in its round, and
    nothing once that photograph was withdrawn."""
    photograph = rows.row("photograph", _id(call.payload, "photograph_id"))
    if photograph is None:
        return Thing("inspection_photograph")
    return Thing(
        "inspection_photograph",
        home=photograph[4],
        day=photograph[3],
        target=_an_inspection_target(photograph),
    )


def _set_autonomy_level(call: Call, rows: _Rows) -> Thing:
    return Thing("command", command_name=_text(call.payload, "command_name"))


def _set_spend_cap(call: Call, rows: _Rows) -> Thing:
    return Thing(
        "command",
        command_name=_text(call.payload, "command_name"),
        amount_cents=_cents(call.payload, "cap_cents"),
    )


# A decision on a proposal names what the proposal's own command names: its
# rule is the rule of that command, asked for the proposal's stored payload.
DECISIONS = frozenset({"approve_proposal", "reject_proposal"})

# The rule of every command that names something by itself, the four names
# written outside the action layer among them. Whoever adds a command adds
# its rule here, or lists it in NO_THING; a test holds the two, with
# DECISIONS, to the registry and to the four names.
RULES: dict[str, Rule] = {
    "record_vendor_invoice": _record_vendor_invoice,
    "approve_vendor_bill": _a_bill,
    "pay_vendor_bill": _a_bill,
    "record_vendor_bill_due_day": _a_bill_due_day,
    "import_bank_statement": _import_bank_statement,
    "match_bank_statement": _a_statement,
    "reconcile_bank_account": _a_statement,
    "review_bank_reconciliation": _a_reconciliation,
    "match_bank_line": _a_bank_line,
    "record_bank_item": _a_bank_line,
    "open_bank_account": _open_bank_account,
    "close_period": _close_period,
    "set_up_ledger": _a_first_month,
    "open_next_year": _a_first_month,
    "adopt_budget": _adopt_budget,
    "close_fiscal_year": _close_fiscal_year,
    "make_board_packet": _make_board_packet,
    "save_reserve_plan": _save_reserve_plan,
    "record_packet_given": _a_packet,
    "record_packet_ratified": _a_packet,
    "log_board_report_draft": _log_board_report_draft,
    "log_close_preparation": _log_close_preparation,
    "receive_lender_questionnaire": _receive_lender_questionnaire,
    "finalize_lender_questionnaire": _a_questionnaire,
    "record_answer_sheet_sent": _an_answer_sheet,
    "log_questionnaire_draft": _a_questionnaire,
    "receive_invoice_email": _receive_invoice_email,
    "log_invoice_coding": _an_email,
    "mark_email_recorded": _an_email,
    "mark_email_set_aside": _an_email,
    "mark_emails_different": _an_email,
    "check_invoice_coding": _an_email,
    "settle_invoice_check": _a_check,
    "report_invoice_mistake": _an_email,
    "create_vendor": _create_vendor,
    "update_vendor": _a_vendor,
    "record_vendor_tax_form": _a_vendor,
    "record_vendor_insurance": _a_vendor,
    "record_insurance_certificate": _a_vendor,
    "record_vendor_license": _a_vendor,
    "record_document": _record_document,
    "create_unit": _create_unit,
    "set_ownership": _a_unit,
    "set_residency": _a_unit,
    "bill_assessment": _a_unit_and_an_amount,
    "record_owner_payment": _a_unit_and_an_amount,
    "create_person": _create_person,
    "set_board_seat": _a_person,
    "invite_owner": _a_person,
    "set_portal_access": _a_person,
    "take_portal_link": _a_person,
    "activate_portal_login": _a_person,
    "invite_vendor": _a_vendor,
    "set_vendor_portal_access": _a_vendor,
    "take_vendor_link": _a_vendor,
    "activate_vendor_login": _a_vendor,
    "create_association": _a_name,
    "bootstrap_company": _a_name,
    "create_agent": _a_name,
    "assign_staff": _assign_staff,
    "create_staff": _create_staff,
    "set_staff_name": _set_staff_name,
    "post_journal_entry": _a_journal_entry,
    "reverse_journal_entry": _a_journal_entry,
    "transfer_between_funds": _transfer_between_funds,
    "set_autonomy_level": _set_autonomy_level,
    "set_spend_cap": _set_spend_cap,
    "record_inspection_rule": _record_inspection_rule,
    "start_inspection_round": _start_inspection_round,
    "add_inspection_photograph": _add_inspection_photograph,
    "withdraw_inspection_photograph": _withdraw_inspection_photograph,
    "record_inspection_finding": _record_inspection_finding,
    "make_violation_notice": _make_violation_notice,
    "close_violation": _a_violation,
    "log_photograph_reading": _a_photograph,
    "log_closing_proposal": _a_violation,
    "record_photograph_looked_at": _a_photograph,
    "receive_owner_email": _receive_owner_email,
    "finalize_owner_reply": _an_owner_email,
    "set_owner_email_aside": _an_owner_email,
    "log_owner_reply_draft": _an_owner_email,
    "ask_owner_question": _ask_owner_question,
    "ask_for_a_person": _an_owner_question,
    "log_assistant_reading": _an_owner_question,
    "post_assistant_answer": _an_owner_question,
    "reply_to_owner_question": _an_owner_question,
    "close_owner_question": _an_owner_question,
    "submit_vendor_invoice": _submit_vendor_invoice,
    "return_vendor_submission": _a_submission,
    "submit_architectural_request": _submit_architectural_request,
    "log_architectural_reading": _an_architectural_request,
    "record_architectural_decide_by_day": _an_architectural_request,
    "decide_architectural_request": _an_architectural_request,
    "request_sheet_reading": _a_rule_sheet,
    "record_association_rules": _record_association_rules,
    "log_sheet_reading": _log_sheet_reading,
}

# The commands whose call names nothing: a row of such a call shows its
# phrase alone. What insurance is required is the company's own, of every
# vendor alike, and its phrase says enough. `test_spend` is registered only
# where the tests run.
NO_THING = frozenset({"set_liability_requirement", "test_spend"})


def _asked(call: Call, rows: _Rows) -> Thing | None:
    """What one call names by its own rule, or None: for a command with no
    rule, and for a thing that holds neither a value nor a target."""
    rule = RULES.get(call.command_name)
    if rule is None:
        return None
    thing = rule(call, rows)
    return thing if thing.says_something() else None


def things_of(calls: Sequence[Call]) -> list[Thing | None]:
    """What each of these calls names, in their order: a thing, or None
    for a call that names nothing. The rows of each table are read once
    for all the calls together."""
    # The proposals the decisions name, read with one statement. A
    # decision is then asked about as the call its proposal stored: the
    # proposal's command and payload and, for an approval, the stored
    # command's own result inside the approval's.
    decided = {
        proposal_id
        for call in calls
        if call.command_name in DECISIONS and not call.not_valid
        for proposal_id in [_id(call.payload, "proposal_id")]
        if proposal_id is not None
    }
    proposals: dict[UUID, tuple[str, Any]] = (
        {
            proposal_id: (command_name, payload)
            for proposal_id, command_name, payload in Proposal.objects.filter(
                pk__in=decided
            ).values_list("id", "command_name", "payload")
        }
        if decided
        else {}
    )

    def stored(call: Call) -> Call | None:
        """The call a decision's proposal stored, or None for a proposal
        that was not read."""
        proposal_id = _id(call.payload, "proposal_id")
        found = None if proposal_id is None else proposals.get(proposal_id)
        if found is None:
            return None
        command_name, payload = found
        inner = _value(call.result, "result")
        return Call(
            command_name,
            payload,
            result=inner if call.command_name == "approve_proposal" else None,
        )

    def named(call: Call, rows: _Rows) -> Thing | None:
        if call.not_valid:
            return None
        if call.command_name not in DECISIONS:
            return _asked(call, rows)
        of_proposal = stored(call)
        if of_proposal is None:
            return None
        thing = _asked(of_proposal, rows)
        if thing is None:
            # The proposal's command names nothing: the command stands alone.
            return Thing("command", command_name=of_proposal.command_name)
        return dataclasses.replace(thing, command_name=of_proposal.command_name)

    rows = _Rows()
    # First what each rule wants, then the tables, then the things.
    for call in calls:
        named(call, rows)
    rows.read()
    return [named(call, rows) for call in calls]
