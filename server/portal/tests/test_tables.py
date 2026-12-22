"""The portal's two tables in the database itself (P1-20): an invite is
append-only for every role, a login is never deleted, both are fenced with
`FORCE` like every other table, no function reads them across companies, and
their keys, checks and references hold against rows written by raw SQL,
around the commands and around portal/logins.py.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.contrib.auth.hashers import make_password
from django.db import (
    IntegrityError,
    NotSupportedError,
    ProgrammingError,
    transaction,
)

from actions.tests.world import World
from conftest import PASSWORD, TwoCompanies
from ledger.tests.books import run_sql
from portal.models import PortalInvite, PortalUser
from portal.tests.support import (
    fixture_invite_id,
    insert_invite,
    invite,
    login_row,
    new_owner,
    portal_rows,
    signed_up,
)
from tenancy.context import set_company
from tenancy.rls import RLS_NOT_FORCED

PORTAL_TABLES = ("portal_invite", "portal_user")

# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000f1")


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


def _insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    """Insert one row by raw SQL and return its id."""
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def _raw_invite(
    company_id: UUID, person_id: UUID, invited_by_id: UUID | None, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "person_id": person_id,
        "email": "raw@example.com",
        "invited_by_id": invited_by_id,
        **columns,
    }


def _raw_login(company_id: UUID, person_id: UUID, **columns: Any) -> dict[str, Any]:
    """A login as shutting access before any password leaves it: no email,
    no invite, an unusable password."""
    return {
        "company_id": company_id,
        "person_id": person_id,
        "email": None,
        "password": make_password(None),
        "password_invite_id": None,
        **columns,
    }


def _refused(constraint: str, table: str, row: dict[str, Any]) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        _insert(table, row)
    assert _constraint(error.value) == constraint, (constraint, _column(error.value))


def _owner_invite() -> UUID:
    """A company with one staff user, one person and one invite, written
    through the owner alias. Returns the invite's id."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Portal Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    staff_id = _insert(
        "staff_user",
        {
            "company_id": OWNER_COMPANY,
            "email": f"owner-role-{uuid4().hex[:8]}@example.com",
            "password": make_password(None),
            "role": "admin",
        },
        using="owner",
    )
    person_id = _insert(
        "person",
        {"company_id": OWNER_COMPANY, "full_name": "Owner Role Person"},
        using="owner",
    )
    return _insert(
        "portal_invite", _raw_invite(OWNER_COMPANY, person_id, staff_id), using="owner"
    )


# --- The card ------------------------------------------------------------------


