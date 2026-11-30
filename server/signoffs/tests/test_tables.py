"""The four tables of who checked and what was sent in the database itself
(R1-10, R1-11 and the trigger's half of R1-38): they are append-only for
every role, they are fenced, a row names rows of its own company and a
person who recorded it, a reconciliation has one review, the reviewer is
not the person who reconciled, and their checks keep a row well formed.
Checked with rows written by raw SQL, around the commands. Every test here
is rolled back.
"""

import json
import re
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import (
    DataError,
    IntegrityError,
    NotSupportedError,
    ProgrammingError,
    transaction,
)

from actions.tests.world import World
from conftest import ApiClient, CompanyData, TwoCompanies, run_command, staff_actor
from ledger.models import Account, Period
from ledger.tests.actors import system_actor
from ledger.tests.banking import (
    insert_bank_account,
    insert_reconciliation,
    insert_statement,
    reconcile,
)
from ledger.tests.books import Books
from packets.tests.support import insert_packet
from signoffs.models import (
    GIVEN_METHODS,
    MAX_TO_LENGTH,
    SENT_METHODS,
    AnswerSheetDelivery,
    PacketDelivery,
    PacketRatification,
    ReconciliationReview,
)
from signoffs.tests.support import (
    GIVEN,
    RATIFIED,
    REVIEW,
    SENT,
    SIGNOFF_TABLES,
    given_payload,
    ratified_payload,
    review_payload,
    run_sql,
    sent_payload,
    signoff_rows,
)
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

# The model of each table, and the column that names the person who
# recorded the row.
MODELS = {
    "reconciliation_review": ReconciliationReview,
    "packet_delivery": PacketDelivery,
    "packet_ratification": PacketRatification,
    "answer_sheet_delivery": AnswerSheetDelivery,
}
RECORDER = {
    "reconciliation_review": "reviewed_by_id",
    "packet_delivery": "recorded_by_id",
    "packet_ratification": "recorded_by_id",
    "answer_sheet_delivery": "recorded_by_id",
}
# The column that names what the row is a record of, and the table that
# column references.
PARENT = {
    "reconciliation_review": ("reconciliation_id", "bank_reconciliation"),
    "packet_delivery": ("packet_id", "board_packet"),
    "packet_ratification": ("packet_id", "board_packet"),
    "answer_sheet_delivery": ("answer_sheet_id", "questionnaire_answer_sheet"),
}
# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e9")
# What the trigger says of a review by the person who reconciled.
NOT_THE_RECONCILER = "reconciliation_review needs a reviewer who did not reconcile"
# The fixed days the raw rows hold.
GIVEN_ON = "2025-03-10"
RATIFIED_ON = "2025-03-20"
SENT_ON = "2025-03-12"


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _column(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "column_name", None)
    return None if name is None else str(name)


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


# --- Rows by raw SQL, around the commands ------------------------------------------


