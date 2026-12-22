"""The vendor portal's two tables in the database itself (criterion 1 of
docs/specs/m3-5-a-vendors-own-view.md): an invite is append-only for every
role, a login is never deleted by the app role, both are fenced with `FORCE`
like every other table, no function reads them across companies, and their
keys, checks and references hold against rows written by raw SQL, around
the commands and around vendorportal/logins.py. And the migration that made
them, read as it is written: it adds the two tables and changes no table
that exists.

The sibling of `portal/tests/test_tables.py`, test for test, with a vendor
in a person's place. The tests' fixture holds no row of the two tables, so
a test that needs a company to hold one gives it `one_of_each`.
"""

import datetime
import re
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.contrib.auth.hashers import make_password
from django.db import (
    IntegrityError,
    NotSupportedError,
    ProgrammingError,
    migrations,
    transaction,
)
from django.db.migrations.loader import MigrationLoader

from actions.tests.world import World
from conftest import TwoCompanies
from tenancy.context import set_company
from tenancy.rls import RLS_NOT_FORCED
from vendorportal.models import VendorPortalInvite, VendorPortalUser
from vendorportal.tests.raw_rows import insert, one_of_each
from vendorportal.tests.support import (
    VENDOR_PASSWORD,
    VENDOR_PORTAL_TABLES,
    insert_invite,
    invite,
    login_row,
    new_vendor,
    run_sql,
    signed_up,
    vendor_portal_rows,
)

# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000c9")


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


def _raw_invite(
    company_id: UUID, vendor_id: UUID, invited_by_id: UUID | None, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "vendor_id": vendor_id,
        "email": "raw@example.com",
        "invited_by_id": invited_by_id,
        **columns,
    }


def _raw_login(company_id: UUID, vendor_id: UUID, **columns: Any) -> dict[str, Any]:
    """A login as shutting access before any password leaves it: no email,
    no invite, an unusable password."""
    return {
        "company_id": company_id,
        "vendor_id": vendor_id,
        "email": None,
        "password": make_password(None),
        "password_invite_id": None,
        **columns,
    }


def _refused(constraint: str, table: str, row: dict[str, Any]) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(table, row)
    assert _constraint(error.value) == constraint, (constraint, _column(error.value))


def _one_of_each(company_id: UUID) -> tuple[UUID, UUID, str]:
    """One invite and the login it set, for the company's own vendor, by raw
    SQL: the fixture holds no row of the two tables. Returns the invite's
    id, the login's id and the login's address. Sets that company and leaves
    it set."""
    set_company(company_id)
    made = one_of_each(company_id)
    ((email,),) = run_sql(
        "SELECT email FROM vendor_portal_user WHERE id = %s",
        [made["vendor_portal_user"]],
    )
    return made["vendor_portal_invite"], made["vendor_portal_user"], str(email)


