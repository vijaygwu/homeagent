"""Test support for the owner portal: people who own units, invites and
their tokens, owners signed in, and invites written by raw SQL with times of
the past.

Not a test module. No token and no password made here is ever printed.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from django.db import connection

from actions.actor import Actor
from actions.tests.world import World
from conftest import ApiClient, executed
from portal import logins
from portal.models import INVITE_LIFETIME, PortalInvite, PortalUser
from tenancy.context import set_company

# Made up here. Long enough and unusual enough to pass the password
# validators, and not the staff password.
OWNER_PASSWORD = "synthetic-owner-pass-2026"
OTHER_PASSWORD = "another-synthetic-pass-2027"
WRONG = "not-the-right-password"

# The one body of every "not found" answer, and of a refusal by an auth class.
NOT_FOUND = {"detail": "not found"}
UNAUTHORIZED = {"detail": "Unauthorized"}

# When the units of these tests were first owned: long before their books.
LONG_AGO = "2024-01-01"


@dataclass(frozen=True)
class Today:
    """The database's current date, which the portal reads as today. A test
    that speaks of today, yesterday or tomorrow reads it once, with
    `read_today`, and works from that."""

    date: datetime.date

    @property
    def iso(self) -> str:
        return self.date.isoformat()

    def plus(self, days: int) -> str:
        """The day `days` after today, written YYYY-MM-DD."""
        return (self.date + datetime.timedelta(days=days)).isoformat()


def read_today() -> Today:
    """Read `CURRENT_DATE` from the database."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT CURRENT_DATE")
        (day,) = cursor.fetchone()
    assert isinstance(day, datetime.date)
    return Today(day)


def new_email(label: str = "owner") -> str:
    """An email at example.com that no other call returned."""
    return f"{label}-{uuid4().hex[:12]}@example.com"


def new_person(
    actor: Actor, email: str | None = None, full_name: str | None = None
) -> UUID:
    """A new person, with an email unless `email` is the empty string."""
    payload: dict[str, Any] = {
        "full_name": full_name or f"Portal Person {uuid4().hex[:8]}"
    }
    if email != "":
        payload["email"] = email or new_email()
    return UUID(executed("create_person", payload, actor)["person_id"])


def set_owners(
    actor: Actor, unit_id: UUID, person_ids: list[UUID], start_date: str = LONG_AGO
) -> None:
    """Make `person_ids` the owners of a unit from a date on."""
    executed(
        "set_ownership",
        {
            "unit_id": str(unit_id),
            "person_ids": [str(person_id) for person_id in person_ids],
            "start_date": start_date,
        },
        actor,
    )


@dataclass(frozen=True)
class Owner:
    """A person with an email who owns one unit, alone, since LONG_AGO, and
    the company they are a person of, whose portal they sign in to."""

    person_id: UUID
    email: str
    unit_id: UUID
    company_id: UUID


def new_owner(
    world: World, email: str | None = None, association_id: UUID | None = None
) -> Owner:
    """A new person who owns a new unit of the world's first association,
    or of `association_id`."""
    email = email or new_email()
    person_id = new_person(world.admin, email)
    unit_id = world.fresh_unit(association_id)
    set_owners(world.admin, unit_id, [person_id])
    return Owner(person_id, email, unit_id, world.company.id)


def invite(actor: Actor, person_id: UUID) -> UUID:
    """Run invite_owner, which must succeed, and return the invite's id."""
    result = executed("invite_owner", {"person_id": str(person_id)}, actor)
    return UUID(result["invite_id"])


def set_access(actor: Actor, person_id: UUID, active: bool) -> None:
    """Run set_portal_access, which must succeed."""
    executed(
        "set_portal_access", {"person_id": str(person_id), "active": active}, actor
    )


def token_of(invite_id: UUID) -> str:
    """The token of an invite the set company can see, as a staff member
    would get it in a link."""
    company_id = PortalInvite.objects.values_list("company_id", flat=True).get(
        pk=invite_id
    )
    return logins.invite_token(company_id, invite_id)


def activate(
    client: ApiClient, token: str, password: str = OWNER_PASSWORD, csrf: bool = True
) -> Any:
    """POST /api/portal/activate."""
    return client.post(
        "/api/portal/activate", {"token": token, "password": password}, csrf=csrf
    )


def portal_login(
    client: ApiClient, company_id: UUID, email: str, password: str = OWNER_PASSWORD
) -> Any:
    """POST /api/portal/login, at the sign-in address of one company."""
    return client.post(
        "/api/portal/login",
        {"company_id": str(company_id), "email": email, "password": password},
    )


def signed_up(world: World, owner: Owner, password: str = OWNER_PASSWORD) -> ApiClient:
    """Invite an owner as the admin, use the link, and return the client the
    link was used in, which is signed in as the owner. The company is left
    set to the world's."""
    token = token_of(invite(world.admin, owner.person_id))
    client = ApiClient()
    response = activate(client, token, password)
    assert response.status_code == 200, response.content
    return client


def signed_in(
    company_id: UUID, email: str, password: str = OWNER_PASSWORD
) -> ApiClient:
    """A new client signed in to a company's portal as the owner with that
    email."""
    client = ApiClient()
    response = portal_login(client, company_id, email, password)
    assert response.status_code == 200, response.content
    return client


def login_row(person_id: UUID) -> PortalUser | None:
    """The person's login as stored. The company must be set."""
    return PortalUser.objects.filter(person_id=person_id).first()


def fixture_invite_id(company_id: UUID) -> UUID:
    """The id of the one invite the fixture made in a company, for its first
    person. Sets that company and leaves it set."""
    set_company(company_id)
    invite_id: UUID = PortalInvite.objects.values_list("id", flat=True).get()
    return invite_id


def insert_invite(
    company_id: UUID,
    person_id: UUID,
    email: str,
    invited_by_id: UUID,
    age: datetime.timedelta,
) -> UUID:
    """Insert, as the app role, an invite that was made `age` ago: its
    `created_at` is that far in the past and its `expires_at` seven days
    after it, as the command leaves them. No clock is moved and no row is
    updated."""
    # Both times come from one reading of the database's clock, less the age
    # in seconds, so the two are exactly seven days apart.
    seconds = age.total_seconds()
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO portal_invite (company_id, person_id, email, "
            "invited_by_id, created_at, expires_at) "
            "VALUES (%s, %s, %s, %s, "
            "statement_timestamp() - make_interval(secs => %s), "
            "statement_timestamp() - make_interval(secs => %s) "
            "+ make_interval(secs => %s)) RETURNING id",
            [
                company_id,
                person_id,
                email,
                invited_by_id,
                seconds,
                seconds,
                INVITE_LIFETIME.total_seconds(),
            ],
        )
        (invite_id,) = cursor.fetchone()
    assert isinstance(invite_id, UUID)
    return invite_id


def portal_rows() -> dict[str, list[tuple[Any, ...]]]:
    """Every row of the two portal tables visible to the company that is
    set, without the login's `last_login`, which a sign-in moves."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id, person_id, email, password, is_active, password_invite_id, "
            "access_changed_at FROM portal_user ORDER BY id"
        )
        users = list(cursor.fetchall())
        cursor.execute("SELECT * FROM portal_invite ORDER BY id")
        invites = list(cursor.fetchall())
    return {"portal_user": users, "portal_invite": invites}
