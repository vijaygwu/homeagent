"""Links, and the only code that creates or changes an owner's login.

The functions here do the database work and take no request, so that the
commands, the endpoints and the test fixture all go through them. Each must
be called inside a transaction.

A link is never stored. It is the invite's id and the company's id, signed
with the server's secret, and it is worked out each time a staff member
takes it. Whether it still works is decided by the invite's row and the
person's login as they are at that moment: see `USABLE_INVITE_SQL`.

Setting a password is done here, outside the action layer, the way
accounts/bootstrap.py creates staff: a command's payload is stored in the
audit log and in the stored result, and a password must be in neither. It
writes its own audit entry, which holds neither the password nor the token.
It is two functions: `read_token` turns a token into the two ids it was
made from, and `set_password` takes those two ids and a password and does
the rest. The fixture calls the second and takes no link.

Nothing here looks at another company's logins. An email is unique within a
company, and every question asked of the two tables is asked through the
fence.
"""

import datetime
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID, uuid4

from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models.functions import Now

from accounts.models import StaffUser
from audit.models import AuditEntry
from portal.models import PortalInvite, PortalUser
from portal.ownership import OWNS_TODAY_SQL
from tenancy.context import set_company
from tenancy.models import Person

# Namespaces the signature: a string signed for anything else, by the same
# secret, is not a link.
TOKEN_SALT = "portal.invite"
# The page a link opens. The token is in the part of the address after `#`,
# which a browser does not send to a server, so it is in no server's log.
ACTIVATE_PATH = "/portal/activate"

InviteKind = Literal["new", "reset"]

# Whether the invite `i`, beside the login `l` of its person if there is one
# (a LEFT JOIN), is usable. All five must hold:
#   1. it is the person's newest invite, by (created_at, id);
#   2. it has not expired, by the time of the statement that asks;
#   3. it is not the invite that set the login's present password;
#   4. the person has no login, or a login that is on and whose access was
#      last changed, if ever, before the invite was made;
#   5. the person owns a unit today.
# An invite that is not usable is spent, whatever the reason. Who made the
# invite and who took its link play no part. The rule is written once, here,
# and every statement that asks the question uses it.
USABLE_INVITE_SQL = f"""(
    NOT EXISTS (SELECT 1 FROM portal_invite newer
                WHERE newer.person_id = i.person_id
                  AND (newer.created_at, newer.id) > (i.created_at, i.id))
    AND i.expires_at > statement_timestamp()
    AND (l.id IS NULL
         OR (l.is_active
             AND l.password_invite_id IS DISTINCT FROM i.id
             AND (l.access_changed_at IS NULL
                  OR l.access_changed_at < i.created_at)))
    AND EXISTS (SELECT 1 FROM ownership o
                WHERE o.person_id = i.person_id AND {OWNS_TODAY_SQL})
)"""

_USABLE_INVITE_OF_PERSON_SQL = f"""
SELECT i.id, i.person_id, i.email, i.created_at, i.expires_at
FROM portal_invite i
LEFT JOIN portal_user l ON l.person_id = i.person_id
WHERE i.person_id = %s AND {USABLE_INVITE_SQL}
"""


class LinkNotFound(Exception):
    """The token does not verify, or its invite is spent or not there. One
    answer for all of them, so that nothing tells them apart."""


class WeakPassword(Exception):
    """The password validators refused the password; `messages` says why."""

    def __init__(self, messages: list[str]) -> None:
        super().__init__("weak password")
        self.messages = messages


class EmailInUse(Exception):
    """The login of another person of the same company holds the invite's
    email."""


@dataclass(frozen=True)
class UsableInvite:
    """An invite whose link works right now."""

    id: UUID
    person_id: UUID
    email: str
    created_at: datetime.datetime
    expires_at: datetime.datetime


def lock_person(person_id: UUID) -> Person:
    """Lock the person row, so that an invite, a change of access and the
    use of a link for one person take turns. The lock is the no-key kind: it
    does not block an insert that references the person."""
    return Person.objects.select_for_update(no_key=True).get(pk=person_id)


def login_of(person_id: UUID) -> PortalUser | None:
    """The person's login, if they have one."""
    return PortalUser.objects.filter(person_id=person_id).first()


