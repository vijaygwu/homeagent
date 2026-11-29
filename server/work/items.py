"""The work items: the things that wait for a person, each worked out from
rows that exist (docs/specs/m2-2-work-in-view.md).

There are seven kinds:

    proposal           a proposal whose status is `pending`
    invoice_email      an invoice email whose status is `new` or
                       `needs_person`
    bill_to_approve    a vendor bill whose status is `open`
    bill_to_pay        a vendor bill whose status is `approved`
    bank_to_reconcile  a bank statement of an open month with no
                       reconciliation, or whose latest one is not current
    month_to_close     an association's earliest open month, when the
                       association has at least one bank account and each
                       of them has a statement for that month whose latest
                       reconciliation is current
    packet_to_make     an association's latest closed month, when no packet
                       exists for it

An item is not stored and has no state of its own: it is there while its
rows say so. Nothing here writes a row.

The three statuses an item rests on are each worked out by the app that
owns them, and by nothing here: a bill's by `ledger/status.py`, whether a
reconciliation is current by the same module, an email's by
`agents/api.py`. `month_to_close` says a month looks ready; `close_period`
still decides.

Every query runs inside the company's fence and filters by nothing of its
own to keep companies apart. The number of queries does not grow with the
number of associations: what grows it is the number of statements of open
months that have a reconciliation, since whether one is current is worked
out for each of those, and for no other statement.
"""

import datetime
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db import connection, models
from django.db.models import Count, Q, QuerySet
from django.db.models.functions import TruncDate

from actions.models import Agent, Proposal
from agents.api import emails_with_status
from agents.models import (
    BoardReportDraft,
    InboundEmail,
    InvoiceCoding,
    QuestionnaireDraft,
)
from ledger import bank
from ledger.models import BankAccount, BankReconciliation, BankStatement, Period
from ledger.status import (
    BILL_STATUS_JOINS,
    BILL_STATUS_SQL,
    reconciliation_is_current,
)
from packets.models import BoardPacket

# The seven kinds, in the order the queue gives them.
KINDS = (
    "proposal",
    "invoice_email",
    "bill_to_approve",
    "bill_to_pay",
    "bank_to_reconcile",
    "month_to_close",
    "packet_to_make",
)

# How many items of a kind the queue holds. The count beside them is exact.
QUEUE_LIMIT = 20

# The status of a bill that each of the two kinds of bill is.
_BILL_KINDS = {"bill_to_approve": "open", "bill_to_pay": "approved"}
# The email statuses that wait for a person. An email whose coding has a
# pending proposal is `proposed`: it is the item of that proposal and not
# an item of its own.
_EMAIL_STATUSES = ("new", "needs_person")


@dataclass(frozen=True)
class Scope:
    """Whose work is asked for."""

    # The associations whose items are held; None for every association of
    # the company.
    association_ids: frozenset[UUID] | None
    # Whether the items of no association are held.
    unplaced: bool


@dataclass(frozen=True)
class Item:
    """One thing that waits for a person: names and values, and no
    sentence. The page words it."""

    kind: str
    # The item's place in its kind: oldest date first, then by this id,
    # which is the id of the row the item is.
    date: datetime.date
    row_id: UUID
    # None for an item of no association.
    association_id: UUID | None
    title: str | None
    # The page of the target, and what its address needs beside the
    # association.
    page: str
    agent: str | None = None
    reason: str | None = None
    invoice_number: str | None = None
    amount_cents: int | None = None
    # Written YYYY-MM.
    period: str | None = None
    reconciliation: str | None = None
    bank_account_id: UUID | None = None
    status: str | None = None
    # The questionnaire a proposal's draft is of, for the page `questionnaire`.
    questionnaire_id: UUID | None = None


@dataclass(frozen=True)
class KindItems:
    """One kind of the queue: how many items it has, and its first few."""

    kind: str
    count: int
    items: tuple[Item, ...]


