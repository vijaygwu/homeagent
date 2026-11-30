"""Read endpoints for board packets: the packets made for an association,
and one packet with its content. Nothing here changes a row.

The list also says which months of the association have a drafted report
that waits for a decision (docs/specs/u5-rows-that-name-the-thing.md).

A packet is answered as it was saved. `content` is typed with the response
types of the four statements, since a packet of `content_version` 1 holds
what those statements return today, and with types of its own for the other
four keys.

Who made a packet is read when the packet is opened, and is sent by the
one rule of a person's label (docs/specs/n1-names-and-records.md): the
maker's name where one is set and the email where none is. The packet's
own row holds the maker's id and nothing of what the maker was called, and
what its content saved of a person, the reconciler's email among it, is
answered as it was saved.
"""

import datetime
from typing import Any, Literal
from uuid import UUID

from django.db.models import BooleanField, ExpressionWrapper, Q
from ninja import Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from agents.api import report_run_outcome
from agents.models import BoardReportDraft
from audit import api as audit_api
from audit.api import ActorOut, iso_utc
from ledger.api import (
    MAX_SAFE_CENTS,
    AssociationRef,
    BankAccountRef,
    CodeAndNameOut,
    DetailOut,
    ReconciliationStateOut,
    UnaccountedOut,
    largest_magnitude,
)
from ledger.statements_api import (
    BalanceSheetOut,
    IncomeStatementOut,
    PayablesAgingOut,
    ReceivablesAgingOut,
    StatementVendorOut,
)
from packets.models import BoardPacket
from signoffs import reading as signoffs_reading
from signoffs.reading import PacketDeliveryOut, PacketRatificationOut
from tenancy.models import Association

router = Router()

_NOT_FOUND = {"detail": "not found"}
_TOO_LARGE = {"detail": "figure too large"}


class PacketMonthOut(Schema):
    # The month, written YYYY-MM.
    label: str
    first_day: datetime.date
    last_day: datetime.date


class BoardPacketItemOut(Schema):
    id: UUID
    period: PacketMonthOut
    # From 1, within the month.
    version: int
    has_note: bool
    # ISO 8601 in UTC with six microsecond digits.
    made_at: str
    # The label is a staff member's, read when the list is asked; null for
    # an agent and for the system actor.
    made_by: ActorOut
    # What people recorded of this version
    # (docs/specs/r1-who-checked-and-what-was-sent.md): that it was given
    # to the board, and that the board's review of it was ratified. In each
    # list the row recorded last is first, and stands. One packet's own
    # reading holds neither.
    deliveries: list[PacketDeliveryOut]
    ratifications: list[PacketRatificationOut]


class BoardPacketList(Schema):
    association: AssociationRef
    # The latest month first, and within a month the highest version first.
    items: list[BoardPacketItemOut]
    # The months whose drafted report waits for a decision, the earliest
    # first. A draft that needs a person, one made as drafted and one not
    # used are not among them.
    drafts_to_decide: list[PacketMonthOut]


class PacketPeriodOut(PacketMonthOut):
    # When the month was closed, written as `made_at` is.
    closed_at: str | None


# --- The content of a packet of content_version 1 ------------------------------


class PacketCashAccountOut(Schema):
    fund: CodeAndNameOut
    account: CodeAndNameOut


class PacketStatementOut(Schema):
    opening_balance_cents: int
    closing_balance_cents: int


class PacketBankAccountOut(Schema):
    """One bank account's reconciliation for the month. A closed month has
    a statement, a difference and a reconciliation for every bank account,
    so none of the three may be null here."""

    bank_account: BankAccountRef
    # The cash account the bank account stands behind, and that account's
    # fund.
    account: CodeAndNameOut
    fund: CodeAndNameOut
    statement: PacketStatementOut
    ledger_balance_cents: int
    deposits_in_transit: UnaccountedOut
    outstanding_payments: UnaccountedOut
    difference_cents: int
    reconciliation: ReconciliationStateOut


