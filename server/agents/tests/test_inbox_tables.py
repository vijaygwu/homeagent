"""The two tables of the inbox's next step in the database itself (I2-8,
I2-9 of docs/specs/i2-a-next-step-in-the-inbox.md): what a person did with
an email, and that a person called two emails different invoices. Both are
append-only for every role, both are fenced, an email is finished once, a
bill is named by one email, and their checks keep a row well formed.
Checked with rows written by raw SQL, around the commands. Every test here
is rolled back.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, NotSupportedError, ProgrammingError, transaction

from agents.models import DifferentInvoices, EmailHandling
from conftest import TwoCompanies, run_command, staff_actor
from ledger.tests.books import run_sql
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

INBOX_TABLES = ("email_handling", "different_invoices")
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e6")
THE_THREE = ("mark_email_recorded", "mark_email_set_aside", "mark_emails_different")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in INBOX_TABLES
    }


def _insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    inserted: UUID = row_id
    return inserted


def _email(company_id: UUID, source_key: str, using: str = "default") -> UUID:
    """An email written by raw SQL: one that no person has finished."""
    return _insert(
        "inbound_email",
        {
            "company_id": company_id,
            "source_key": source_key,
            "received_date": "2025-03-10",
            "from_address": "billing@example.com",
            "subject": "Invoice",
            "body": "An invoice",
        },
        using,
    )


def _handling(
    company_id: UUID, email_id: UUID, staff_id: UUID, **columns: Any
) -> dict[str, Any]:
    """A well-formed row of an email that was set aside, unless `columns`
    say otherwise."""
    return {
        "company_id": company_id,
        "email_id": email_id,
        "kind": "set_aside",
        "bill_id": None,
        "reason": "not_invoice",
        "note": None,
        "staff_user_id": staff_id,
        **columns,
    }


def _pair(company_id: UUID, one: UUID, other: UUID, staff_id: UUID) -> dict[str, Any]:
    """A pair in its one form: the smaller id first."""
    return {
        "company_id": company_id,
        "first_email_id": min(one, other),
        "second_email_id": max(one, other),
        "staff_user_id": staff_id,
    }


def _refused(constraint: str, table: str, row: dict[str, Any]) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        _insert(table, row)
    assert _constraint(error.value) == constraint, (constraint, row)


# --- Append-only (I2-8) ----------------------------------------------------------


@pytest.mark.django_db
def test_neither_table_can_be_changed_by_the_app_role(
    two_companies: TwoCompanies,
) -> None:
    """protects=I2-8 and rule 2 of the piece: what a person did with an
    email stays as it was recorded: the app role cannot `UPDATE`, `DELETE`
    or `TRUNCATE` a handling or a pair;
    fails_when=one of the statements below is carried out, by raw SQL or
    through the ORM, as when `UPDATE` is left granted on `email_handling`,
    or a row of either table is not as it was afterwards;
    no_claim=company A's one handling and one pair, of the fixture.
    """
    set_company(two_companies.a.id)
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    stored = _rows()
    assert all(len(rows) == 1 for rows in stored.values())
    attempts = [
        "UPDATE email_handling SET reason = 'duplicate'",
        "UPDATE email_handling SET kind = 'recorded_by_hand'",
        "DELETE FROM email_handling",
        "TRUNCATE email_handling",
        "TRUNCATE email_handling CASCADE",
        "UPDATE different_invoices SET first_email_id = second_email_id",
        "DELETE FROM different_invoices",
        "TRUNCATE different_invoices",
        "TRUNCATE email_handling, different_invoices",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        EmailHandling.objects.update(reason="duplicate")
    with pytest.raises(ProgrammingError), transaction.atomic():
        EmailHandling.objects.all().delete()
    with pytest.raises(ProgrammingError), transaction.atomic():
        DifferentInvoices.objects.all().delete()
    assert _rows() == stored


@pytest.mark.django_db
def test_the_app_role_holds_select_and_insert_alone() -> None:
    """protects=I2-8: what the migration leaves the app role on both
    tables is `SELECT` and `INSERT`;
    fails_when=the app role holds another privilege on either table, or
    lacks one of the two;
    no_claim=the grants as `information_schema` gives them.
    """
    for table in INBOX_TABLES:
        granted = {
            str(privilege)
            for (privilege,) in run_sql(
                "SELECT privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = 'homeagent_app' AND table_name = %s",
                [table],
            )
        }
        assert granted == {"SELECT", "INSERT"}, table


def _owner_rows() -> dict[str, UUID]:
    """A company with two emails, a handling of the first and the pair of
    the two, written through the owner alias, which the fixtures'
    uncommitted rows are invisible to."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Inbox Management')",
        [OWNER_COMPANY],
        "owner",
    )
    ((staff_id,),) = run_sql(
        "INSERT INTO staff_user (company_id, email, password, role) "
        "VALUES (%s, %s, 'unusable', 'manager') RETURNING id",
        [OWNER_COMPANY, f"owner-inbox-{uuid4().hex[:8]}@example.com"],
        "owner",
    )
    first = _email(OWNER_COMPANY, "raw:1", "owner")
    second = _email(OWNER_COMPANY, "raw:2", "owner")
    return {
        "email_handling": _insert(
            "email_handling", _handling(OWNER_COMPANY, first, staff_id), "owner"
        ),
        "different_invoices": _insert(
            "different_invoices", _pair(OWNER_COMPANY, first, second, staff_id), "owner"
        ),
    }


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_update_or_delete_a_handling_or_a_pair() -> None:
    """protects=I2-8: both tables are append-only for every role, the
    owner role included;
    fails_when=the owner role's `UPDATE` or `DELETE` of a row of either
    table is carried out, or is refused by anything but the table's own
    trigger;
    no_claim=rows written through the owner alias, in this test.
    """
    ids = _owner_rows()
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    stored = _rows("owner")
    statements = [
        ("email_handling", "UPDATE email_handling SET reason = 'other' WHERE id = %s"),
        ("email_handling", "DELETE FROM email_handling WHERE id = %s"),
        (
            "different_invoices",
            "UPDATE different_invoices SET created_at = now() WHERE id = %s",
        ),
        ("different_invoices", "DELETE FROM different_invoices WHERE id = %s"),
    ]
    for table, sql in statements:
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [ids[table]], "owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_a_handling_or_a_pair() -> None:
    """protects=I2-8: the owner role is refused a `TRUNCATE` of each
    table, alone, by that table's own trigger;
    fails_when=a truncate of either table is carried out, or ends in
    anything but the trigger's error of the table it names first;
    no_claim=no row is inserted here: a truncate in the transaction of an
    insert fails earlier, on pending trigger events. Nothing references
    either table, so each is reached alone.
    """
    by_trigger = [
        ("email_handling", "TRUNCATE email_handling"),
        ("different_invoices", "TRUNCATE different_invoices"),
        ("email_handling", "TRUNCATE email_handling, different_invoices"),
        ("different_invoices", "TRUNCATE different_invoices, email_handling"),
        ("email_handling", "TRUNCATE email_handling CASCADE"),
        ("different_invoices", "TRUNCATE different_invoices CASCADE"),
    ]
    for table, sql in by_trigger:
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # An email is referenced by both tables, so with its coding alone
    # PostgreSQL refuses the emails before it asks any trigger; and so it
    # refuses a bill with the two tables of its approval and its payment
    # alone, since what a person did with an email names a bill.
    for sql in (
        "TRUNCATE inbound_email, invoice_coding",
        "TRUNCATE inbound_email, invoice_coding, email_handling",
        "TRUNCATE vendor_bill, vendor_bill_approval, vendor_payment",
    ):
        with (
            pytest.raises(NotSupportedError, match="foreign key"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_both_tables_have_their_append_only_triggers() -> None:
    """protects=I2-8: each table has its two triggers, enabled, on the
    function that raises for every role;
    fails_when=a trigger is missing, disabled, on another function, or
    either table has a trigger more;
    no_claim=the triggers as the catalog lists them.
    """
    found = {
        (str(table), str(name), str(enabled), str(function))
        for table, name, enabled, function in run_sql(
            "SELECT c.relname, t.tgname, t.tgenabled, p.proname FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid "
            "WHERE NOT t.tgisinternal AND c.relname = ANY(%s)",
            [list(INBOX_TABLES)],
        )
    }
    assert found == {
        (table, f"{table}_{suffix}", "O", "agents_append_only")
        for table in INBOX_TABLES
        for suffix in ("immutable", "no_truncate")
    }


# --- What the database refuses (I2-8) ---------------------------------------------


@pytest.mark.django_db
def test_the_database_refuses_a_handling_that_is_not_well_formed(
    two_companies: TwoCompanies,
) -> None:
    """protects=I2-8: an email is finished once, a bill is named by one
    email, and a handling's fields go with its kind, whatever writes the
    row;
    fails_when=the database takes a second handling of one email, a
    second email that names one bill, a kind outside the two, a recorded
    row with no bill or a set-aside row with one, a set-aside row with no
    reason or a recorded row with one, a reason outside the four, a note
    with a reason that is not `other`, `other` with no note, an empty note
    or one of 201 characters; or refuses a well-formed row of either kind;
    no_claim=rows written by raw SQL as the app role, for company A; the
    bill is the fixture's own.
    """
    a = two_companies.a
    set_company(a.id)
    emails = [_email(a.id, f"raw:{number}") for number in range(6)]

    def handling(email_id: UUID, **columns: Any) -> dict[str, Any]:
        return _handling(a.id, email_id, a.admin_id, **columns)

    recorded = {"kind": "recorded_by_hand", "bill_id": a.bill_id, "reason": None}
    for constraint, columns in (
        ("email_handling_kind_check", {"kind": "approved", "reason": None}),
        # A recorded row with no bill, and a set-aside row with one.
        ("email_handling_bill_of_kind_check", {**recorded, "bill_id": None}),
        ("email_handling_bill_of_kind_check", {"bill_id": a.bill_id}),
        # A set-aside row with no reason, and a recorded row with one.
        ("email_handling_reason_of_kind_check", {"reason": None}),
        ("email_handling_reason_of_kind_check", {**recorded, "reason": "duplicate"}),
        ("email_handling_reason_check", {"reason": "spam"}),
        # A note goes with `other`, and with nothing else.
        ("email_handling_note_check", {"reason": "duplicate", "note": "Seen before"}),
        ("email_handling_note_check", {"reason": "other", "note": None}),
        ("email_handling_note_check", {"reason": "other", "note": ""}),
        ("email_handling_note_check", {"reason": "other", "note": "n" * 201}),
        ("email_handling_note_check", {**recorded, "note": "A note"}),
    ):
        _refused(constraint, "email_handling", handling(emails[0], **columns))

    # Both well-formed shapes are taken: a set-aside row for each of the
    # four reasons, the note of `other` at its longest, and a recorded row.
    _insert("email_handling", handling(emails[0]))
    _insert("email_handling", handling(emails[1], reason="duplicate"))
    _insert("email_handling", handling(emails[2], reason="wrong_company"))
    _insert("email_handling", handling(emails[3], reason="other", note="n" * 200))
    _insert("email_handling", handling(emails[4], **recorded))
    # An email is finished once, whatever the second row says.
    _refused("email_handling_email_uniq", "email_handling", handling(emails[0]))
    _refused(
        "email_handling_email_uniq",
        "email_handling",
        handling(emails[0], reason="other", note="Again"),
    )
    # A bill is named by one email.
    _refused(
        "email_handling_bill_uniq", "email_handling", handling(emails[5], **recorded)
    )
    # Two rows with no bill stand apart: four are stored above.
    assert EmailHandling.objects.filter(bill_id__isnull=True).count() == 5


@pytest.mark.django_db
def test_the_database_refuses_a_pair_that_is_not_in_its_one_form(
    two_companies: TwoCompanies,
) -> None:
    """protects=I2-8: a pair that was called different has one form, the
    smaller id first, and is stored once;
    fails_when=the database takes a pair whose first id is not the
    smaller, an email paired with itself, or a pair a second time;
    no_claim=rows written by raw SQL as the app role, for company A.
    """
    a = two_companies.a
    set_company(a.id)
    one, other = sorted(_email(a.id, f"raw:{number}") for number in range(2))
    assert one < other
    backwards = {**_pair(a.id, one, other, a.admin_id)}
    backwards["first_email_id"], backwards["second_email_id"] = other, one
    _refused("different_invoices_order_check", "different_invoices", backwards)
    _refused(
        "different_invoices_order_check",
        "different_invoices",
        {**_pair(a.id, one, other, a.admin_id), "second_email_id": one},
    )
    _insert("different_invoices", _pair(a.id, one, other, a.admin_id))
    _refused(
        "different_invoices_pair_uniq",
        "different_invoices",
        _pair(a.id, one, other, a.admin_id),
    )
    # The database compares two ids as Python does: the row's first is the
    # smaller of the two as a command orders them.
    assert run_sql("SELECT %s::uuid < %s::uuid", [one, other]) == [(True,)]


# --- The fence (I2-9) ------------------------------------------------------------


@pytest.mark.django_db
def test_both_tables_stay_inside_their_company(two_companies: TwoCompanies) -> None:
    """protects=I2-9 and ledger rule 8: what a person did with an email,
    and a pair that was called different, never cross a company;
    fails_when=the fence's lists lack one of the two tables or one of
    their six references; the fixture's rows are not the ones the spec
    names; a row with another company's id is taken; a row that names
    another company's email, bill or staff member is taken; with company
    A set a row of B is seen; or one of the three commands, given an email
    of company B, ends anything but `not_found` or changes a row of B;
    no_claim=the two companies of the fixture; the fence's own tests,
    which pass with the two tables in their lists, hold every fenced table
    to its rows.
    """
    a, b = two_companies.a, two_companies.b
    for table in INBOX_TABLES:
        assert FENCED_TABLES[table] == ("company_id", 1)
    assert {
        ("email_handling", "email_id", "inbound_email"),
        ("email_handling", "bill_id", "vendor_bill"),
        ("email_handling", "staff_user_id", "staff_user"),
        ("different_invoices", "first_email_id", "inbound_email"),
        ("different_invoices", "second_email_id", "inbound_email"),
        ("different_invoices", "staff_user_id", "staff_user"),
    } <= SAME_COMPANY_REFERENCES

    # The fixture's rows: the second email set aside as sent to the wrong
    # company, and the pair of the two emails, each by the admin.
    for company, other in ((a, b), (b, a)):
        set_company(company.id)
        assert run_sql(
            "SELECT email_id, kind, bill_id, reason, note, staff_user_id "
            "FROM email_handling"
        ) == [
            (
                company.set_aside_email_id,
                "set_aside",
                None,
                "wrong_company",
                None,
                company.admin_id,
            )
        ]
        assert run_sql(
            "SELECT first_email_id, second_email_id, staff_user_id "
            "FROM different_invoices"
        ) == [
            (
                min(company.email_id, company.set_aside_email_id),
                max(company.email_id, company.set_aside_email_id),
                company.admin_id,
            )
        ]
        # None of the other company's rows is seen.
        assert not EmailHandling.objects.filter(
            email_id=other.set_aside_email_id
        ).exists()
        assert not DifferentInvoices.objects.filter(
            staff_user_id=other.admin_id
        ).exists()

    set_company(a.id)
    mine = _email(a.id, "raw:mine")
    second = _email(a.id, "raw:second")
    # A row with another company's id.
    for table, row in (
        ("email_handling", _handling(b.id, mine, a.admin_id)),
        ("different_invoices", _pair(b.id, mine, second, a.admin_id)),
    ):
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            _insert(table, row)
    # A row that names another company's email, bill or staff member.
    recorded = {"kind": "recorded_by_hand", "reason": None}
    for constraint, table, row in (
        (
            "email_handling_email_id_same_company",
            "email_handling",
            _handling(a.id, b.email_id, a.admin_id),
        ),
        (
            "email_handling_bill_id_same_company",
            "email_handling",
            _handling(a.id, mine, a.admin_id, bill_id=b.bill_id, **recorded),
        ),
        (
            "email_handling_staff_user_id_same_company",
            "email_handling",
            _handling(a.id, mine, b.admin_id),
        ),
        (
            "different_invoices_staff_user_id_same_company",
            "different_invoices",
            _pair(a.id, mine, second, b.admin_id),
        ),
    ):
        _refused(constraint, table, row)
    # One of a pair's two emails is another company's, as its first and as
    # its second.
    for theirs in (b.email_id, b.set_aside_email_id):
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            _insert("different_invoices", _pair(a.id, mine, theirs, a.admin_id))
        assert _constraint(error.value) in (
            "different_invoices_first_email_id_same_company",
            "different_invoices_second_email_id_same_company",
        )

    # Each of the three commands, given an email of company B.
    set_company(b.id)
    theirs_before = _rows()
    set_company(a.id)
    admin = staff_actor(a.admin_id)
    payloads = {
        "mark_email_recorded": {"email_id": str(b.email_id)},
        "mark_email_set_aside": {
            "email_id": str(b.email_id),
            "reason": "duplicate",
            "note": None,
        },
        "mark_emails_different": {
            "email_id": str(mine),
            "other_email_id": str(b.email_id),
        },
    }
    assert set(payloads) == set(THE_THREE)
    stored = _rows()
    for command, payload in payloads.items():
        outcome = run_command(command, payload, admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "not_found",
        ), command
    assert _rows() == stored
    set_company(b.id)
    assert _rows() == theirs_before