@pytest.mark.django_db(databases=["default", "owner"])
def test_portal_tables_rules(world: World, two_companies: TwoCompanies) -> None:
    """protects=the two tables keep their rules against raw SQL, and no
    login is readable outside its company;
    fails_when=a forbidden row or change is accepted, or a table is fenced
    without `FORCE`;
    no_claim=the owner role can still drop a trigger.
    """
    company_id = world.company.id
    admin_id = world.staff_ids["admin"]
    assert _current_user() == "homeagent_app"

    # An invite cannot be changed or deleted by the app role, and a login
    # cannot be deleted by it.
    stored = portal_rows()
    assert all(len(rows) == 1 for rows in stored.values())
    for sql in (
        "UPDATE portal_invite SET email = 'changed@example.com'",
        "UPDATE portal_invite SET expires_at = expires_at + interval '1 day'",
        "UPDATE portal_invite SET created_at = now()",
        "DELETE FROM portal_invite",
        "TRUNCATE portal_invite",
        "TRUNCATE portal_invite CASCADE",
        "DELETE FROM portal_user",
        "TRUNCATE portal_user",
        "TRUNCATE portal_invite, portal_user",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        PortalInvite.objects.update(email="changed@example.com")
    with pytest.raises(ProgrammingError), transaction.atomic():
        PortalUser.objects.all().delete()
    assert portal_rows() == stored

    # The fence: both tables are fenced with FORCE, so the role that owns
    # them is held by the policy as well, and the staff table is still the
    # only one that is not.
    flags = {
        str(name): (bool(enabled), bool(forced))
        for name, enabled, forced in run_sql(
            "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE relname IN ('portal_invite', 'portal_user', 'staff_user')"
        )
    }
    assert flags == {
        "portal_invite": (True, True),
        "portal_user": (True, True),
        "staff_user": (True, False),
    }
    assert RLS_NOT_FORCED == {"staff_user"}
    # Each has the one policy every fenced table has, word for word, and no
    # second one beside it that would let more through.
    policies = {
        str(table): [tuple(row) for row in rows]
        for table in (*PORTAL_TABLES, "unit")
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
    for table in PORTAL_TABLES:
        assert policies[table] == policies["unit"], table

    # One login for one person.
    first = new_owner(world)
    signed_up(world, first)
    set_company(company_id)
    _refused(
        "portal_user_company_person_uniq",
        "portal_user",
        _raw_login(company_id, first.person_id),
    )
    # One login for one email within the company.
    second = new_owner(world)
    _refused(
        "portal_user_company_email_uniq",
        "portal_user",
        _raw_login(company_id, second.person_id, email=first.email),
    )
    # The same email in another company is accepted: the other company's
    # owner's email becomes this company's login as well.
    theirs = two_companies.b.owner_email
    ours = _insert(
        "portal_user", _raw_login(company_id, second.person_id, email=theirs)
    )
    # Two logins with no email do not collide.
    third, fifth = new_owner(world), new_owner(world)
    logins_before = PortalUser.objects.filter(email__isnull=True).count()
    _insert("portal_user", _raw_login(company_id, third.person_id))
    _insert("portal_user", _raw_login(company_id, fifth.person_id))
    assert PortalUser.objects.filter(email__isnull=True).count() == logins_before + 2

    # An email with a capital letter, in either table.
    fourth = new_owner(world)
    _refused(
        "portal_user_email_lower",
        "portal_user",
        _raw_login(company_id, fourth.person_id, email="Capital@example.com"),
    )
    _refused(
        "portal_invite_email_lower",
        "portal_invite",
        _raw_invite(
            company_id, fourth.person_id, admin_id, email="Capital@example.com"
        ),
    )
    # An invite names the staff member who made it.
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        _insert("portal_invite", _raw_invite(company_id, fourth.person_id, None))
    assert _column(error.value) == "invited_by_id"
    # An invite for a person of another company, and by another company's
    # staff member.
    _refused(
        "portal_invite_person_id_same_company",
        "portal_invite",
        _raw_invite(company_id, two_companies.b.person_ids[0], admin_id),
    )
    _refused(
        "portal_invite_invited_by_id_same_company",
        "portal_invite",
        _raw_invite(company_id, fourth.person_id, two_companies.b.admin_id),
    )
    # The same rows with nothing wrong are accepted, so each refusal above
    # is the rule it names.
    _insert("portal_invite", _raw_invite(company_id, fourth.person_id, admin_id))
    _insert(
        "portal_user",
        _raw_login(company_id, fourth.person_id, email="lowercase@example.com"),
    )

    # No login is readable outside its company. With no company set the app
    # role reads no row of either table, by any email; with one set it reads
    # that company's rows and no other's, also for the email that is a login
    # at both.
    set_company(None)
    for table in PORTAL_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}") == [], table
    assert run_sql("SELECT 1 FROM portal_user WHERE email = %s", [theirs]) == []
    for fenced_to, login_id in ((company_id, ours), (two_companies.b.id, None)):
        set_company(fenced_to)
        for table in PORTAL_TABLES:
            companies = {row[0] for row in run_sql(f"SELECT company_id FROM {table}")}
            assert companies == {fenced_to}, table
        found = run_sql(
            "SELECT id, company_id FROM portal_user WHERE email = %s", [theirs]
        )
        assert len(found) == 1 and found[0][1] == fenced_to
        assert login_id is None or found[0][0] == login_id
    set_company(None)

    # The migration creates no function that crosses companies. Its one
    # function is the invites' trigger function, which runs as its caller;
    # and no function of the database that runs as its owner, which is what
    # could read through the fence, is the portal's or names a portal table.
    functions = run_sql(
        "SELECT p.proname, p.prosecdef, p.prosrc FROM pg_proc p "
        "JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public'"
    )
    assert [
        (str(name), bool(definer))
        for name, definer, _ in functions
        if "portal" in str(name)
    ] == [("portal_invite_append_only", False)]
    definers = {
        str(name): str(source) for name, definer, source in functions if definer
    }
    # The functions that run as their owner, and so cross companies, are
    # still exactly the two that were there before this piece: the staff
    # sign-in's and the loader's.
    assert set(definers) == {"staff_lookup", "staff_emails_taken"}
    assert [name for name, source in definers.items() if "portal" in source] == []
    # Nor does a view stand in for one.
    assert (
        run_sql(
            "SELECT viewname FROM pg_views WHERE schemaname = 'public' "
            "AND definition LIKE '%%portal_%%'"
        )
        == []
    )

    # The owner role, which holds every privilege, is refused an UPDATE and
    # a DELETE of an invite by the table's trigger.
    invite_id = _owner_invite()
    assert _current_user("owner") == "homeagent_owner"
    kept = run_sql("SELECT * FROM portal_invite WHERE id = %s", [invite_id], "owner")
    assert len(kept) == 1
    for sql in (
        "UPDATE portal_invite SET email = 'changed@example.com' WHERE id = %s",
        "UPDATE portal_invite SET expires_at = expires_at WHERE id = %s",
        "DELETE FROM portal_invite WHERE id = %s",
    ):
        with (
            pytest.raises(ProgrammingError, match="portal_invite is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [invite_id], using="owner")
    # The statements did find the row: with nothing to touch they pass,
    # because a row-level trigger fires once per row.
    assert run_sql("DELETE FROM portal_invite WHERE id = %s", [uuid4()], "owner") == []
    assert (
        run_sql("SELECT * FROM portal_invite WHERE id = %s", [invite_id], "owner")
        == kept
    )

    # FORCE in what it does: the owner role, which owns both tables, reads
    # its own rows of them only while their company is set.
    ((person_id,),) = run_sql(
        "SELECT person_id FROM portal_invite WHERE id = %s", [invite_id], "owner"
    )
    _insert("portal_user", _raw_login(OWNER_COMPANY, person_id), using="owner")
    for table in PORTAL_TABLES:
        assert run_sql(f"SELECT company_id FROM {table}", using="owner") == [
            (OWNER_COMPANY,)
        ], table
    set_company(None, using="owner")
    for table in PORTAL_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}", using="owner") == [], table
    set_company(two_companies.a.id, using="owner")
    for table in PORTAL_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}", using="owner") == [], table


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_invites() -> None:
    """The owner role is refused a `TRUNCATE` of the invites: together with
    the logins and by a cascade, by the table's trigger; and on their own
    before the trigger is asked, because a login points at an invite."""
    # No fixture and no insert in this test: a TRUNCATE in the same
    # transaction as an insert fails earlier, on pending trigger events, and
    # one that finds a lock of another connection on the table waits for it.
    assert _current_user("owner") == "homeagent_owner"
    # The database itself refuses to empty a table another table references.
    with (
        pytest.raises(NotSupportedError, match="referenced in a foreign key"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE portal_invite", using="owner")
    for sql in (
        (
            "TRUNCATE portal_invite, portal_user, owner_question, "
            "owner_question_handling, assistant_answer, assistant_reading, person_asked, "
            "architectural_request, architectural_decide_by, architectural_decision, "
            "architectural_reading"
        ),
        "TRUNCATE portal_invite CASCADE",
        "TRUNCATE person CASCADE",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_portal_triggers_privileges_and_keys_exist() -> None:
    """The invites have their two append-only triggers, enabled; the app
    role holds SELECT and INSERT on the invites and SELECT, INSERT and UPDATE
    on the logins, and nothing else; and both tables have the key that
    same-company references point at."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE NOT tgisinternal AND tgrelid::regclass::text LIKE 'portal_%%' "
        "ORDER BY tgname"
    )
    assert triggers == [
        ("portal_invite", "portal_invite_immutable", "O", "portal_invite_append_only"),
        (
            "portal_invite",
            "portal_invite_no_truncate",
            "O",
            "portal_invite_append_only",
        ),
    ]
    grants: dict[str, set[str]] = {table: set() for table in PORTAL_TABLES}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE grantee = 'homeagent_app' AND table_name LIKE 'portal_%%'"
    ):
        grants[str(table)].add(str(privilege))
    assert grants == {
        "portal_invite": {"SELECT", "INSERT"},
        "portal_user": {"SELECT", "INSERT", "UPDATE"},
    }
    keys = {
        str(name)
        for (name,) in run_sql(
            "SELECT conname FROM pg_constraint WHERE contype = 'u' "
            "AND conrelid::regclass::text LIKE 'portal_%%'"
        )
    }
    assert keys == {
        "portal_invite_company_id_uniq",
        "portal_user_company_id_uniq",
        "portal_user_company_person_uniq",
        "portal_user_company_email_uniq",
    }


@pytest.mark.django_db
def test_the_app_role_changes_a_login_and_nothing_of_an_invite(world: World) -> None:
    """What the app role may still do: add an invite, and add and change a
    login, which is what the commands and portal/logins.py need."""
    owner = new_owner(world)
    invite_id = invite(world.admin, owner.person_id)
    login_id = _insert("portal_user", _raw_login(world.company.id, owner.person_id))
    assert (
        PortalUser.objects.filter(pk=login_id).update(
            email=owner.email,
            password=make_password(PASSWORD),
            password_invite=invite_id,
        )
        == 1
    )
    login = login_row(owner.person_id)
    assert login is not None and login.check_password(PASSWORD)
    assert PortalInvite.objects.filter(person_id=owner.person_id).count() == 1


@pytest.mark.django_db
def test_an_invite_expires_exactly_seven_days_after_it_was_made(world: World) -> None:
    """An invite that names neither time gets both from one reading of the
    database's clock, seven days apart to the microsecond; and the rows the
    other tests make with times of the past are seven days apart as well.
    Nothing but the two rules on capitals is checked by a constraint."""
    owner = new_owner(world)
    company_id, admin_id = world.company.id, world.staff_ids["admin"]
    defaulted = _insert(
        "portal_invite", _raw_invite(company_id, owner.person_id, admin_id)
    )
    through_command = invite(world.admin, owner.person_id)
    old = insert_invite(
        company_id,
        owner.person_id,
        owner.email,
        admin_id,
        datetime.timedelta(days=400, seconds=1, microseconds=7),
    )
    rows = {
        row.id: row
        for row in PortalInvite.objects.filter(pk__in=[defaulted, through_command, old])
    }
    assert len(rows) == 3
    for row in rows.values():
        assert row.expires_at - row.created_at == datetime.timedelta(days=7)
    assert rows[old].expires_at < rows[defaulted].created_at
    checks = {
        str(name)
        for (name,) in run_sql(
            "SELECT conname FROM pg_constraint WHERE contype = 'c' "
            "AND conrelid::regclass::text LIKE 'portal_%%'"
        )
    }
    assert checks == {"portal_invite_email_lower", "portal_user_email_lower"}


@pytest.mark.django_db
def test_a_login_names_a_person_and_an_invite_of_its_own_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """A login is for a person of its own company, and the invite it names
    as the one that set its password is an invite of its own company. No
    rule ties the email to that invite: a login keeps its email when its
    access is shut and the invite is forgotten."""
    company_id = world.company.id
    their_invite = fixture_invite_id(two_companies.b.id)
    set_company(company_id)
    owner = new_owner(world)
    own_invite = invite(world.admin, owner.person_id)
    other = new_owner(world)

    # Another company's invite.
    _refused(
        "portal_user_password_invite_id_same_company",
        "portal_user",
        _raw_login(
            company_id,
            owner.person_id,
            email=owner.email,
            password_invite_id=their_invite,
        ),
    )
    # A login for a person of another company.
    _refused(
        "portal_user_person_id_same_company",
        "portal_user",
        _raw_login(company_id, two_companies.b.person_ids[1]),
    )
    # The person's own invite is accepted, and so is an email with no
    # invite beside it.
    _insert(
        "portal_user",
        _raw_login(
            company_id,
            owner.person_id,
            email=owner.email,
            password_invite_id=own_invite,
        ),
    )
    _insert("portal_user", _raw_login(company_id, other.person_id, email=other.email))
    # And an existing login cannot be pointed at another company's invite.
    with pytest.raises(IntegrityError) as moved, transaction.atomic():
        PortalUser.objects.filter(person_id=owner.person_id).update(
            password_invite=their_invite
        )
    assert _constraint(moved.value) == "portal_user_password_invite_id_same_company"


@pytest.mark.django_db
def test_the_fence_hides_another_companys_logins_and_invites(
    two_companies: TwoCompanies,
) -> None:
    """With company A set, the app role reads, changes and adds nothing of
    company B's in either table; with none set it sees no row at all."""
    a, b = two_companies.a, two_companies.b
    their_invite = fixture_invite_id(b.id)
    set_company(a.id)
    for table in PORTAL_TABLES:
        assert run_sql(f"SELECT company_id FROM {table}") == [(a.id,)], table
        assert run_sql(f"SELECT 1 FROM {table} WHERE company_id = %s", [b.id]) == []
    assert PortalUser.objects.filter(email=b.owner_email).count() == 0
    assert PortalUser.objects.filter(email=b.owner_email).update(is_active=False) == 0
    assert PortalInvite.objects.filter(pk=their_invite).count() == 0
    for table, row in (
        ("portal_user", _raw_login(b.id, b.person_ids[1])),
        ("portal_invite", _raw_invite(b.id, b.person_ids[1], b.admin_id)),
    ):
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            _insert(table, row)
    set_company(None)
    for table in PORTAL_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}") == [], table
    set_company(b.id)
    assert PortalUser.objects.get().email == b.owner_email
    assert PortalUser.objects.get().is_active is True