def _owner_invite() -> UUID:
    """A company with one staff user, one vendor and one invite, written
    through the owner alias. Returns the invite's id."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Vendor Portal Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    staff_id = insert(
        "staff_user",
        {
            "company_id": OWNER_COMPANY,
            "email": f"owner-role-{uuid4().hex[:8]}@example.com",
            "password": make_password(None),
            "role": "admin",
        },
        using="owner",
    )
    vendor_id = insert(
        "vendor",
        {
            "company_id": OWNER_COMPANY,
            "name": "Owner Role Vendor",
            "trade": "plumbing",
            "email": "owner-role-vendor@example.com",
        },
        using="owner",
    )
    return insert(
        "vendor_portal_invite",
        _raw_invite(OWNER_COMPANY, vendor_id, staff_id),
        using="owner",
    )


# --- The card ------------------------------------------------------------------


@pytest.mark.django_db(databases=["default", "owner"])
def test_vendor_portal_tables_rules(world: World, two_companies: TwoCompanies) -> None:
    """protects=the two tables keep their rules against raw SQL, and no
    vendor's login is readable outside its company;
    fails_when=a forbidden row or change is accepted, or a table is fenced
    without `FORCE`;
    no_claim=the owner role can still drop a trigger.
    """
    company_id = world.company.id
    admin_id = world.staff_ids["admin"]
    assert _current_user() == "homeagent_app"
    # Each company is given one invite and the login it set.
    _, their_login, theirs = _one_of_each(two_companies.b.id)
    _one_of_each(company_id)

    # An invite cannot be changed or deleted by the app role, and a login
    # cannot be deleted by it.
    stored = vendor_portal_rows()
    assert all(len(rows) == 1 for rows in stored.values())
    for sql in (
        "UPDATE vendor_portal_invite SET email = 'changed@example.com'",
        "UPDATE vendor_portal_invite SET expires_at = expires_at + interval '1 day'",
        "UPDATE vendor_portal_invite SET created_at = now()",
        "DELETE FROM vendor_portal_invite",
        "TRUNCATE vendor_portal_invite",
        "TRUNCATE vendor_portal_invite CASCADE",
        "DELETE FROM vendor_portal_user",
        "TRUNCATE vendor_portal_user",
        "TRUNCATE vendor_portal_invite, vendor_portal_user",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        VendorPortalInvite.objects.update(email="changed@example.com")
    # By the models, a login nothing was sent from: one an invoice was sent
    # from is refused by Django before it asks the database.
    with transaction.atomic():
        unused = insert(
            "vendor_portal_user", _raw_login(company_id, new_vendor(world).vendor_id)
        )
        set_company(company_id)
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            VendorPortalUser.objects.filter(pk=unused).delete()
        transaction.set_rollback(True)
    assert vendor_portal_rows() == stored

    # The fence: both tables are fenced with FORCE, so the role that owns
    # them is held by the policy as well, and the staff table is still the
    # only one that is not.
    flags = {
        str(name): (bool(enabled), bool(forced))
        for name, enabled, forced in run_sql(
            "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE relname IN "
            "('vendor_portal_invite', 'vendor_portal_user', 'staff_user')"
        )
    }
    assert flags == {
        "vendor_portal_invite": (True, True),
        "vendor_portal_user": (True, True),
        "staff_user": (True, False),
    }
    assert RLS_NOT_FORCED == {"staff_user"}
    # Each has the one policy every fenced table has, word for word, and no
    # second one beside it that would let more through.
    policies = {
        str(table): [tuple(row) for row in rows]
        for table in (*VENDOR_PORTAL_TABLES, "unit")
        for rows in [
            run_sql(
                "SELECT policyname, permissive, roles::text, cmd, qual, with_check "
                "FROM pg_policies WHERE schemaname = 'public' AND tablename = %s",
                [table],
            )
        ]
    }
    assert len(policies["unit"]) == 1
    assert policies["unit"][0][0] == "tenant_isolation"
    for table in VENDOR_PORTAL_TABLES:
        assert policies[table] == policies["unit"], table

    # One login for one vendor.
    first = new_vendor(world)
    signed_up(world, first)
    set_company(company_id)
    _refused(
        "vendor_portal_user_company_vendor_uniq",
        "vendor_portal_user",
        _raw_login(company_id, first.vendor_id),
    )
    # One login for one email within the company.
    second = new_vendor(world)
    _refused(
        "vendor_portal_user_company_email_uniq",
        "vendor_portal_user",
        _raw_login(company_id, second.vendor_id, email=first.email),
    )
    # The same email in another company is accepted: the address of the
    # other company's vendor's login becomes this company's login as well.
    ours = insert(
        "vendor_portal_user", _raw_login(company_id, second.vendor_id, email=theirs)
    )
    # Two logins with no email do not collide.
    third, fifth = new_vendor(world), new_vendor(world)
    logins_before = VendorPortalUser.objects.filter(email__isnull=True).count()
    insert("vendor_portal_user", _raw_login(company_id, third.vendor_id))
    insert("vendor_portal_user", _raw_login(company_id, fifth.vendor_id))
    assert (
        VendorPortalUser.objects.filter(email__isnull=True).count() == logins_before + 2
    )

    # An email with a capital letter, in either table.
    fourth = new_vendor(world)
    _refused(
        "vendor_portal_user_email_lower",
        "vendor_portal_user",
        _raw_login(company_id, fourth.vendor_id, email="Capital@example.com"),
    )
    _refused(
        "vendor_portal_invite_email_lower",
        "vendor_portal_invite",
        _raw_invite(
            company_id, fourth.vendor_id, admin_id, email="Capital@example.com"
        ),
    )
    # An invite names the staff member who made it.
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert("vendor_portal_invite", _raw_invite(company_id, fourth.vendor_id, None))
    assert _column(error.value) == "invited_by_id"
    # An invite for a vendor of another company, and by another company's
    # staff member.
    _refused(
        "vendor_portal_invite_vendor_id_same_company",
        "vendor_portal_invite",
        _raw_invite(company_id, two_companies.b.vendor_id, admin_id),
    )
    _refused(
        "vendor_portal_invite_invited_by_id_same_company",
        "vendor_portal_invite",
        _raw_invite(company_id, fourth.vendor_id, two_companies.b.admin_id),
    )
    # The same rows with nothing wrong are accepted, so each refusal above
    # is the rule it names.
    insert("vendor_portal_invite", _raw_invite(company_id, fourth.vendor_id, admin_id))
    insert(
        "vendor_portal_user",
        _raw_login(company_id, fourth.vendor_id, email="lowercase@example.com"),
    )

    # No login is readable outside its company. With no company set the app
    # role reads no row of either table, by any email; with one set it reads
    # that company's rows and no other's, also for the email that is a login
    # at both.
    set_company(None)
    for table in VENDOR_PORTAL_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}") == [], table
    assert run_sql("SELECT 1 FROM vendor_portal_user WHERE email = %s", [theirs]) == []
    for fenced_to, login_id in (
        (company_id, ours),
        (two_companies.b.id, their_login),
    ):
        set_company(fenced_to)
        for table in VENDOR_PORTAL_TABLES:
            companies = {row[0] for row in run_sql(f"SELECT company_id FROM {table}")}
            assert companies == {fenced_to}, table
        found = run_sql(
            "SELECT id, company_id FROM vendor_portal_user WHERE email = %s", [theirs]
        )
        assert found == [(login_id, fenced_to)]
    set_company(None)

    # The migration creates no function that crosses companies. Its one
    # function is the invites' trigger function, which runs as its caller;
    # and no function of the database that runs as its owner, which is what
    # could read through the fence, is the vendor portal's or names one of
    # its tables.
    functions = run_sql(
        "SELECT p.proname, p.prosecdef, p.prosrc FROM pg_proc p "
        "JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public'"
    )
    assert [
        (str(name), bool(definer))
        for name, definer, source in functions
        if "vendor_invite" in str(name)
        or "vendor_portal" in str(name)
        or "vendor_portal" in str(source)
    ] == [("vendor_invite_append_only", False)]
    definers = {
        str(name): str(source) for name, definer, source in functions if definer
    }
    # The functions that run as their owner, and so cross companies, are
    # still exactly the two that were there before this piece: the staff
    # sign-in's and the loader's.
    assert set(definers) == {"staff_lookup", "staff_emails_taken"}
    assert [name for name, source in definers.items() if "vendor" in source] == []
    # Nor does a view stand in for one.
    assert (
        run_sql(
            "SELECT viewname FROM pg_views WHERE schemaname = 'public' "
            "AND definition LIKE '%%vendor_portal_%%'"
        )
        == []
    )

    # The owner role, which holds every privilege, is refused an UPDATE and
    # a DELETE of an invite by the table's trigger.
    invite_id = _owner_invite()
    assert _current_user("owner") == "homeagent_owner"
    kept = run_sql(
        "SELECT * FROM vendor_portal_invite WHERE id = %s", [invite_id], "owner"
    )
    assert len(kept) == 1
    for sql in (
        "UPDATE vendor_portal_invite SET email = 'changed@example.com' WHERE id = %s",
        "UPDATE vendor_portal_invite SET expires_at = expires_at WHERE id = %s",
        "DELETE FROM vendor_portal_invite WHERE id = %s",
    ):
        with (
            pytest.raises(
                ProgrammingError, match="vendor_portal_invite is append-only"
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [invite_id], using="owner")
    # The statements did find the row: with nothing to touch they pass,
    # because a row-level trigger fires once per row.
    assert (
        run_sql("DELETE FROM vendor_portal_invite WHERE id = %s", [uuid4()], "owner")
        == []
    )
    assert (
        run_sql(
            "SELECT * FROM vendor_portal_invite WHERE id = %s", [invite_id], "owner"
        )
        == kept
    )

    # FORCE in what it does: the owner role, which owns both tables, reads
    # its own rows of them only while their company is set.
    ((vendor_id,),) = run_sql(
        "SELECT vendor_id FROM vendor_portal_invite WHERE id = %s", [invite_id], "owner"
    )
    insert("vendor_portal_user", _raw_login(OWNER_COMPANY, vendor_id), using="owner")
    for table in VENDOR_PORTAL_TABLES:
        assert run_sql(f"SELECT company_id FROM {table}", using="owner") == [
            (OWNER_COMPANY,)
        ], table
    set_company(None, using="owner")
    for table in VENDOR_PORTAL_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}", using="owner") == [], table
    set_company(two_companies.a.id, using="owner")
    for table in VENDOR_PORTAL_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}", using="owner") == [], table


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_invites() -> None:
    """The owner role is refused a `TRUNCATE` of the invites: together with
    the logins, in either order, and by a cascade, by the table's trigger;
    and on their own before the trigger is asked, because a login points at
    an invite."""
    # No fixture and no insert in this test: a TRUNCATE in the same
    # transaction as an insert fails earlier, on pending trigger events, and
    # one that finds a lock of another connection on the table waits for it.
    assert _current_user("owner") == "homeagent_owner"
    # The database itself refuses to empty a table another table references.
    with (
        pytest.raises(NotSupportedError, match="referenced in a foreign key"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE vendor_portal_invite", using="owner")
    # The two that name the logins and the vendors as well.
    sent = "vendor_submission, vendor_submission_return"
    for sql in (
        f"TRUNCATE vendor_portal_invite, vendor_portal_user, {sent}",
        f"TRUNCATE vendor_portal_user, vendor_portal_invite, {sent}",
        "TRUNCATE vendor_portal_invite CASCADE",
    ):
        with (
            pytest.raises(
                ProgrammingError, match="vendor_portal_invite is append-only"
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # A cascade from the vendors reaches the invites among the tables that
    # name a vendor, the ledger's among them, and is refused by the first
    # append-only table it asks.
    with (
        pytest.raises(ProgrammingError, match="is append-only"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE vendor CASCADE", using="owner")


# What a trigger is, as `pg_trigger.tgtype` holds it: a row trigger is 1,
# one that runs before is 2, on a delete 8, on an update 16, on a truncate
# 32. So 27 is before an update or a delete of each row, and 34 before a
# truncate, once for the statement.
BEFORE_UPDATE_OR_DELETE_OF_A_ROW = 1 + 2 + 8 + 16
BEFORE_TRUNCATE = 2 + 32


@pytest.mark.django_db
def test_vendor_portal_triggers_privileges_and_keys_exist() -> None:
    """The invites have their two append-only triggers, enabled, each of
    the kind it is named for and each calling `vendor_invite_append_only`,
    which no other table's trigger calls; the app role holds SELECT and
    INSERT on the invites and SELECT, INSERT and UPDATE on the logins, and
    nothing else; both tables have the key that same-company references
    point at; and their four references are held with the company."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, tgtype::int, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE NOT tgisinternal "
        "AND tgrelid::regclass::text LIKE 'vendor_portal_%%' "
        "ORDER BY tgname"
    )
    assert triggers == [
        (
            "vendor_portal_invite",
            "vendor_portal_invite_immutable",
            "O",
            BEFORE_UPDATE_OR_DELETE_OF_A_ROW,
            "vendor_invite_append_only",
        ),
        (
            "vendor_portal_invite",
            "vendor_portal_invite_no_truncate",
            "O",
            BEFORE_TRUNCATE,
            "vendor_invite_append_only",
        ),
    ]
    # The function stands behind those two triggers and no other: nothing
    # of this piece hangs on a table that was there before it.
    assert run_sql(
        "SELECT DISTINCT tgrelid::regclass::text FROM pg_trigger t "
        "JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE p.proname = 'vendor_invite_append_only'"
    ) == [("vendor_portal_invite",)]
    grants: dict[str, set[str]] = {table: set() for table in VENDOR_PORTAL_TABLES}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE grantee = 'homeagent_app' AND table_name LIKE 'vendor_portal_%%'"
    ):
        grants[str(table)].add(str(privilege))
    assert grants == {
        "vendor_portal_invite": {"SELECT", "INSERT"},
        "vendor_portal_user": {"SELECT", "INSERT", "UPDATE"},
    }
    keys = {
        str(name)
        for (name,) in run_sql(
            "SELECT conname FROM pg_constraint WHERE contype = 'u' "
            "AND conrelid::regclass::text LIKE 'vendor_portal_%%'"
        )
    }
    assert keys == {
        "vendor_portal_invite_company_id_uniq",
        "vendor_portal_user_company_id_uniq",
        "vendor_portal_user_company_vendor_uniq",
        "vendor_portal_user_company_email_uniq",
    }
    references = {
        (str(name), str(parent))
        for name, parent in run_sql(
            "SELECT conname, confrelid::regclass::text FROM pg_constraint "
            "WHERE contype = 'f' AND conname LIKE '%%\\_same\\_company' "
            "AND conrelid::regclass::text LIKE 'vendor_portal_%%'"
        )
    }
    assert references == {
        ("vendor_portal_invite_vendor_id_same_company", "vendor"),
        ("vendor_portal_invite_invited_by_id_same_company", "staff_user"),
        ("vendor_portal_user_vendor_id_same_company", "vendor"),
        ("vendor_portal_user_password_invite_id_same_company", "vendor_portal_invite"),
    }
    # No constraint of another table is named for this piece: the two
    # tables point at `vendor` and `staff_user`, which gain nothing.
    assert {
        str(table)
        for (table,) in run_sql(
            "SELECT DISTINCT conrelid::regclass::text FROM pg_constraint "
            "WHERE conname LIKE 'vendor\\_portal\\_%%'"
        )
    } == set(VENDOR_PORTAL_TABLES)