def _insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def insert_review(
    company_id: UUID,
    reconciliation_id: UUID,
    reviewed_by_id: UUID | None,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a reconciliation_review row by raw SQL. `columns` overrides
    any column."""
    return _insert(
        "reconciliation_review",
        {
            "company_id": company_id,
            "reconciliation_id": reconciliation_id,
            "reviewed_by_id": reviewed_by_id,
            **columns,
        },
        using,
    )


def insert_delivery(
    company_id: UUID,
    packet_id: UUID,
    recorded_by_id: UUID | None,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a packet_delivery row by raw SQL: given by email to the five
    directors on a fixed day, unless `columns` says otherwise."""
    return _insert(
        "packet_delivery",
        {
            "company_id": company_id,
            "packet_id": packet_id,
            "given_on": GIVEN_ON,
            "method": "email",
            "given_to": "The five directors",
            "recorded_by_id": recorded_by_id,
            **columns,
        },
        using,
    )


def insert_ratification(
    company_id: UUID,
    packet_id: UUID,
    recorded_by_id: UUID | None,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a packet_ratification row by raw SQL, of a fixed day unless
    `columns` says otherwise."""
    return _insert(
        "packet_ratification",
        {
            "company_id": company_id,
            "packet_id": packet_id,
            "ratified_on": RATIFIED_ON,
            "recorded_by_id": recorded_by_id,
            **columns,
        },
        using,
    )


def insert_sheet_delivery(
    company_id: UUID,
    answer_sheet_id: UUID,
    recorded_by_id: UUID | None,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert an answer_sheet_delivery row by raw SQL: sent by email to a
    made-up lender on a fixed day, unless `columns` says otherwise."""
    return _insert(
        "answer_sheet_delivery",
        {
            "company_id": company_id,
            "answer_sheet_id": answer_sheet_id,
            "sent_on": SENT_ON,
            "method": "email",
            "sent_to": "Larkmoor Home Loans",
            "recorded_by_id": recorded_by_id,
            **columns,
        },
        using,
    )


INSERTS: dict[str, Any] = {
    "reconciliation_review": insert_review,
    "packet_delivery": insert_delivery,
    "packet_ratification": insert_ratification,
    "answer_sheet_delivery": insert_sheet_delivery,
}
# The three tables a person may add any number of rows of to one parent.
ANY_NUMBER = ("packet_delivery", "packet_ratification", "answer_sheet_delivery")


def _parent_of(company: CompanyData, table: str) -> UUID:
    """The fixture's row a row of `table` is a record of."""
    return {
        "reconciliation_review": company.reconciliation_id,
        "packet_delivery": company.board_packet_id,
        "packet_ratification": company.board_packet_id,
        "answer_sheet_delivery": company.answer_sheet_id,
    }[table]


def _own_row(company: CompanyData, table: str) -> UUID:
    """The fixture's one row of `table`."""
    return {
        "reconciliation_review": company.review_id,
        "packet_delivery": company.packet_delivery_id,
        "packet_ratification": company.packet_ratification_id,
        "answer_sheet_delivery": company.sheet_delivery_id,
    }[table]


def _refused(constraint: str, insert: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


def _needs_a_value(column: str, insert: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused since that column holds no value, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(*arguments, **columns)
    assert _constraint(error.value) is None, (column, arguments, columns)
    assert _column(error.value) == column, (column, arguments, columns)
    assert "null value" in str(error.value)


def _a_new_reconciliation(world: World) -> UUID:
    """One more reconciliation of the fixture's statement, by the system
    actor: the statement's latest, with the stored figures, and with no
    review."""
    result = reconcile(system_actor(world.company.id), world.company.bank_statement_id)
    return UUID(result["reconciliation_id"])


# --- Append-only, and rows outside the rules -----------------------------------


@pytest.mark.django_db
def test_the_tables_refuse_changes(world: World) -> None:
    """protects=a recorded review, delivery or ratification cannot be
    changed or removed through the database by the app;
    fails_when=an update, a delete or a truncate of one of the four tables
    is accepted for the app role, by raw SQL or through the ORM;
    no_claim=the owner role is in the two tests after the next two.
    """
    assert _current_user() == "homeagent_app"
    stored = signoff_rows()
    # The fixture's review, delivery, ratification and sheet's delivery:
    # one row each.
    assert [len(rows) for rows in stored.values()] == [1, 1, 1, 1]
    attempts = [
        "UPDATE reconciliation_review SET created_at = now()",
        "UPDATE reconciliation_review SET reviewed_by_id = reviewed_by_id",
        "DELETE FROM reconciliation_review",
        "TRUNCATE reconciliation_review",
        "UPDATE packet_delivery SET given_to = 'Another board'",
        "UPDATE packet_delivery SET given_on = '2099-01-01'",
        "UPDATE packet_delivery SET method = 'paper'",
        "DELETE FROM packet_delivery",
        "DELETE FROM packet_delivery WHERE method = 'email'",
        "TRUNCATE packet_delivery",
        "UPDATE packet_ratification SET ratified_on = '2099-01-01'",
        "UPDATE packet_ratification SET created_at = now()",
        "DELETE FROM packet_ratification",
        "TRUNCATE packet_ratification",
        "UPDATE answer_sheet_delivery SET sent_to = 'Another lender'",
        "UPDATE answer_sheet_delivery SET sent_on = '2099-01-01'",
        "UPDATE answer_sheet_delivery SET method = 'fax'",
        "DELETE FROM answer_sheet_delivery",
        "TRUNCATE answer_sheet_delivery",
        f"TRUNCATE {', '.join(SIGNOFF_TABLES)}",
        "TRUNCATE packet_delivery CASCADE",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    for table, model in MODELS.items():
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.update(**{RECORDER[table]: uuid4()})
        # Nothing references a row of the four, so the ORM gets as far as
        # the database.
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.all().delete()
    assert signoff_rows() == stored


@pytest.mark.django_db
def test_a_row_keeps_the_rules(world: World, two_companies: TwoCompanies) -> None:
    """protects=a row of the four tables is well formed whoever writes it:
    it holds one of its four ways, a text of 1 to 200 characters, a day, a
    person who recorded it and rows of its own company, a reconciliation
    has one review, and the reviewer did not reconcile;
    fails_when=the database accepts a way outside the four, an empty text
    or one of 201 characters, a day that is none, a row with no recorder, a
    second review of one reconciliation, a review by the person who
    reconciled, a parent of another company or one that does not exist, or
    a recorder of another company or one that does not exist;
    no_claim=each insert is made as the app role with the company set, and
    differs from one that is accepted in the one thing that is wrong; what
    the trigger compares is the next test's.
    """
    assert _current_user() == "homeagent_app"
    company, other = world.company, two_companies.b
    company_id = company.id
    manager = world.staff_ids["manager"]
    packet = (company_id, company.board_packet_id, manager)
    sheet = (company_id, company.answer_sheet_id, manager)

    # A way outside the four of its table, among them a way of the other
    # table, and each of the four.
    for value in ("fax", "mail", "lender_portal", "Email", "EMAIL", ""):
        _refused("packet_delivery_method_check", insert_delivery, *packet, method=value)
    for value in GIVEN_METHODS:
        insert_delivery(*packet, method=value)
    for value in ("meeting", "portal", "paper", "Email", "Lender_portal", ""):
        _refused(
            "answer_sheet_delivery_method_check",
            insert_sheet_delivery,
            *sheet,
            method=value,
        )
    for value in SENT_METHODS:
        insert_sheet_delivery(*sheet, method=value)
    assert len(GIVEN_METHODS) == len(SENT_METHODS) == 4

    # To whom is 1 to 200 characters, counted as characters.
    assert MAX_TO_LENGTH == 200
    for value in ("", "t" * (MAX_TO_LENGTH + 1), "é" * (MAX_TO_LENGTH + 1)):
        _refused(
            "packet_delivery_given_to_check", insert_delivery, *packet, given_to=value
        )
        _refused(
            "answer_sheet_delivery_sent_to_check",
            insert_sheet_delivery,
            *sheet,
            sent_to=value,
        )
    for value in ("t", "t" * MAX_TO_LENGTH, "é" * MAX_TO_LENGTH):
        insert_delivery(*packet, given_to=value)
        insert_sheet_delivery(*sheet, sent_to=value)
    for column, insert, scope in (
        ("given_to", insert_delivery, packet),
        ("method", insert_delivery, packet),
        ("sent_to", insert_sheet_delivery, sheet),
        ("method", insert_sheet_delivery, sheet),
    ):
        _needs_a_value(column, insert, *scope, **{column: None})

    # A day is a day, and is there.
    for column, insert, scope in (
        ("given_on", insert_delivery, packet),
        ("ratified_on", insert_ratification, packet),
        ("sent_on", insert_sheet_delivery, sheet),
    ):
        with pytest.raises(DataError), transaction.atomic():
            insert(*scope, **{column: "2026-02-31"})
        _needs_a_value(column, insert, *scope, **{column: None})
        # Any day a date can hold is accepted: the database holds no day
        # against another.
        insert(*scope, **{column: "0001-01-01"})
        insert(*scope, **{column: "9999-12-31"})

    # A row names a person who recorded it, of its own company.
    for table in ANY_NUMBER:
        insert = INSERTS[table]
        parent_id = _parent_of(company, table)
        _needs_a_value(RECORDER[table], insert, company_id, parent_id, None)
        _refused(
            f"{table}_{RECORDER[table]}_same_company",
            insert,
            company_id,
            parent_id,
            other.admin_id,
        )
        with pytest.raises(IntegrityError), transaction.atomic():
            insert(company_id, parent_id, uuid4())
        # And a row of its own company that it is a record of.
        column, _ = PARENT[table]
        _refused(
            f"{table}_{column}_same_company",
            insert,
            company_id,
            _parent_of(other, table),
            manager,
        )
        with pytest.raises(IntegrityError), transaction.atomic():
            insert(company_id, uuid4(), manager)
        # The same row with its own parent and its own person is accepted,
        # and so is a second one: a later row is a new row.
        insert(company_id, parent_id, manager)
        insert(company_id, parent_id, world.staff_ids["read_only"])

    # A review. The fixture's reconciliation has the admin's review: a
    # second review of it is refused, whoever the reviewer is.
    for reviewer in (manager, world.staff_ids["admin"]):
        _refused(
            "reconciliation_review_reconciliation_uniq",
            insert_review,
            company_id,
            company.reconciliation_id,
            reviewer,
        )
    # A reconciliation with no review: the same rules of a recorder and of
    # a parent as the three tables above.
    fresh = _a_new_reconciliation(world)
    _needs_a_value("reviewed_by_id", insert_review, company_id, fresh, None)
    _refused(
        "reconciliation_review_reviewed_by_id_same_company",
        insert_review,
        company_id,
        fresh,
        other.admin_id,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        insert_review(company_id, fresh, uuid4())
    _refused(
        "reconciliation_review_reconciliation_id_same_company",
        insert_review,
        company_id,
        other.reconciliation_id,
        manager,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        insert_review(company_id, uuid4(), manager)
    assert not run_sql(
        "SELECT 1 FROM reconciliation_review WHERE reconciliation_id = %s", [fresh]
    )
    # A review by the person who reconciled is refused by the trigger; the
    # same review by another person is stored, and is then the one review.
    accountant = world.staff_ids["accountant"]
    by_accountant = UUID(
        reconcile(world.actors["accountant"], company.bank_statement_id)[
            "reconciliation_id"
        ]
    )
    with (
        pytest.raises(ProgrammingError, match=NOT_THE_RECONCILER),
        transaction.atomic(),
    ):
        insert_review(company_id, by_accountant, accountant)
    stored = insert_review(company_id, by_accountant, manager)
    assert run_sql(
        "SELECT id, reviewed_by_id FROM reconciliation_review "
        "WHERE reconciliation_id = %s",
        [by_accountant],
    ) == [(stored, manager)]
    _refused(
        "reconciliation_review_reconciliation_uniq",
        insert_review,
        company_id,
        by_accountant,
        world.staff_ids["admin"],
    )

    # The database's checks hold the lists and the length the model holds.
    checks = dict(
        run_sql(
            "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conname = ANY(%s)",
            [
                [
                    "packet_delivery_method_check",
                    "answer_sheet_delivery_method_check",
                    "packet_delivery_given_to_check",
                    "answer_sheet_delivery_sent_to_check",
                ]
            ],
        )
    )
    quoted = re.compile(r"'([a-z_]+)'")
    assert sorted(quoted.findall(checks["packet_delivery_method_check"])) == sorted(
        GIVEN_METHODS
    )
    assert sorted(
        quoted.findall(checks["answer_sheet_delivery_method_check"])
    ) == sorted(SENT_METHODS)
    number = re.compile(r"\b[0-9]+\b")
    for name, column in (
        ("packet_delivery_given_to_check", "given_to"),
        ("answer_sheet_delivery_sent_to_check", "sent_to"),
    ):
        assert f"char_length({column})" in checks[name], checks[name]
        assert sorted(int(found) for found in number.findall(checks[name])) == [
            1,
            MAX_TO_LENGTH,
        ]


@pytest.mark.django_db
def test_the_trigger_compares_the_type(world: World) -> None:
    """protects=R1-38, the trigger's half: the database refuses a review by
    the person who reconciled, and only that: a reconciliation an agent
    made holds an agent's id, which is no person's whatever it equals;
    fails_when=the trigger compares the id alone, so that a review of a
    reconciliation of the type `agent` that holds the reviewer's id is
    refused; the trigger is missing or compares nothing, so that a review
    of a reconciliation of the type `staff` by the one who made it is
    stored; or the trigger refuses another person's review;
    no_claim=the three reconciliations after the system's are written by
    raw SQL, each with the first one's four figures, so that each in its
    turn is the statement's latest; the command's half is in
    test_review.py.
    """
    assert _current_user() == "homeagent_app"
    company = world.company
    company_id = company.id
    accountant = world.staff_ids["accountant"]
    manager = world.staff_ids["manager"]
    # The statement the system reconciled, with its four figures as stored.
    ((association_id, statement_id, *figures, by_type, by_id),) = run_sql(
        "SELECT association_id, statement_id, statement_closing_cents, "
        "ledger_balance_cents, deposits_in_transit_cents, "
        "outstanding_payments_cents, reconciled_by_type, reconciled_by_id "
        "FROM bank_reconciliation WHERE id = %s",
        [company.reconciliation_id],
    )
    assert (statement_id, by_type, by_id) == (company.bank_statement_id, "system", None)
    books = Books(company_id, association_id, {}, {})

    def another(actor_type: str, actor_id: UUID | None) -> UUID:
        """One more reconciliation of the statement, with the first one's
        figures, made by that actor."""
        return insert_reconciliation(
            books,
            statement_id,
            (figures[0], figures[1], figures[2], figures[3]),
            reconciled_by_type=actor_type,
            reconciled_by_id=actor_id,
        )

    def reviews_of(reconciliation_id: UUID) -> list[tuple[Any, ...]]:
        return run_sql(
            "SELECT reviewed_by_id FROM reconciliation_review "
            "WHERE reconciliation_id = %s",
            [reconciliation_id],
        )

    # The type `agent` with the accountant's id as its `reconciled_by_id`:
    # the accountant's review is stored, since the trigger compares the
    # type with the id.
    by_agent = another("agent", accountant)
    insert_review(company_id, by_agent, accountant)
    assert reviews_of(by_agent) == [(accountant,)]
    # The type `agent` with the agent's own id, and the system's with no
    # id: nobody to refuse.
    by_the_agent = another("agent", world.agent.id)
    insert_review(company_id, by_the_agent, accountant)
    assert reviews_of(by_the_agent) == [(accountant,)]
    by_system = another("system", None)
    insert_review(company_id, by_system, accountant)
    assert reviews_of(by_system) == [(accountant,)]
    # The type `staff` with the accountant's id: the accountant's review is
    # refused by the trigger, and nothing is stored.
    by_staff = another("staff", accountant)
    with (
        pytest.raises(ProgrammingError, match=NOT_THE_RECONCILER),
        transaction.atomic(),
    ):
        insert_review(company_id, by_staff, accountant)
    assert reviews_of(by_staff) == []
    # Another person's review of that same reconciliation is stored: the
    # trigger refuses the one who reconciled, and nobody else.
    insert_review(company_id, by_staff, manager)
    assert reviews_of(by_staff) == [(manager,)]


def _owner_rows() -> dict[str, UUID]:
    """A company with one staff member, one reconciliation, one packet and
    one answer sheet, and one row of each of the four tables, written
    through the owner alias, which the fixtures' uncommitted rows are
    invisible to. Returns the id of the row in each table, and the staff
    member's and the reconciliation's under names of their own."""
    set_company(OWNER_COMPANY, using="owner")

    def one(sql: str, params: list[Any]) -> UUID:
        ((value,),) = run_sql(sql, params, using="owner")
        assert isinstance(value, UUID)
        return value

    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Signoffs Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    staff = [
        one(
            "INSERT INTO staff_user (company_id, email, password, role) "
            "VALUES (%s, %s, 'unusable', %s) RETURNING id",
            [OWNER_COMPANY, f"owner-signoffs-{uuid4().hex[:8]}@example.com", role],
        )
        for role in ("accountant", "manager")
    ]
    association_id = one(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Signoffs Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
    )
    scope = [OWNER_COMPANY, association_id]
    unit_id = one(
        "INSERT INTO unit (company_id, association_id, label, street, city, "
        "postal_code) VALUES (%s, %s, '1', '1 Owner Way', 'Springfield', '00000') "
        "RETURNING id",
        scope,
    )
    fund_id = one(
        "INSERT INTO ledger_fund (company_id, association_id, code, name) "
        "VALUES (%s, %s, 'operating', 'Operating fund') RETURNING id",
        scope,
    )
    cash_id = one(
        "INSERT INTO ledger_account (company_id, association_id, fund_id, code, "
        "role, name, type, subledger) VALUES (%s, %s, %s, '1000', "
        "'operating_cash', 'Operating cash', 'asset', 'none') RETURNING id",
        [*scope, fund_id],
    )
    periods = {
        label: one(
            "INSERT INTO ledger_period (company_id, association_id, first_day, "
            "last_day, status) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            [*scope, first_day, last_day, status],
        )
        for label, first_day, last_day, status in (
            ("2025-01", "2025-01-01", "2025-01-31", "closed"),
            ("2025-02", "2025-02-01", "2025-02-28", "open"),
        )
    }
    # The same shape the raw-SQL helpers take for the default connection.
    books = Books(
        OWNER_COMPANY,
        association_id,
        {"operating_cash": Account(id=cash_id)},
        {label: Period(id=period_id) for label, period_id in periods.items()},
    )
    account = insert_bank_account(books, "operating_cash", 0, using="owner")
    statement = insert_statement(books, account, "2025-02", 0, 0, 0, using="owner")
    # Reconciled by the first staff member, the accountant.
    reconciliation = insert_reconciliation(
        books,
        statement,
        (0, 0, 0, 0),
        using="owner",
        reconciled_by_type="staff",
        reconciled_by_id=staff[0],
    )
    packet = insert_packet(books, "2025-01", using="owner")
    questionnaire = _insert(
        "lender_questionnaire",
        {
            "company_id": OWNER_COMPANY,
            "association_id": association_id,
            "unit_id": unit_id,
            "lender_name": "Tessway Mortgage",
            "received_date": "2025-02-10",
            "questions": json.dumps(["How many units are in the project?"]),
            "received_by_type": "system",
            "received_by_id": None,
        },
        "owner",
    )
    sheet = _insert(
        "questionnaire_answer_sheet",
        {
            "company_id": OWNER_COMPANY,
            "questionnaire_id": questionnaire,
            "as_of_period_id": periods["2025-01"],
            "answers": json.dumps(
                [
                    {
                        "question": 1,
                        "label": "not_found",
                        "answer": "No.",
                        "value": None,
                        "sources": [],
                    }
                ]
            ),
            "finalized_by_type": "system",
            "finalized_by_id": None,
        },
        "owner",
    )
    # Each of the four, recorded by the second staff member, the manager,
    # who did not reconcile.
    recorder = staff[1]
    return {
        "reconciliation_review": insert_review(
            OWNER_COMPANY, reconciliation, recorder, using="owner"
        ),
        "packet_delivery": insert_delivery(
            OWNER_COMPANY, packet, recorder, using="owner"
        ),
        "packet_ratification": insert_ratification(
            OWNER_COMPANY, packet, recorder, using="owner"
        ),
        "answer_sheet_delivery": insert_sheet_delivery(
            OWNER_COMPANY, sheet, recorder, using="owner"
        ),
        "the one who reconciled": staff[0],
        "the reconciliation": reconciliation,
        "its statement": statement,
        "its association": association_id,
    }


@pytest.mark.django_db(databases=["default", "owner"])
def test_rows_cannot_be_changed_by_the_owner_role() -> None:
    """protects=a record cannot be changed or deleted even by the role that
    holds every privilege, and that role, too, is refused a review by the
    person who reconciled and reads a row only inside its company's fence;
    fails_when=a table lacks the trigger that refuses an update or a
    delete, so that the owner role's statement is carried out, the table
    of the reviews lacks the trigger that refuses the reconciler, or the
    fence of one of the four is not forced, so that the owner role reads
    its rows with another company set;
    no_claim=rows written through the owner alias, in this test; the owner
    role can still drop a trigger.
    """
    made = _owner_rows()
    row_ids = {table: made[table] for table in SIGNOFF_TABLES}
    assert _current_user("owner") == "homeagent_owner"
    stored = signoff_rows("owner")
    assert [len(rows) for rows in stored.values()] == [1, 1, 1, 1]
    # The fence is forced: the owner role, too, reads a row of the four
    # only with the row's own company set.
    set_company(uuid4(), using="owner")
    assert signoff_rows("owner") == {table: [] for table in SIGNOFF_TABLES}
    set_company(OWNER_COMPANY, using="owner")
    assert signoff_rows("owner") == stored
    for table, row_id in row_ids.items():
        for sql in (
            f"UPDATE {table} SET created_at = now() WHERE id = %s",
            f"UPDATE {table} SET company_id = company_id WHERE id = %s",
            f"UPDATE {table} SET {RECORDER[table]} = {RECORDER[table]} WHERE id = %s",
            f"DELETE FROM {table} WHERE id = %s",
        ):
            with (
                pytest.raises(ProgrammingError, match=f"{table} is append-only"),
                transaction.atomic(using="owner"),
            ):
                run_sql(sql, [row_id], using="owner")
        # The statements did find a row: with nothing to touch they pass,
        # because a row-level trigger fires once per row.
        assert run_sql(f"DELETE FROM {table} WHERE id = %s", [uuid4()], "owner") == []
    for sql in (
        "UPDATE packet_delivery SET given_to = 'Another board'",
        "UPDATE packet_ratification SET ratified_on = '2099-01-01'",
        "UPDATE answer_sheet_delivery SET method = 'fax'",
        "DELETE FROM reconciliation_review",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    assert signoff_rows("owner") == stored

    # The owner role, too, is refused a review by the person who
    # reconciled: of one more reconciliation of that statement, by that
    # person, written here.
    books = Books(OWNER_COMPANY, made["its association"], {}, {})
    again = insert_reconciliation(
        books,
        made["its statement"],
        (0, 0, 0, 0),
        using="owner",
        reconciled_by_type="staff",
        reconciled_by_id=made["the one who reconciled"],
    )
    with (
        pytest.raises(ProgrammingError, match=NOT_THE_RECONCILER),
        transaction.atomic(using="owner"),
    ):
        insert_review(
            OWNER_COMPANY, again, made["the one who reconciled"], using="owner"
        )
    assert signoff_rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_tables() -> None:
    """protects=the four tables cannot be emptied, even by the role that
    holds every privilege, and neither can a table one of them references;
    fails_when=a `TRUNCATE` of one of the four, alone, with others or with
    `CASCADE`, is carried out for the owner role, or is refused by
    anything but the table's own trigger; a `TRUNCATE` of a reconciliation,
    a packet or an answer sheet alone is refused by anything but the
    reference to it, or with the tables that reference it by anything but
    a trigger;
    no_claim=the owner role can still drop a trigger.
    """
    # No fixture and no insert in this test: a TRUNCATE in the transaction
    # of an insert fails earlier, on pending trigger events.
    assert _current_user("owner") == "homeagent_owner"
    for sql, table in (
        ("TRUNCATE reconciliation_review", "reconciliation_review"),
        ("TRUNCATE reconciliation_review CASCADE", "reconciliation_review"),
        ("TRUNCATE packet_delivery", "packet_delivery"),
        ("TRUNCATE packet_delivery CASCADE", "packet_delivery"),
        ("TRUNCATE packet_ratification", "packet_ratification"),
        ("TRUNCATE packet_ratification CASCADE", "packet_ratification"),
        ("TRUNCATE answer_sheet_delivery", "answer_sheet_delivery"),
        ("TRUNCATE answer_sheet_delivery CASCADE", "answer_sheet_delivery"),
        (f"TRUNCATE {', '.join(SIGNOFF_TABLES)}", "reconciliation_review"),
        (
            "TRUNCATE answer_sheet_delivery, packet_ratification CASCADE",
            "answer_sheet_delivery",
        ),
        ("TRUNCATE packet_ratification, packet_delivery", "packet_ratification"),
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # A reconciliation, a packet and an answer sheet are each referenced by
    # a table of the four: alone, PostgreSQL refuses the truncate before it
    # asks any trigger; with the tables that reference it, the parent's own
    # trigger refuses it.
    for parent, children in (
        ("bank_reconciliation", "reconciliation_review"),
        ("board_packet", "packet_delivery, packet_ratification"),
        ("questionnaire_answer_sheet", "answer_sheet_delivery"),
    ):
        with (
            pytest.raises(NotSupportedError, match="foreign key"),
            transaction.atomic(using="owner"),
        ):
            run_sql(f"TRUNCATE {parent}", using="owner")
        with (
            pytest.raises(ProgrammingError, match=f"{parent} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(f"TRUNCATE {parent}, {children}", using="owner")
    # A packet with one of the two tables that reference it alone is still
    # refused for the other's reference.
    for sql in (
        "TRUNCATE board_packet, packet_delivery",
        "TRUNCATE board_packet, packet_ratification",
    ):
        with (
            pytest.raises(NotSupportedError, match="foreign key"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_triggers_and_privileges_exist() -> None:
    """protects=each of the four tables has what the migration gives it:
    its two append-only triggers, and the table of the reviews the trigger
    that refuses the one who reconciled; the app role's SELECT and INSERT
    and nothing else; the fence, forced; its key; its two same-company
    references; its checks; and no index beyond those of its keys and its
    three references;
    fails_when=a trigger, a grant, the fence or its forcing, a key, a
    reference or a check is missing or is another, the review's unique key
    is missing, or an index or a unique constraint was added;
    no_claim=the catalog is read; what each of them refuses is held by the
    other tests of this file.
    """
    tables = list(SIGNOFF_TABLES)
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal",
        [tables],
    )
    expected = [
        (table, f"{table}_{suffix}", "O", "signoffs_append_only")
        for table in tables
        for suffix in ("immutable", "no_truncate")
    ]
    expected.append(
        (
            "reconciliation_review",
            "reconciliation_review_not_the_reconciler",
            "O",
            "reconciliation_review_not_the_reconciler",
        )
    )
    assert sorted(triggers) == sorted(expected)
    assert len(triggers) == 9
    # What each trigger fires on: the first before an update or a delete of
    # a row, the second before a truncate, the third before an insert of a
    # row.
    events = dict(
        run_sql(
            "SELECT trigger_name, string_agg(event_manipulation, ',' "
            "ORDER BY event_manipulation) || ' ' || action_timing || ' ' || "
            "action_orientation FROM information_schema.triggers "
            "WHERE event_object_table = ANY(%s) GROUP BY trigger_name, "
            "action_timing, action_orientation",
            [tables],
        )
    )
    # A trigger on TRUNCATE is not in that view: the three it lists are
    # each table's row trigger and the reconciler's.
    assert events == {
        **{f"{table}_immutable": "DELETE,UPDATE BEFORE ROW" for table in tables},
        "reconciliation_review_not_the_reconciler": "INSERT BEFORE ROW",
    }
    grants: dict[str, list[str]] = {table: [] for table in tables}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [tables],
    ):
        grants[table].append(privilege)
    assert grants == {table: ["INSERT", "SELECT"] for table in tables}
    flags = run_sql(
        "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
        "WHERE relname = ANY(%s)",
        [tables],
    )
    assert sorted(flags) == [(table, True, True) for table in sorted(tables)]
    policies = run_sql(
        "SELECT tablename, policyname FROM pg_policies WHERE tablename = ANY(%s)",
        [tables],
    )
    assert sorted(policies) == [(table, "tenant_isolation") for table in sorted(tables)]
    constraints: dict[str, set[str]] = {table: set() for table in tables}
    # Django names its own single-column references with a hash: they are
    # counted and not named. Each table has three: to its company, to what
    # the row is a record of and to the person who recorded it.
    made_by_django = dict.fromkeys(tables, 0)
    # PostgreSQL 18 lists a column that must hold a value as a constraint
    # of the kind `n`: those are held by the rows of the test above, and
    # are left out here.
    for table, name, kind in run_sql(
        "SELECT conrelid::regclass::text, conname, contype FROM pg_constraint "
        "WHERE conrelid::regclass::text = ANY(%s) AND contype <> 'n'",
        [tables],
    ):
        if kind == "f" and not name.endswith("_same_company"):
            made_by_django[table] += 1
        else:
            constraints[table].add(name)
    assert made_by_django == dict.fromkeys(tables, 3)
    assert constraints == {
        table: {
            f"{table}_pkey",
            f"{table}_company_id_uniq",
            f"{table}_{PARENT[table][0]}_same_company",
            f"{table}_{RECORDER[table]}_same_company",
            *own,
        }
        for table, own in (
            ("reconciliation_review", {"reconciliation_review_reconciliation_uniq"}),
            (
                "packet_delivery",
                {"packet_delivery_method_check", "packet_delivery_given_to_check"},
            ),
            ("packet_ratification", set()),
            (
                "answer_sheet_delivery",
                {
                    "answer_sheet_delivery_method_check",
                    "answer_sheet_delivery_sent_to_check",
                },
            ),
        )
    }
    # What each same-company reference points at, and that it holds at
    # once: it is not deferred.
    references = {
        (table, name): (target, deferrable)
        for table, name, target, deferrable in run_sql(
            "SELECT conrelid::regclass::text, conname, confrelid::regclass::text, "
            "condeferrable FROM pg_constraint WHERE contype = 'f' "
            "AND conname LIKE %s AND conrelid::regclass::text = ANY(%s)",
            ["%_same_company", tables],
        )
    }
    assert references == {
        **{
            (table, f"{table}_{PARENT[table][0]}_same_company"): (
                PARENT[table][1],
                False,
            )
            for table in tables
        },
        **{
            (table, f"{table}_{RECORDER[table]}_same_company"): ("staff_user", False)
            for table in tables
        },
    }
    assert len(references) == 8
    # The fence test knows the four tables and their eight references.
    for table in tables:
        assert FENCED_TABLES[table] == ("company_id", 1)
        assert (table, *PARENT[table]) in SAME_COMPANY_REFERENCES
        assert (table, RECORDER[table], "staff_user") in SAME_COMPANY_REFERENCES
    assert (
        len([row for row in SAME_COMPANY_REFERENCES if row[0] in SIGNOFF_TABLES]) == 8
    )
    # No index beyond the keys' and the one Django gives each of the three
    # references; the reviews have their unique key's as well.
    indexes = dict(
        run_sql(
            "SELECT tablename, count(*) FROM pg_indexes WHERE tablename = ANY(%s) "
            "GROUP BY 1",
            [tables],
        )
    )
    assert indexes == {
        "reconciliation_review": 6,
        "packet_delivery": 5,
        "packet_ratification": 5,
        "answer_sheet_delivery": 5,
    }


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_the_tables_are_fenced(two_companies: TwoCompanies) -> None:
    """protects=a company reads and writes only its own records of who
    checked and what was sent, by raw SQL, through the three readings and
    through the four commands;
    fails_when=another company's row is returned anywhere, a row can be
    written for the other company or can name its reconciliation, its
    packet, its answer sheet or its staff member, or a command that names
    the other company's reconciliation, packet or sheet is carried out or
    changes a row of either company;
    no_claim=two companies from the fixture, each with one row of each
    table.
    """
    a, b = two_companies.a, two_companies.b
    for company, other in ((a, b), (b, a)):
        # What the other company holds, read as that company, before
        # anything is tried from this one.
        set_company(other.id)
        the_others = signoff_rows()
        # By raw SQL: its own row of each table, and nothing of the other
        # company's, also when asked for by id, by parent or by recorder.
        set_company(company.id)
        own = signoff_rows()
        assert {table: [row[0] for row in rows] for table, rows in own.items()} == {
            table: [_own_row(company, table)] for table in SIGNOFF_TABLES
        }
        for table in SIGNOFF_TABLES:
            assert run_sql(f"SELECT DISTINCT company_id FROM {table}") == [
                (company.id,)
            ]
            for column, value in (
                ("company_id", other.id),
                ("id", _own_row(other, table)),
                (PARENT[table][0], _parent_of(other, table)),
                (RECORDER[table], other.admin_id),
            ):
                assert (
                    run_sql(f"SELECT 1 FROM {table} WHERE {column} = %s", [value]) == []
                ), (table, column)
        for table, insert in INSERTS.items():
            # A row of the other company cannot be written from here.
            with (
                pytest.raises(ProgrammingError, match="row-level security"),
                transaction.atomic(),
            ):
                insert(other.id, _parent_of(other, table), other.admin_id)
            # And a row of this company cannot name the other's person.
            if table in ANY_NUMBER:
                _refused(
                    f"{table}_{RECORDER[table]}_same_company",
                    insert,
                    company.id,
                    _parent_of(company, table),
                    other.admin_id,
                )
            # Nor the other's reconciliation, packet or sheet.
            _refused(
                f"{table}_{PARENT[table][0]}_same_company",
                insert,
                company.id,
                _parent_of(other, table),
                company.admin_id,
            )
        # A command that names the other company's reconciliation, packet
        # or sheet ends `not_found` and changes no row of either.
        admin = staff_actor(company.admin_id)
        for command, payload in (
            (REVIEW, review_payload(other.reconciliation_id)),
            (
                GIVEN,
                {
                    "board_packet_id": str(other.board_packet_id),
                    "given_on": GIVEN_ON,
                    "method": "email",
                    "given_to": "The five directors",
                },
            ),
            (
                RATIFIED,
                {
                    "board_packet_id": str(other.board_packet_id),
                    "ratified_on": RATIFIED_ON,
                },
            ),
            (
                SENT,
                {
                    "answer_sheet_id": str(other.answer_sheet_id),
                    "sent_on": SENT_ON,
                    "method": "email",
                    "sent_to": "Larkmoor Home Loans",
                },
            ),
        ):
            outcome = run_command(command, payload, admin)
            assert (outcome.outcome, outcome.error_code) == (
                "rejected_invalid",
                "not_found",
            ), (command, outcome)
        assert signoff_rows() == own
        set_company(other.id)
        assert signoff_rows() == the_others
        assert {
            table: [row[0] for row in rows] for table, rows in the_others.items()
        } == {table: [_own_row(other, table)] for table in SIGNOFF_TABLES}

    # The same commands on the company's own rows are carried out: what was
    # refused above was the other company's row, and not the payload.
    set_company(a.id)
    admin = staff_actor(a.admin_id)
    for command, payload in (
        (GIVEN, given_payload(a.board_packet_id)),
        (RATIFIED, ratified_payload(a.board_packet_id)),
        (SENT, sent_payload(a.answer_sheet_id)),
    ):
        assert run_command(command, payload, admin).outcome == "executed", command

    set_company(None)
    for table in SIGNOFF_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}") == []

    # Through the three readings: each company's admin reads its own
    # records, and nothing of the other's.
    for company, other in ((b, a), (a, b)):
        client = ApiClient()
        assert client.login(company.admin_email).status_code == 200
        bank = client.get(
            f"/api/bank-accounts/{company.bank_account_id}/reconciliation",
            {"period": "2025-01"},
        )
        assert bank.status_code == 200, bank.content
        review = bank.json()["review"]
        assert (
            review["reconciliation_id"],
            review["reconciled_by"],
            review["reviewed_by"]["id"],
        ) == (
            str(company.reconciliation_id),
            {"type": "system", "id": None, "label": None},
            str(company.admin_id),
        )
        listed = client.get(
            f"/api/associations/{company.association_ids[1]}/board-packets"
        )
        assert listed.status_code == 200, listed.content
        (item,) = listed.json()["items"]
        assert item["id"] == str(company.board_packet_id)
        # Company A recorded a second delivery and a second ratification
        # above: its own, and the fixture's after them.
        deliveries = [entry["id"] for entry in item["deliveries"]]
        ratifications = [entry["id"] for entry in item["ratifications"]]
        assert deliveries[-1] == str(company.packet_delivery_id)
        assert ratifications[-1] == str(company.packet_ratification_id)
        assert len(deliveries) == len(ratifications) == (2 if company is a else 1)
        assert {
            entry["recorded_by"]["id"]
            for entry in item["deliveries"] + item["ratifications"]
        } == {str(company.admin_id)}
        opened = client.get(f"/api/lender-questionnaires/{company.questionnaire_id}")
        assert opened.status_code == 200, opened.content
        sheet = opened.json()["answer_sheet"]
        assert sheet["id"] == str(company.answer_sheet_id)
        assert sheet["company_name"] == company.name
        sent = [entry["id"] for entry in sheet["deliveries"]]
        assert sent[-1] == str(company.sheet_delivery_id)
        assert len(sent) == (2 if company is a else 1)
        assert {entry["recorded_by"]["id"] for entry in sheet["deliveries"]} == {
            str(company.admin_id)
        }
        # No id of the other company's stands anywhere in the three answers.
        text = bank.content + listed.content + opened.content
        for foreign in (
            other.id,
            other.admin_id,
            other.reconciliation_id,
            other.review_id,
            other.board_packet_id,
            other.packet_delivery_id,
            other.packet_ratification_id,
            other.answer_sheet_id,
            other.sheet_delivery_id,
        ):
            assert str(foreign).encode() not in text, foreign
        assert other.name.encode() not in text
        for path in (
            f"/api/bank-accounts/{other.bank_account_id}/reconciliation?period=2025-01",
            f"/api/associations/{other.association_ids[1]}/board-packets",
            f"/api/lender-questionnaires/{other.questionnaire_id}",
        ):
            answer = client.get(path)
            assert answer.status_code == 404, path
            assert answer.json() == {"detail": "not found"}