@dataclass(frozen=True)
class Tally:
    """The items of a scope, counted."""

    # For each association that has any item: how many of each kind.
    by_association: dict[UUID, Counter[str]]
    # How many items belong to no association.
    unplaced: int
    # For each association that has a month: its latest closed month,
    # written YYYY-MM, or None when none is closed. An association that is
    # not here has no books.
    closed_through: dict[UUID, str | None]


def month_label(first_day: datetime.date) -> str:
    """A month as it is written everywhere: YYYY-MM."""
    return first_day.isoformat()[:7]


def _of_scope[M: models.Model](rows: QuerySet[M], scope: Scope) -> QuerySet[M]:
    """The rows of a table that has an association, kept to the scope's."""
    if scope.association_ids is None:
        return rows
    return rows.filter(association_id__in=scope.association_ids)


# --- Proposals -----------------------------------------------------------------


def _pending_proposals(scope: Scope) -> QuerySet[Proposal]:
    """The proposals that wait for a decision: those of the scope's
    associations, and those of no association when the scope holds them."""
    rows = Proposal.objects.filter(status="pending")
    if scope.association_ids is None:
        return rows if scope.unplaced else rows.filter(association_id__isnull=False)
    wanted = Q(association_id__in=scope.association_ids)
    if scope.unplaced:
        wanted |= Q(association_id__isnull=True)
    return rows.filter(wanted)


def _proposal_counts(scope: Scope) -> Counter[UUID | None]:
    """How many proposals wait, by association; None is no association."""
    return Counter(
        {
            row["association_id"]: row["waiting"]
            for row in _pending_proposals(scope)
            .values("association_id")
            .annotate(waiting=Count("id"))
        }
    )


def _first_proposals(scope: Scope) -> list[Item]:
    proposals = list(
        _pending_proposals(scope)
        .annotate(day=TruncDate("created_at"))
        .order_by("day", "id")[:QUEUE_LIMIT]
    )
    agents = dict(
        Agent.objects.filter(
            pk__in={proposal.proposed_by_agent_id for proposal in proposals}
        ).values_list("id", "name")
    )
    # Where each is decided, by the row of an agent that names it. A
    # proposal that came of an invoice email is decided in the inbox, the
    # proposal of a questionnaire's draft on that questionnaire's page, and
    # the proposal of a drafted report on the drafted reports of its
    # association. One that no such row names leads to the audit log.
    ids = [proposal.id for proposal in proposals]
    of_codings = set(
        InvoiceCoding.objects.filter(proposal_id__in=ids).values_list(
            "proposal_id", flat=True
        )
    )
    questionnaires = dict(
        QuestionnaireDraft.objects.filter(proposal_id__in=ids).values_list(
            "proposal_id", "questionnaire_id"
        )
    )
    of_reports = set(
        BoardReportDraft.objects.filter(proposal_id__in=ids).values_list(
            "proposal_id", flat=True
        )
    )

    def page_of(proposal_id: UUID) -> str:
        if proposal_id in of_codings:
            return "invoices"
        if proposal_id in questionnaires:
            return "questionnaire"
        if proposal_id in of_reports:
            return "board-reports"
        return "audit"

    return [
        Item(
            kind="proposal",
            date=proposal.created_at.astimezone(datetime.UTC).date(),
            row_id=proposal.id,
            association_id=proposal.association_id,
            title=proposal.command_name,
            page=page,
            agent=agents[proposal.proposed_by_agent_id],
            questionnaire_id=questionnaires[proposal.id]
            if page == "questionnaire"
            else None,
        )
        for proposal in proposals
        for page in [page_of(proposal.id)]
    ]


# --- Invoice emails ------------------------------------------------------------


def _waiting_emails() -> QuerySet[InboundEmail]:
    """The emails that wait for a person. An email has no association."""
    waiting = Q()
    for status in _EMAIL_STATUSES:
        waiting |= emails_with_status(status)
    return InboundEmail.objects.filter(waiting)