@pytest.mark.django_db
def test_the_app_role_changes_a_login_and_nothing_of_an_invite(world: World) -> None:
    """What the app role may still do: add an invite, and add and change a
    login, which is what the commands and vendorportal/logins.py need."""
    vendor = new_vendor(world)
    invite_id = invite(world.admin, vendor.vendor_id)
    login_id = insert(
        "vendor_portal_user", _raw_login(world.company.id, vendor.vendor_id)
    )
    # The password is in no asserted expression, so that a failure shows
    # neither it nor its hash: the change is made first, and then counted.
    changed = VendorPortalUser.objects.filter(pk=login_id).update(
        email=vendor.email,
        password=make_password(VENDOR_PASSWORD),
        password_invite=invite_id,
    )
    assert changed == 1
    login = login_row(vendor.vendor_id)
    assert login is not None
    password_holds = login.check_password(VENDOR_PASSWORD)
    assert password_holds is True
    assert VendorPortalInvite.objects.filter(vendor_id=vendor.vendor_id).count() == 1


@pytest.mark.django_db
def test_an_invite_expires_exactly_seven_days_after_it_was_made(world: World) -> None:
    """An invite that names neither time gets both from one reading of the
    database's clock, seven days apart to the microsecond; and the rows the
    other tests make with times of the past are seven days apart as well.
    Nothing but the two rules on capitals is checked by a constraint."""
    vendor = new_vendor(world)
    company_id, admin_id = world.company.id, world.staff_ids["admin"]
    defaulted = insert(
        "vendor_portal_invite", _raw_invite(company_id, vendor.vendor_id, admin_id)
    )
    through_command = invite(world.admin, vendor.vendor_id)
    old = insert_invite(
        company_id,
        vendor.vendor_id,
        vendor.email,
        admin_id,
        datetime.timedelta(days=400, seconds=1, microseconds=7),
    )
    rows = {
        row.id: row
        for row in VendorPortalInvite.objects.filter(
            pk__in=[defaulted, through_command, old]
        )
    }
    assert len(rows) == 3
    for row in rows.values():
        assert row.expires_at - row.created_at == datetime.timedelta(days=7)
    assert rows[old].expires_at < rows[defaulted].created_at
    checks = {
        str(name)
        for (name,) in run_sql(
            "SELECT conname FROM pg_constraint WHERE contype = 'c' "
            "AND conrelid::regclass::text LIKE 'vendor_portal_%%'"
        )
    }
    assert checks == {
        "vendor_portal_invite_email_lower",
        "vendor_portal_user_email_lower",
    }


