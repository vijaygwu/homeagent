"""Rows of the vendor portal's four tables written by raw SQL, around the
commands, for the tests of what the database itself holds
(docs/specs/m3-5-a-vendors-own-view.md, "Fixture", and
docs/specs/m3-6-a-vendor-sends-an-invoice.md).

Each table has a function that gives a row the database accepts, as a
dictionary of its columns, and one that inserts it. `one_of_each` writes
one invite, one login, one submission and its return for a vendor of the
company it is handed: the tests' fixture holds no row of the four tables,
so a test that asks a row of every fenced table gives its company these,
beside the helpers the earlier pieces gave those tests.

An invite names a staff member. `a_staff_member` of the inspections' rows
gives the company's own, and writes one by raw SQL only where the company
has none; `a_vendor` here does the same for a vendor.

Not a test module. Every name and address here is made up, and no password
is: a login written here holds Django's unusable password.
"""

from typing import Any
from uuid import UUID, uuid4

from django.contrib.auth.hashers import make_password

from inspections.tests.raw_rows import a_staff_member
from vendorportal.tests.support import run_sql


def insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    """Insert one row by raw SQL and return its id."""
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def a_vendor(company_id: UUID, using: str = "default") -> UUID:
    """The company's vendor of the lowest id, or, where it has none, one
    written here, with an address of its own at example.com."""
    found = run_sql(
        "SELECT id FROM vendor WHERE company_id = %s ORDER BY id LIMIT 1",
        [company_id],
        using,
    )
    if found:
        vendor_id = found[0][0]
        assert isinstance(vendor_id, UUID)
        return vendor_id
    return insert(
        "vendor",
        {
            "company_id": company_id,
            "name": f"Raw Row Vendor {company_id.hex[:8]}",
            "trade": "plumbing",
            "email": f"raw-row-vendor-{company_id.hex}@example.com",
        },
        using,
    )


# --- A row the database accepts, table by table -------------------------------


def invite_row(
    company_id: UUID, vendor_id: UUID, staff_user_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """An invite of a vendor by a staff member, to an address of its own:
    no two calls give the same address. Its two times are the database's."""
    return {
        "company_id": company_id,
        "vendor_id": vendor_id,
        "email": f"raw-invite-{uuid4().hex}@example.com",
        "invited_by_id": staff_user_id,
        **columns,
    }


def login_row(company_id: UUID, vendor_id: UUID, /, **columns: Any) -> dict[str, Any]:
    """A vendor's login that is on, with an address of its own and Django's
    unusable password, set by no invite."""
    return {
        "company_id": company_id,
        "vendor_id": vendor_id,
        "email": f"raw-login-{uuid4().hex}@example.com",
        "password": make_password(None),
        **columns,
    }


def submission_row(
    company_id: UUID, login_id: UUID, vendor_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """An invoice a vendor sent for an association whose name it typed,
    with a number of its own: no two calls give the same number."""
    return {
        "company_id": company_id,
        "login_id": login_id,
        "vendor_id": vendor_id,
        "other_association": "A Made-up Association",
        "invoice_number": f"RAW-{uuid4().hex[:12]}",
        "invoice_date": "2025-03-10",
        "amount_cents": 12_500,
        "description": "Made-up work",
        "sent_on": "2025-03-11",
        **columns,
    }


def return_row(
    company_id: UUID, submission_id: UUID, staff_user_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A submission a person returned."""
    return {
        "company_id": company_id,
        "submission_id": submission_id,
        "reason": "The amount does not match the work order.",
        "staff_user_id": staff_user_id,
        **columns,
    }


# --- The same, inserted ---------------------------------------------------------


def insert_invite(
    company_id: UUID,
    vendor_id: UUID,
    staff_user_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "vendor_portal_invite",
        invite_row(company_id, vendor_id, staff_user_id, **columns),
        using,
    )


def insert_login(
    company_id: UUID, vendor_id: UUID, /, using: str = "default", **columns: Any
) -> UUID:
    return insert(
        "vendor_portal_user", login_row(company_id, vendor_id, **columns), using
    )


def one_of_each(
    company_id: UUID,
    vendor_id: UUID | None = None,
    staff_user_id: UUID | None = None,
    using: str = "default",
) -> dict[str, UUID]:
    """One row of each of the four tables for a company, by raw SQL: the id
    of each, by its table, the first two in the order of
    `VENDOR_PORTAL_TABLES`.

    An invite of a vendor of the company and that vendor's login, whose
    password the invite set, as a used link leaves the two, and an invoice
    that login sent and a person returned. The vendor and
    the staff member are the ones given, or the company's own of the lowest
    id, and each is written here, by raw SQL, only where the company has
    none: for a company of the tests' fixture no row is written outside the
    four tables.
    """
    vendor = vendor_id or a_vendor(company_id, using)
    staff_member = staff_user_id or a_staff_member(company_id, using)
    invited = invite_row(company_id, vendor, staff_member)
    invite = insert("vendor_portal_invite", invited, using)
    # The login's address is its invite's, as `set_password` leaves it.
    login = insert_login(
        company_id,
        vendor,
        using=using,
        email=invited["email"],
        password_invite_id=invite,
    )
    submission = insert(
        "vendor_submission", submission_row(company_id, login, vendor), using
    )
    returned = insert(
        "vendor_submission_return",
        return_row(company_id, submission, staff_member),
        using,
    )
    return {
        "vendor_portal_invite": invite,
        "vendor_portal_user": login,
        "vendor_submission": submission,
        "vendor_submission_return": returned,
    }