def _first_emails() -> list[Item]:
    emails = list(_waiting_emails().order_by("received_date", "id")[:QUEUE_LIMIT])
    # The reason of each one's coding; an email not coded yet has none.
    reasons = dict(
        InvoiceCoding.objects.filter(
            email_id__in=[email.id for email in emails]
        ).values_list("email_id", "reason")
    )
    return [
        Item(
            kind="invoice_email",
            date=email.received_date,
            row_id=email.id,
            association_id=None,
            title=email.subject or None,
            page="invoices",
            reason=reasons.get(email.id),
        )
        for email in emails
    ]


# --- Vendor bills --------------------------------------------------------------

# The bills of one status, counted by association. `{joins}` and `{status}`
# are the joins and the condition of `ledger/status.py`, which name the
# bill `b`.
_BILL_COUNTS_SQL = """
SELECT b.association_id, count(*)
FROM vendor_bill b
{joins}
WHERE TRUE{status}{scope}
GROUP BY b.association_id
"""

# The first bills of one status: oldest invoice date first, then by id.
_BILL_ITEMS_SQL = """
SELECT b.id, b.association_id, b.invoice_date, v.name, b.invoice_number,
       b.amount_cents
FROM vendor_bill b
JOIN vendor v ON v.id = b.vendor_id
{joins}
WHERE TRUE{status}{scope}
ORDER BY b.invoice_date, b.id
LIMIT %s
"""
_BILL_SCOPE_SQL = " AND b.association_id = ANY(%s::uuid[])"


def _bill_rows(sql: str, status: str, scope: Scope, *more: Any) -> list[Any]:
    """Run one of the two statements above for the bills of a status."""
    params: list[Any] = []
    kept = ""
    if scope.association_ids is not None:
        kept = _BILL_SCOPE_SQL
        params.append(sorted(scope.association_ids))
    statement = sql.format(
        joins=BILL_STATUS_JOINS, status=BILL_STATUS_SQL[status], scope=kept
    )
    with connection.cursor() as cursor:
        cursor.execute(statement, [*params, *more])
        return list(cursor.fetchall())


def _bill_counts(kind: str, scope: Scope) -> Counter[UUID]:
    """How many bills of a kind wait, by association."""
    return Counter(
        {
            association_id: int(waiting)
            for association_id, waiting in _bill_rows(
                _BILL_COUNTS_SQL, _BILL_KINDS[kind], scope
            )
        }
    )


def _first_bills(kind: str, scope: Scope) -> list[Item]:
    status = _BILL_KINDS[kind]
    return [
        Item(
            kind=kind,
            date=invoice_date,
            row_id=bill_id,
            association_id=association_id,
            title=vendor_name,
            page="bills",
            invoice_number=invoice_number,
            amount_cents=amount_cents,
            status=status,
        )
        for (
            bill_id,
            association_id,
            invoice_date,
            vendor_name,
            invoice_number,
            amount_cents,
        ) in _bill_rows(_BILL_ITEMS_SQL, status, scope, QUEUE_LIMIT)
    ]


# --- The bank, the months and the packets --------------------------------------


@dataclass(frozen=True)
class Month:
    """One month of an association's books."""

    id: UUID
    association_id: UUID
    first_day: datetime.date


@dataclass(frozen=True)
class BookMonths:
    """Where the books of each association stand: its earliest open month
    and its latest closed month, by association. An association in neither
    has no month at all: it has no books."""

    earliest_open: dict[UUID, Month]
    latest_closed: dict[UUID, Month]


@dataclass(frozen=True)
class _Books:
    """What the three kinds that rest on the books are worked out from."""

    # Each association's earliest open month and its latest closed month,
    # as `book_months` gives them.
    earliest_open: dict[UUID, Month]
    latest_closed: dict[UUID, Month]
    # The statements of open months, each with how it stands: `none` with
    # no reconciliation, and `current` or `stale` by its latest one.
    statements: tuple[tuple[BankStatement, str], ...]
    # The bank accounts of each association that has any.
    bank_accounts: dict[UUID, frozenset[UUID]]
    # The months, of those in `latest_closed`, that have a packet.
    with_packet: frozenset[UUID]