@pytest.mark.django_db
def test_a_login_names_a_vendor_and_an_invite_of_its_own_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """A login is for a vendor of its own company, and the invite it names
    as the one that set its password is an invite of its own company. No
    rule ties the email to that invite: a login keeps its email when its
    access is shut and the invite is forgotten."""
    company_id = world.company.id
    their_invite, _, _ = _one_of_each(two_companies.b.id)
    set_company(company_id)
    vendor = new_vendor(world)
    own_invite = invite(world.admin, vendor.vendor_id)
    other = new_vendor(world)

    # Another company's invite.
    _refused(
        "vendor_portal_user_password_invite_id_same_company",
        "vendor_portal_user",
        _raw_login(
            company_id,
            vendor.vendor_id,
            email=vendor.email,
            password_invite_id=their_invite,
        ),
    )
    # A login for a vendor of another company.
    _refused(
        "vendor_portal_user_vendor_id_same_company",
        "vendor_portal_user",
        _raw_login(company_id, two_companies.b.vendor_id),
    )
    # The vendor's own invite is accepted, and so is an email with no
    # invite beside it.
    insert(
        "vendor_portal_user",
        _raw_login(
            company_id,
            vendor.vendor_id,
            email=vendor.email,
            password_invite_id=own_invite,
        ),
    )
    insert(
        "vendor_portal_user",
        _raw_login(company_id, other.vendor_id, email=other.email),
    )
    # And an existing login cannot be pointed at another company's invite.
    with pytest.raises(IntegrityError) as moved, transaction.atomic():
        VendorPortalUser.objects.filter(vendor_id=vendor.vendor_id).update(
            password_invite=their_invite
        )
    assert (
        _constraint(moved.value) == "vendor_portal_user_password_invite_id_same_company"
    )


