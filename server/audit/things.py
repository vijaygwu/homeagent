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
reconciliations and the answer sheets. A statement's month and a bank
line's statement are read in the statement that reads the row, by a join,
and so are a reconciliation's bank account and month, a packet's month and
an answer sheet's questionnaire with its lender and its home.

This module reads. At its head it imports models and nothing of an API;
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

from ninja import Schema

from accounts.models import StaffUser
from actions.models import Proposal
from agents.models import InboundEmail, LenderQuestionnaire, QuestionnaireAnswerSheet
from documents.models import Document
from ledger.models import (
    BankAccount,
    BankLine,
    BankReconciliation,
    BankStatement,
    VendorBill,
)
from packets.models import BoardPacket
from tenancy.models import Association, Person, Unit, Vendor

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
]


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
    # subject; a document's title; a journal entry's memo.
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
    # A packet's version.
    version: int | None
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


def _read_packets(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    # The month's first day is read here, by a join.
    return {
        row[0]: row
        for row in BoardPacket.objects.filter(pk__in=ids).values_list(
            "id", "association_id", "version", "period__first_day"
        )
    }


def _read_documents(ids: set[UUID]) -> dict[UUID, tuple[Any, ...]]:
    return {
        row[0]: row
        for row in Document.objects.filter(pk__in=ids).values_list(
            "id", "association_id"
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
    "create_vendor": _create_vendor,
    "update_vendor": _a_vendor,
    "record_vendor_tax_form": _a_vendor,
    "record_vendor_insurance": _a_vendor,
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
}

# The commands whose call names nothing: a row of such a call shows its
# phrase alone. `test_spend` is registered only where the tests run.
NO_THING = frozenset({"test_spend"})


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