class PacketPaymentOut(Schema):
    paid_date: datetime.date
    vendor: StatementVendorOut
    invoice_number: str
    # The fund of the cash account the payment left.
    fund: CodeAndNameOut
    method: Literal["check", "ach"]
    # Set for a check, null for a bank transfer.
    check_number: int | None
    # Set for a bank transfer, null for a check.
    reference: str | None
    amount_cents: int


class PacketSummaryFundOut(Schema):
    code: str
    name: str
    cash_cents: int
    net_income_month_cents: int
    net_income_ytd_cents: int
    # Null when no budget was adopted for the fiscal year.
    budget_net_ytd_cents: int | None
    fund_balance_cents: int


class PacketSummaryOwnersOut(Schema):
    units_owing: int
    owed_cents: int
    over_90_cents: int
    units_in_credit: int
    prepaid_cents: int


class PacketSummaryVendorsOut(Schema):
    # A vendor owed in two funds counts once.
    vendors_owed: int
    owed_cents: int
    over_90_cents: int


class PacketSummaryPaymentsOut(Schema):
    count: int
    total_cents: int


class PacketSummaryBankOut(Schema):
    # How many bank accounts the packet lists. Each is reconciled with a
    # difference of zero.
    accounts: int


class PacketSummaryOut(Schema):
    funds: list[PacketSummaryFundOut]
    owners: PacketSummaryOwnersOut
    vendors: PacketSummaryVendorsOut
    payments: PacketSummaryPaymentsOut
    bank: PacketSummaryBankOut


class PacketContentOut(Schema):
    balance_sheet: BalanceSheetOut
    income_statement: IncomeStatementOut
    receivables_aging: ReceivablesAgingOut
    payables_aging: PayablesAgingOut
    cash_accounts: list[PacketCashAccountOut]
    bank_accounts: list[PacketBankAccountOut]
    payments: list[PacketPaymentOut]
    summary: PacketSummaryOut


class BoardPacketOut(Schema):
    id: UUID
    association: AssociationRef
    period: PacketPeriodOut
    version: int
    # The highest version the association has for that month, and the id of
    # the packet that has it.
    latest_version: int
    latest_id: UUID
    # Which shape `content` has. 1 is the one typed here.
    content_version: int
    # Plain text, as the maker wrote it; null when there is none.
    note: str | None
    made_at: str
    # The maker's label of the day the packet is opened.
    made_by: ActorOut
    content: PacketContentOut


# --- The endpoints -------------------------------------------------------------


def _maker(
    made_by_type: str, made_by_id: UUID | None, labels: dict[UUID, str]
) -> dict[str, Any]:
    """Who made a packet, as an `ActorOut`: the label is a staff member's,
    and null for an agent, for the system actor and for a staff member
    whose row is gone. An id is looked up as a staff member's only where
    the packet's row says its maker is one."""
    label = None
    if made_by_type == "staff" and made_by_id is not None:
        label = labels.get(made_by_id)
    return {"type": made_by_type, "id": made_by_id, "label": label}


def _month(first_day: datetime.date, last_day: datetime.date) -> dict[str, Any]:
    return {
        "label": first_day.isoformat()[:7],
        "first_day": first_day,
        "last_day": last_day,
    }