@pytest.mark.django_db
def test_the_fence_hides_another_companys_logins_and_invites(
    two_companies: TwoCompanies,
) -> None:
    """With company A set, the app role reads, changes and adds nothing of
    company B's in either table; with none set it sees no row at all."""
    a, b = two_companies.a, two_companies.b
    their_invite, _, their_email = _one_of_each(b.id)
    _one_of_each(a.id)
    for table in VENDOR_PORTAL_TABLES:
        assert run_sql(f"SELECT company_id FROM {table}") == [(a.id,)], table
        assert run_sql(f"SELECT 1 FROM {table} WHERE company_id = %s", [b.id]) == []
    assert VendorPortalUser.objects.filter(email=their_email).count() == 0
    assert (
        VendorPortalUser.objects.filter(email=their_email).update(is_active=False) == 0
    )
    assert VendorPortalInvite.objects.filter(pk=their_invite).count() == 0
    for table, row in (
        ("vendor_portal_user", _raw_login(b.id, b.vendor_id)),
        ("vendor_portal_invite", _raw_invite(b.id, b.vendor_id, b.admin_id)),
    ):
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            insert(table, row)
    set_company(None)
    for table in VENDOR_PORTAL_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}") == [], table
    set_company(b.id)
    assert VendorPortalUser.objects.get().email == their_email
    assert VendorPortalUser.objects.get().is_active is True