def _one_month_each(periods: QuerySet[Period], order: str) -> dict[UUID, Month]:
    """The first month of each association in `order`, by association."""
    return {
        association_id: Month(period_id, association_id, first_day)
        for association_id, period_id, first_day in periods.order_by(
            "association_id", order
        )
        .distinct("association_id")
        .values_list("association_id", "id", "first_day")
    }


def book_months(scope: Scope) -> BookMonths:
    """Each association's earliest open month and its latest closed month,
    for the associations of the scope. It is the one rule for where an
    association's books stand: the board, the queue, the header of an
    association and the list of the associations all read it
    (docs/specs/u1-the-association-in-view.md). Two statements, however
    many associations there are."""
    periods = _of_scope(Period.objects.all(), scope)
    return BookMonths(
        earliest_open=_one_month_each(periods.filter(status="open"), "first_day"),
        latest_closed=_one_month_each(periods.filter(status="closed"), "-first_day"),
    )


def _statement_states(
    statements: Sequence[BankStatement],
) -> list[tuple[BankStatement, str]]:
    """How each of these statements stands. The latest reconciliation of a
    statement is the one that counts, and whether it is current is worked
    out by the ledger's own rule, from the books as they are now."""
    latest: dict[UUID, BankReconciliation] = {}
    for reconciliation in BankReconciliation.objects.filter(
        statement_id__in=[statement.id for statement in statements]
    ).order_by("id"):
        latest[reconciliation.statement_id] = reconciliation
    states = []
    for statement in statements:
        stored = latest.get(statement.id)
        if stored is None:
            states.append((statement, "none"))
            continue
        books = bank.figures(
            statement.association_id,
            statement.bank_account.cash_account_id,
            statement.period.last_day,
        )
        current = reconciliation_is_current(
            (
                stored.statement_closing_cents,
                stored.ledger_balance_cents,
                stored.deposits_in_transit_cents,
                stored.outstanding_payments_cents,
            ),
            statement.closing_balance_cents,
            books,
        )
        states.append((statement, "current" if current else "stale"))
    return states


def _books(scope: Scope, months: BookMonths | None = None) -> _Books:
    """What the three kinds that rest on the books are worked out from.
    The two months of each association are `book_months`': those handed
    in, where a caller has read them already, and otherwise read here."""
    if months is None:
        months = book_months(scope)
    earliest_open = months.earliest_open
    latest_closed = months.latest_closed
    statements = list(
        _of_scope(BankStatement.objects.filter(period__status="open"), scope)
        .select_related("period", "bank_account")
        .order_by("period__first_day", "id")
    )
    bank_accounts: dict[UUID, set[UUID]] = {}
    for association_id, account_id in _of_scope(
        BankAccount.objects.all(), scope
    ).values_list("association_id", "id"):
        bank_accounts.setdefault(association_id, set()).add(account_id)
    with_packet = frozenset(
        BoardPacket.objects.filter(
            period_id__in=[month.id for month in latest_closed.values()]
        )
        .values_list("period_id", flat=True)
        .distinct()
    )
    return _Books(
        earliest_open=earliest_open,
        latest_closed=latest_closed,
        statements=tuple(_statement_states(statements)),
        bank_accounts={
            association_id: frozenset(accounts)
            for association_id, accounts in bank_accounts.items()
        },
        with_packet=with_packet,
    )


def _bank_items(books: _Books) -> list[Item]:
    """A statement of an open month that is not reconciled, or whose
    reconciliation no longer stands."""
    return [
        Item(
            kind="bank_to_reconcile",
            date=statement.period.first_day,
            row_id=statement.id,
            association_id=statement.association_id,
            title=statement.bank_account.name,
            page="bank",
            period=month_label(statement.period.first_day),
            reconciliation=state,
            bank_account_id=statement.bank_account_id,
        )
        for statement, state in books.statements
        if state != "current"
    ]