def invite_kind(login: PortalUser | None) -> InviteKind:
    """What an invite is for at this moment: `reset` for a person whose
    login has a password, which the link will replace, and `new` otherwise.
    It is worked out each time it is shown and stored nowhere."""
    return "reset" if login is not None and login.has_usable_password() else "new"


def usable_invite(person_id: UUID) -> UsableInvite | None:
    """The person's usable invite. There is at most one: only the newest
    can be."""
    with connection.cursor() as cursor:
        cursor.execute(_USABLE_INVITE_OF_PERSON_SQL, [person_id])
        row = cursor.fetchone()
    return None if row is None else UsableInvite(*row)


def _person_of_invite(invite_id: UUID) -> UUID | None:
    """The person an invite is for; None for an invite the set company
    cannot see, which is one of another company or one that is not there."""
    return (
        PortalInvite.objects.filter(pk=invite_id)
        .values_list("person_id", flat=True)
        .first()
    )


def usable_invite_by_id(invite_id: UUID) -> UsableInvite | None:
    """The invite with that id if the set company can see it and it is
    usable; None for one that is spent, another company's, or not there."""
    person_id = _person_of_invite(invite_id)
    if person_id is None:
        return None
    usable = usable_invite(person_id)
    return usable if usable is not None and usable.id == invite_id else None


# --- Links -------------------------------------------------------------------


def invite_token(company_id: UUID, invite_id: UUID) -> str:
    """The token of an invite: its company and its id, as text, signed. Its
    first part, up to the first colon, is the same every time; nothing
    stores it."""
    return signing.dumps({"c": str(company_id), "i": str(invite_id)}, salt=TOKEN_SALT)


def link_path(company_id: UUID, invite_id: UUID) -> str:
    """The path of an invite's link, the token after `#`."""
    return f"{ACTIVATE_PATH}#token={invite_token(company_id, invite_id)}"


def read_token(token: str) -> tuple[UUID, UUID]:
    """The (company id, invite id) a token was made from: the first step of
    using a link. Raises LinkNotFound for a string this server did not sign
    as a link. Nothing is read from the database: the invite's own row
    decides whether the link still works, and that is asked afterwards."""
    try:
        value = signing.loads(token, salt=TOKEN_SALT)
        return UUID(value["c"]), UUID(value["i"])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        raise LinkNotFound from None


def take_link(staff: StaffUser, invite_id: UUID) -> str | None:
    """The path of a usable invite's link, for a staff member to hand over,
    or None for an invite that is spent or not visible. Whoever holds a link
    can set the owner's password, so each taking leaves an audit entry that
    names the staff member, the person and the invite, and not the token.
    The caller decides who may take a link."""
    invite = usable_invite_by_id(invite_id)
    if invite is None:
        return None
    _audit(
        staff.company_id,
        actor_type="staff",
        actor_id=staff.id,
        command_name="take_portal_link",
        payload={"person_id": str(invite.person_id), "invite_id": str(invite.id)},
    )
    return link_path(staff.company_id, invite.id)


def invite_details(company_id: UUID, invite_id: UUID) -> tuple[str, str]:
    """(full name, email) of the person a usable link is for, so that the
    page can say whose password is being set. The two ids are those
    `read_token` gives. Leaves the company set to that company. Raises
    LinkNotFound for an invite that is spent or not there."""
    set_company(company_id)
    invite = usable_invite_by_id(invite_id)
    if invite is None:
        raise LinkNotFound
    full_name = Person.objects.values_list("full_name", flat=True).get(
        pk=invite.person_id
    )
    return full_name, invite.email


# --- Setting a password -------------------------------------------------------