# --- The migration, as it is written --------------------------------------------

MIGRATION = ("vendorportal", "0001_initial")
OWNERS_MIGRATION = ("portal", "0001_initial")

# The forms a statement of the migration's SQL may have, each with the table
# it changes. A statement of any other form fails the test.
_ALTER = re.compile(r"ALTER TABLE (?P<table>\w+) (?P<change>.+)")
_KEY = re.compile(r"ADD CONSTRAINT (?P<name>\w+) UNIQUE \(company_id, id\)")
_REFERENCE = re.compile(
    r"ADD CONSTRAINT (?P<name>\w+) FOREIGN KEY \(company_id, (?P<column>\w+)\) "
    r"REFERENCES (?P<parent>\w+) \(company_id, id\)"
)
_TRIGGER = re.compile(
    r"CREATE TRIGGER (?P<name>\w+) BEFORE (?P<events>[A-Z ]+) ON (?P<table>\w+) "
    r"FOR EACH (?P<level>ROW|STATEMENT) EXECUTE FUNCTION (?P<function>\w+)\(\)"
)
_REVOKE = re.compile(
    r"REVOKE (?P<privileges>[A-Z, ]+) ON (?P<table>\w+) FROM (?P<role>\w+)"
)
_POLICY = re.compile(
    r"CREATE POLICY (?P<name>\w+) ON (?P<table>\w+) "
    r"USING \((?P<using>.+)\) WITH CHECK \((?P<check>.+)\)"
)
_FUNCTION = re.compile(
    r"CREATE FUNCTION (?P<name>\w+)\(\) RETURNS trigger LANGUAGE plpgsql AS "
    r"\$\$ (?P<body>.+) \$\$"
)
# The one thing the migration's function does: it raises.
_RAISES_AND_NO_MORE = re.compile(r"BEGIN RAISE EXCEPTION '[^']*', TG_OP; END")