def _month_items(books: _Books) -> list[Item]:
    """An association's earliest open month, when every bank account of the
    association has a statement for it that is reconciled and current. An
    association with no bank account has none."""
    reconciled: dict[UUID, set[UUID]] = {}
    for statement, state in books.statements:
        if state == "current":
            reconciled.setdefault(statement.period_id, set()).add(
                statement.bank_account_id
            )
    return [
        Item(
            kind="month_to_close",
            date=month.first_day,
            row_id=month.id,
            association_id=month.association_id,
            title=None,
            page="trial-balance",
            period=month_label(month.first_day),
        )
        for month in books.earliest_open.values()
        if (accounts := books.bank_accounts.get(month.association_id))
        and accounts <= reconciled.get(month.id, set())
    ]


def _packet_items(books: _Books) -> list[Item]:
    """An association's latest closed month, when it has no packet."""
    return [
        Item(
            kind="packet_to_make",
            date=month.first_day,
            row_id=month.id,
            association_id=month.association_id,
            title=None,
            page="board-packets",
            period=month_label(month.first_day),
        )
        for month in books.latest_closed.values()
        if month.id not in books.with_packet
    ]


def _in_order(items: Iterable[Item]) -> list[Item]:
    """Oldest date first, then by id."""
    return sorted(items, key=lambda item: (item.date, item.row_id))


# --- What the two endpoints ask ------------------------------------------------


def queue(scope: Scope) -> list[KindItems]:
    """The seven kinds in order, each with its exact count and its first
    QUEUE_LIMIT items, oldest date first and then by id."""
    books = _books(scope)
    of_books = {
        "bank_to_reconcile": _in_order(_bank_items(books)),
        "month_to_close": _in_order(_month_items(books)),
        "packet_to_make": _in_order(_packet_items(books)),
    }
    kinds = []
    for kind in KINDS:
        if kind == "proposal":
            count = _pending_proposals(scope).count()
            items = _first_proposals(scope)
        elif kind == "invoice_email":
            count = _waiting_emails().count() if scope.unplaced else 0
            items = _first_emails() if scope.unplaced else []
        elif kind in _BILL_KINDS:
            count = sum(_bill_counts(kind, scope).values())
            items = _first_bills(kind, scope)
        else:
            count = len(of_books[kind])
            items = of_books[kind][:QUEUE_LIMIT]
        kinds.append(KindItems(kind, count, tuple(items)))
    return kinds


def tally(scope: Scope, months: BookMonths | None = None) -> Tally:
    """The items of a scope, counted by association and by kind. A caller
    that has read `book_months(scope)` hands it in as `months`, so that the
    months are read once; with none handed in they are read here."""
    by_association: dict[UUID, Counter[str]] = {}

    def add(kind: str, association_id: UUID, waiting: int = 1) -> None:
        by_association.setdefault(association_id, Counter())[kind] += waiting

    unplaced = 0
    for association_id, waiting in _proposal_counts(scope).items():
        if association_id is None:
            unplaced += waiting
        else:
            add("proposal", association_id, waiting)
    if scope.unplaced:
        unplaced += _waiting_emails().count()
    for kind in _BILL_KINDS:
        for association_id, waiting in _bill_counts(kind, scope).items():
            add(kind, association_id, waiting)
    books = _books(scope, months)
    for item in (*_bank_items(books), *_month_items(books), *_packet_items(books)):
        if item.association_id is not None:
            add(item.kind, item.association_id)
    closed_through: dict[UUID, str | None] = {
        association_id: None for association_id in books.earliest_open
    }
    for association_id, month in books.latest_closed.items():
        closed_through[association_id] = month_label(month.first_day)
    return Tally(by_association, unplaced, closed_through)