def set_password(company_id: UUID, invite_id: UUID, password: str) -> PortalUser:
    """Use an invite: give its person a login with this password, or replace
    the password of the login they have. The two ids are those `read_token`
    gives. Returns the login, with the company left set to its company.

    Raises LinkNotFound, WeakPassword or EmailInUse, each with nothing
    changed. A link works once: the invite that set a login's password is
    spent, and two uses at the same time take turns on the person's row, so
    that the second finds the first.
    """
    set_company(company_id)
    person_id = _person_of_invite(invite_id)
    if person_id is None:
        raise LinkNotFound
    lock_person(person_id)
    # Asked under the lock, never before it: another use of the link, a
    # newer invite or a change of access may have committed while this call
    # waited its turn.
    usable = usable_invite(person_id)
    if usable is None or usable.id != invite_id:
        raise LinkNotFound
    login = login_of(person_id)
    kind = invite_kind(login)

    # The validators read the attributes of the user they are given, here
    # the email, and refuse a password that resembles one. The type checker's
    # stubs know one user model, the staff one, so the login is handed over
    # as an object of no declared type.
    carrier: Any = PortalUser(email=usable.email)
    try:
        validate_password(password, user=carrier)
    except ValidationError as exc:
        raise WeakPassword(list(exc.messages)) from exc

    is_new = login is None
    if login is None:
        login = PortalUser(company_id=company_id, person_id=person_id)
    login.email = usable.email
    login.set_password(password)
    login.password_invite_id = usable.id
    # The email may have become the login of another person of this company
    # since the invite was made, and two such uses can run at once, each
    # under its own person's lock. So the check is the write itself, against
    # the key that makes an email one login within a company. Nested, so
    # that a refused write leaves the transaction usable and nothing behind.
    # A login of another company with this email is no obstacle and is not
    # looked for.
    try:
        with transaction.atomic():
            if is_new:
                login.save(force_insert=True)
            else:
                login.save(update_fields=["email", "password", "password_invite"])
    except IntegrityError as exc:
        constraint = getattr(
            getattr(exc.__cause__, "diag", None), "constraint_name", None
        )
        if constraint == "portal_user_company_email_uniq":
            raise EmailInUse from exc
        raise
    _audit(
        company_id,
        actor_type="system",
        actor_id=None,
        command_name="activate_portal_login",
        payload={
            "person_id": str(person_id),
            "invite_id": str(usable.id),
            "kind": kind,
        },
    )
    return login


# --- Shutting access and opening it again -------------------------------------


def shut_access(person: Person) -> bool:
    """Shut a person's access. The caller holds the lock on the person row.

    A login that is on is turned off, its password thrown away and the
    invite that set it forgotten. Throwing the password away ends every open
    session for good, since a session is checked against the password on
    every request. A person with no login gets one that is off, with no
    email and no password, so that a link sent to the wrong person is dead
    before it is used. Either way every invite made so far is spent, and
    stays spent when access is opened again.

    Returns False, with nothing changed, for a person who has no login and
    was never invited. A login that is already off is left as it is.
    """
    login = login_of(person.id)
    if login is None:
        if not PortalInvite.objects.filter(person_id=person.id).exists():
            return False
        PortalUser(
            company_id=person.company_id,
            person_id=person.id,
            email=None,
            password=make_password(None),
            is_active=False,
            access_changed_at=Now(),
        ).save(force_insert=True)
        return True
    if login.is_active:
        PortalUser.objects.filter(pk=login.pk).update(
            is_active=False,
            password=make_password(None),
            password_invite=None,
            access_changed_at=Now(),
        )
    return True


def open_access(person: Person) -> bool:
    """Open a person's access again. The caller holds the lock on the person
    row. Nothing that existed comes back: the password is thrown away once
    more and the invite that set it forgotten, in case the login was turned
    off in some other way than `shut_access`, with its password still in
    place. Every earlier invite stays spent, so the owner needs a new link.

    Returns False, with nothing changed, for a person who has no login. A
    login that is already on is left as it is.
    """
    login = login_of(person.id)
    if login is None:
        return False
    if not login.is_active:
        PortalUser.objects.filter(pk=login.pk).update(
            is_active=True,
            password=make_password(None),
            password_invite=None,
            access_changed_at=Now(),
        )
    return True


def _audit(
    company_id: UUID,
    *,
    actor_type: str,
    actor_id: UUID | None,
    command_name: str,
    payload: dict[str, Any],
) -> None:
    """Record, in the caller's transaction, something done here outside the
    action layer. The payload never holds a password, a token or a link."""
    AuditEntry.objects.create(
        company_id=company_id,
        actor_type=actor_type,
        actor_id=actor_id,
        command_name=command_name,
        payload=payload,
        outcome="executed",
        request_id=uuid4(),
    )