@router.get(
    "/associations/{association_id}/board-packets",
    auth=StaffSessionAuth(),
    response={200: BoardPacketList, 404: DetailOut},
)
def list_board_packets(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """Every board packet of an association, the latest month first and
    within a month the highest version first, and the months whose drafted
    report waits for a decision. An association with no ledger, or with no
    packet, answers an empty list."""
    association = Association.objects.filter(pk=association_id).first()
    # No association: it is not this company's, or does not exist.
    if association is None:
        return Status(404, _NOT_FOUND)
    rows = list(
        BoardPacket.objects.filter(association_id=association_id)
        .annotate(
            has_note=ExpressionWrapper(
                Q(note__isnull=False), output_field=BooleanField()
            )
        )
        .order_by("-period__first_day", "-version")
        .values_list(
            "id",
            "period__first_day",
            "period__last_day",
            "version",
            "has_note",
            "created_at",
            "made_by_type",
            "made_by_id",
        )
    )
    # The makers' labels, by the one rule of a person's label, reached
    # through its module when the list is asked: one statement for the
    # staff members among the makers, however many they are, and none
    # where no staff member made a packet.
    labels = audit_api.staff_labels(
        made_by_id
        for *_, made_by_type, made_by_id in rows
        if made_by_type == "staff" and made_by_id is not None
    )
    # What was recorded of each packet, as given and as ratified: at most
    # three statements, whatever the number of the packets.
    records = signoffs_reading.packet_records(row[0] for row in rows)
    items = [
        {
            "id": packet_id,
            "period": _month(first_day, last_day),
            "version": version,
            "has_note": has_note,
            "made_at": iso_utc(made_at),
            "made_by": _maker(made_by_type, made_by_id, labels),
            **records[packet_id],
        }
        for (
            packet_id,
            first_day,
            last_day,
            version,
            has_note,
            made_at,
            made_by_type,
            made_by_id,
        ) in rows
    ]
    # The months of the association whose drafted report waits, read with
    # one statement: its drafts, each with its proposal's status. Whether
    # one waits is asked of the one rule for what a drafted report has
    # come to, by its name, when this is asked.
    drafts_to_decide = [
        _month(first_day, last_day)
        for first_day, last_day, outcome, proposal_status in (
            BoardReportDraft.objects.filter(association_id=association_id)
            .order_by("period__first_day")
            .values_list(
                "period__first_day", "period__last_day", "outcome", "proposal__status"
            )
        )
        if report_run_outcome(outcome, proposal_status) == "pending"
    ]
    return Status(
        200,
        {
            "association": {"id": association.id, "name": association.name},
            "items": items,
            "drafts_to_decide": drafts_to_decide,
        },
    )


@router.get(
    "/board-packets/{board_packet_id}",
    auth=StaffSessionAuth(),
    response={200: BoardPacketOut, 404: DetailOut, 500: DetailOut},
)
def board_packet(
    request: StaffRequest, board_packet_id: UUID
) -> Status[dict[str, Any]]:
    """One board packet as it was saved: its month, its version and the
    latest version of that month, its note, who made it and when, and its
    content."""
    packet = (
        BoardPacket.objects.select_related("association", "period")
        .filter(pk=board_packet_id)
        .first()
    )
    # No packet: it is not this company's, or does not exist.
    if packet is None:
        return Status(404, _NOT_FOUND)
    # A figure a browser cannot read exactly is not sent. The command makes
    # the same check before it saves a packet; this one holds for a packet
    # saved in any other way.
    if largest_magnitude(packet.content) > MAX_SAFE_CENTS:
        return Status(500, _TOO_LARGE)
    latest_id, latest_version = (
        BoardPacket.objects.filter(
            association_id=packet.association_id, period_id=packet.period_id
        )
        .order_by("-version")
        .values_list("id", "version")[0]
    )
    period = packet.period
    # The maker's label is read when the packet is opened, by the one rule
    # of a person's label: the packet's row holds the maker's id and
    # nothing of what the maker was called.
    labels = audit_api.staff_labels(
        [packet.made_by_id]
        if packet.made_by_type == "staff" and packet.made_by_id is not None
        else []
    )
    return Status(
        200,
        {
            "id": packet.id,
            "association": {
                "id": packet.association_id,
                "name": packet.association.name,
            },
            "period": {
                **_month(period.first_day, period.last_day),
                "closed_at": (
                    None if period.closed_at is None else iso_utc(period.closed_at)
                ),
            },
            "version": packet.version,
            "latest_version": latest_version,
            "latest_id": latest_id,
            "content_version": packet.content_version,
            "note": packet.note,
            "made_at": iso_utc(packet.created_at),
            "made_by": _maker(packet.made_by_type, packet.made_by_id, labels),
            "content": packet.content,
        },
    )