def _statements(sql: str) -> list[str]:
    """The statements of a RunSQL's text, each with every run of white
    space made one space. A `;` between `$$` and `$$`, in a function's body,
    ends no statement."""
    pieces = [""]
    for index, part in enumerate(sql.split("$$")):
        if index % 2:
            pieces[-1] += f"$${part}$$"
            continue
        head, *rest = part.split(";")
        pieces[-1] += head
        pieces.extend(rest)
    return [" ".join(piece.split()) for piece in pieces if piece.strip()]


def test_the_migration_adds_the_two_tables_and_changes_no_other() -> None:
    """protects=the migration adds the two tables and changes no table that
    exists;
    fails_when=one of its operations is of a kind that changes a model that
    exists, a model it makes or constrains is not one of the two, a
    statement of its SQL alters, puts a trigger or a policy on or revokes
    on a table that is not one of the two, either table loses `ENABLE` or
    `FORCE`, or its dependencies are not the owner's portal's and the
    ledger's first;
    no_claim=it reads the migration as Django loads it from the disk and
    the SQL as it would be sent, and runs none of it: what the database
    holds is read by the other tests of this file. The two tables' keys of
    company and id reference `vendor`, `staff_user` and each other, which
    changes no row and no rule of the table referenced.
    """
    loader = MigrationLoader(None)
    migration = loader.disk_migrations[MIGRATION]
    # The app's first of two. The second adds the tables of what a vendor
    # sends, which test_submission_tables.py holds.
    assert sorted(key for key in loader.disk_migrations if key[0] == MIGRATION[0]) == [
        MIGRATION,
        (MIGRATION[0], "0002_vendor_submissions"),
    ]
    # What the owner's portal's first migration depends on, and the
    # ledger's first, which gives `vendor` its key of company and id.
    owners = loader.disk_migrations[OWNERS_MIGRATION]
    assert sorted(migration.dependencies) == sorted(
        [*owners.dependencies, ("ledger", "0001_initial")]
    )
    assert ("ledger", "0001_initial") not in owners.dependencies

    # Three kinds of operation and no other: no field is added to, altered
    # on or taken from a model, no model is renamed or deleted, and no code
    # is run.
    created = [
        operation
        for operation in migration.operations
        if isinstance(operation, migrations.CreateModel)
    ]
    constrained = [
        operation
        for operation in migration.operations
        if isinstance(operation, migrations.AddConstraint)
    ]
    raw = [
        operation
        for operation in migration.operations
        if isinstance(operation, migrations.RunSQL)
    ]
    assert len(created) + len(constrained) + len(raw) == len(migration.operations)
    assert [(operation.name, operation.options) for operation in created] == [
        ("VendorPortalInvite", {"db_table": "vendor_portal_invite"}),
        ("VendorPortalUser", {"db_table": "vendor_portal_user"}),
    ]
    assert sorted(
        (operation.model_name, str(operation.constraint.name))
        for operation in constrained
    ) == [
        ("vendorportalinvite", "vendor_portal_invite_email_lower"),
        ("vendorportaluser", "vendor_portal_user_company_email_uniq"),
        ("vendorportaluser", "vendor_portal_user_company_vendor_uniq"),
        ("vendorportaluser", "vendor_portal_user_email_lower"),
    ]

    fence: list[tuple[str, str]] = []
    keys: list[tuple[str, str]] = []
    references: list[tuple[str, str, str, str]] = []
    triggers: list[tuple[str, str, str, str, str]] = []
    revoked: list[tuple[str, str, str]] = []
    policies: list[tuple[str, str]] = []
    functions: list[str] = []
    for operation in raw:
        assert isinstance(operation.sql, str)
        for statement in _statements(operation.sql):
            if found := _FUNCTION.fullmatch(statement):
                # A function is no table's. It runs as its caller and does
                # nothing but raise.
                assert _RAISES_AND_NO_MORE.fullmatch(found["body"]), statement
                functions.append(found["name"])
            elif found := _TRIGGER.fullmatch(statement):
                triggers.append(
                    (
                        found["table"],
                        found["name"],
                        found["events"],
                        found["level"],
                        found["function"],
                    )
                )
            elif found := _REVOKE.fullmatch(statement):
                revoked.append((found["table"], found["privileges"], found["role"]))
            elif found := _POLICY.fullmatch(statement):
                # One condition, for what is read and for what is written.
                assert found["using"] == found["check"], statement
                assert found["using"].startswith("company_id = "), statement
                policies.append((found["table"], found["name"]))
            elif found := _ALTER.fullmatch(statement):
                table, change = found["table"], found["change"]
                if change in ("ENABLE ROW LEVEL SECURITY", "FORCE ROW LEVEL SECURITY"):
                    fence.append((table, change.split()[0]))
                elif key := _KEY.fullmatch(change):
                    keys.append((table, key["name"]))
                elif reference := _REFERENCE.fullmatch(change):
                    references.append(
                        (
                            table,
                            reference["column"],
                            reference["parent"],
                            reference["name"],
                        )
                    )
                else:
                    pytest.fail(f"an ALTER TABLE of no known form: {statement}")
            else:
                pytest.fail(f"a statement of no known form: {statement}")

    # Every table a statement changes is one of the two.
    changed = {
        row[0] for row in (*fence, *keys, *references, *triggers, *revoked, *policies)
    }
    assert changed == set(VENDOR_PORTAL_TABLES)
    # Both are fenced, each with ENABLE, with FORCE and with the one policy.
    assert sorted(fence) == [
        ("vendor_portal_invite", "ENABLE"),
        ("vendor_portal_invite", "FORCE"),
        ("vendor_portal_user", "ENABLE"),
        ("vendor_portal_user", "FORCE"),
    ]
    assert sorted(policies) == [
        ("vendor_portal_invite", "tenant_isolation"),
        ("vendor_portal_user", "tenant_isolation"),
    ]
    assert sorted(keys) == [
        ("vendor_portal_invite", "vendor_portal_invite_company_id_uniq"),
        ("vendor_portal_user", "vendor_portal_user_company_id_uniq"),
    ]
    # The four references, each held with the company. `vendor` and
    # `staff_user` are pointed at and not changed.
    assert sorted(references) == [
        (
            "vendor_portal_invite",
            "invited_by_id",
            "staff_user",
            "vendor_portal_invite_invited_by_id_same_company",
        ),
        (
            "vendor_portal_invite",
            "vendor_id",
            "vendor",
            "vendor_portal_invite_vendor_id_same_company",
        ),
        (
            "vendor_portal_user",
            "password_invite_id",
            "vendor_portal_invite",
            "vendor_portal_user_password_invite_id_same_company",
        ),
        (
            "vendor_portal_user",
            "vendor_id",
            "vendor",
            "vendor_portal_user_vendor_id_same_company",
        ),
    ]
    # The invites' two triggers and their one function, whose name holds no
    # `portal`.
    assert functions == ["vendor_invite_append_only"]
    assert sorted(triggers) == [
        (
            "vendor_portal_invite",
            "vendor_portal_invite_immutable",
            "UPDATE OR DELETE",
            "ROW",
            "vendor_invite_append_only",
        ),
        (
            "vendor_portal_invite",
            "vendor_portal_invite_no_truncate",
            "TRUNCATE",
            "STATEMENT",
            "vendor_invite_append_only",
        ),
    ]
    # What is taken from the app role: every change of an invite, and the
    # deleting of a login.
    assert sorted(revoked) == [
        ("vendor_portal_invite", "UPDATE, DELETE, TRUNCATE", "homeagent_app"),
        ("vendor_portal_user", "DELETE, TRUNCATE", "homeagent_app"),
    ]
