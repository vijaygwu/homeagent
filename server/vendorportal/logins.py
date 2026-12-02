"""Links, and the only code that creates or changes a vendor's login.

The sibling of `portal/logins.py`, the owner's, function for function, with
a vendor in a person's place. It imports nothing of that module; a test
holds the two to the same public functions by name.

The functions here do the database work and take no request, so that the
commands, the endpoints and the tests all go through them. Each must be
called inside a transaction.

A link is never stored. It is the invite's id and the company's id, signed
with the server's secret, and it is worked out each time a staff member
takes it. Whether it still works is decided by the invite's row, the
vendor's login and the vendor's own address as they are at that moment: see
`USABLE_INVITE_SQL`.

Setting a password is done here, outside the action layer: a command's
payload is stored in the audit log and in the stored result, and a password
must be in neither. It writes its own audit entry, which holds neither the
password nor the token. It is two functions: `read_token` turns a token into
the two ids it was made from, and `set_password` takes those two ids and a
password and does the rest.

Nothing here looks at another company's logins, and nothing here reads
whether a vendor is marked active. An email is unique within a company, and
every question asked of the two tables is asked through the fence.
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
from tenancy.context import set_company
from tenancy.models import Vendor
from vendorportal.models import VendorPortalInvite, VendorPortalUser

# Namespaces the signature: a string signed for anything else, by the same
# secret, is not a link. A link signed for an owner opens nothing here, and
# one signed here opens nothing of an owner's.
TOKEN_SALT = "vendor-portal.invite"
# The page a link opens. The token is in the part of the address after `#`,
# which a browser does not send to a server, so it is in no server's log.
ACTIVATE_PATH = "/vendor-portal/activate"

InviteKind = Literal["new", "reset"]

# Whether the invite `i`, beside the login `l` of its vendor if there is one
# (a LEFT JOIN), is usable. All five must hold:
#   1. it is the vendor's newest invite, by (created_at, id);
#   2. it has not expired, by the time of the statement that asks;
#   3. it is not the invite that set the login's present password;
#   4. the vendor has no login, or a login that is on and whose access was
#      last changed, if ever, before the invite was made;
#   5. the invite's email is still the vendor's, trimmed and in lower case:
#      `update_vendor` can change a vendor's address, and a link made for an
#      address that was put right must open nothing.
# An invite that is not usable is spent, whatever the reason. Who made the
# invite and who took its link play no part, and neither does whether the
# vendor is marked active. The rule is written once, here, and every
# statement that asks the question uses it.
USABLE_INVITE_SQL = """(
    NOT EXISTS (SELECT 1 FROM vendor_portal_invite newer
                WHERE newer.vendor_id = i.vendor_id
                  AND (newer.created_at, newer.id) > (i.created_at, i.id))
    AND i.expires_at > statement_timestamp()
    AND (l.id IS NULL
         OR (l.is_active
             AND l.password_invite_id IS DISTINCT FROM i.id
             AND (l.access_changed_at IS NULL
                  OR l.access_changed_at < i.created_at)))
    AND EXISTS (SELECT 1 FROM vendor invited
                WHERE invited.id = i.vendor_id
                  AND lower(btrim(invited.email)) = i.email)
)"""

_USABLE_INVITE_OF_VENDOR_SQL = f"""
SELECT i.id, i.vendor_id, i.email, i.created_at, i.expires_at
FROM vendor_portal_invite i
LEFT JOIN vendor_portal_user l ON l.vendor_id = i.vendor_id
WHERE i.vendor_id = %s AND {USABLE_INVITE_SQL}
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
    """The login of another vendor of the same company holds the invite's
    email."""


@dataclass(frozen=True)
class UsableInvite:
    """An invite whose link works right now."""

    id: UUID
    vendor_id: UUID
    email: str
    created_at: datetime.datetime
    expires_at: datetime.datetime


def lock_vendor(vendor_id: UUID) -> Vendor:
    """Lock the vendor's row, so that an invite, a change of access and the
    use of a link for one vendor take turns. The lock is the no-key kind: it
    does not block an insert that references the vendor."""
    return Vendor.objects.select_for_update(no_key=True).get(pk=vendor_id)


def login_of(vendor_id: UUID) -> VendorPortalUser | None:
    """The vendor's login, if it has one."""
    return VendorPortalUser.objects.filter(vendor_id=vendor_id).first()


def invite_kind(login: VendorPortalUser | None) -> InviteKind:
    """What an invite is for at this moment: `reset` for a vendor whose
    login has a password, which the link will replace, and `new` otherwise.
    It is worked out each time it is shown and stored nowhere."""
    return "reset" if login is not None and login.has_usable_password() else "new"


def usable_invite(vendor_id: UUID) -> UsableInvite | None:
    """The vendor's usable invite. There is at most one: only the newest
    can be."""
    with connection.cursor() as cursor:
        cursor.execute(_USABLE_INVITE_OF_VENDOR_SQL, [vendor_id])
        row = cursor.fetchone()
    return None if row is None else UsableInvite(*row)


def _vendor_of_invite(invite_id: UUID) -> UUID | None:
    """The vendor an invite is for; None for an invite the set company
    cannot see, which is one of another company or one that is not there."""
    return (
        VendorPortalInvite.objects.filter(pk=invite_id)
        .values_list("vendor_id", flat=True)
        .first()
    )


def usable_invite_by_id(invite_id: UUID) -> UsableInvite | None:
    """The invite with that id if the set company can see it and it is
    usable; None for one that is spent, another company's, or not there."""
    vendor_id = _vendor_of_invite(invite_id)
    if vendor_id is None:
        return None
    usable = usable_invite(vendor_id)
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
    as a vendor's link. Nothing is read from the database: the invite's own
    row decides whether the link still works, and that is asked afterwards."""
    try:
        value = signing.loads(token, salt=TOKEN_SALT)
        return UUID(value["c"]), UUID(value["i"])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        raise LinkNotFound from None


def take_link(staff: StaffUser, invite_id: UUID) -> str | None:
    """The path of a usable invite's link, for a staff member to hand over,
    or None for an invite that is spent or not visible. Whoever holds a link
    can set the vendor's password, so each taking leaves an audit entry that
    names the staff member, the vendor and the invite, and not the token.
    The caller decides who may take a link."""
    invite = usable_invite_by_id(invite_id)
    if invite is None:
        return None
    _audit(
        staff.company_id,
        actor_type="staff",
        actor_id=staff.id,
        command_name="take_vendor_link",
        payload={"vendor_id": str(invite.vendor_id), "invite_id": str(invite.id)},
    )
    return link_path(staff.company_id, invite.id)


def invite_details(company_id: UUID, invite_id: UUID) -> tuple[str, str]:
    """(name, email) of the vendor a usable link is for, so that the page
    can say whose password is being set. The two ids are those `read_token`
    gives. Leaves the company set to that company. Raises LinkNotFound for
    an invite that is spent or not there."""
    set_company(company_id)
    invite = usable_invite_by_id(invite_id)
    if invite is None:
        raise LinkNotFound
    name = Vendor.objects.values_list("name", flat=True).get(pk=invite.vendor_id)
    return name, invite.email


# --- Setting a password -------------------------------------------------------


def set_password(company_id: UUID, invite_id: UUID, password: str) -> VendorPortalUser:
    """Use an invite: give its vendor a login with this password, or replace
    the password of the login it has. The two ids are those `read_token`
    gives. Returns the login, with the company left set to its company.

    Raises LinkNotFound, WeakPassword or EmailInUse, each with nothing
    changed. A link works once: the invite that set a login's password is
    spent, and two uses at the same time take turns on the vendor's row, so
    that the second finds the first.
    """
    set_company(company_id)
    vendor_id = _vendor_of_invite(invite_id)
    if vendor_id is None:
        raise LinkNotFound
    lock_vendor(vendor_id)
    # Asked under the lock, never before it: another use of the link, a
    # newer invite, a change of access or a change of the vendor's address
    # may have committed while this call waited its turn.
    usable = usable_invite(vendor_id)
    if usable is None or usable.id != invite_id:
        raise LinkNotFound
    login = login_of(vendor_id)
    kind = invite_kind(login)

    # The validators read the attributes of the user they are given, here
    # the email, and refuse a password that resembles one. The type checker's
    # stubs know one user model, the staff one, so the login is handed over
    # as an object of no declared type.
    carrier: Any = VendorPortalUser(email=usable.email)
    try:
        validate_password(password, user=carrier)
    except ValidationError as exc:
        raise WeakPassword(list(exc.messages)) from exc

    is_new = login is None
    if login is None:
        login = VendorPortalUser(company_id=company_id, vendor_id=vendor_id)
    login.email = usable.email
    login.set_password(password)
    login.password_invite_id = usable.id
    # The email may have become the login of another vendor of this company
    # since the invite was made, and two such uses can run at once, each
    # under its own vendor's lock. So the check is the write itself, against
    # the key that makes an email one login within a company. Nested, so
    # that a refused write leaves the transaction usable and nothing behind.
    # A login of another company with this email is no obstacle and is not
    # looked for, and neither is an owner's login.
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
        if constraint == "vendor_portal_user_company_email_uniq":
            raise EmailInUse from exc
        raise
    _audit(
        company_id,
        actor_type="system",
        actor_id=None,
        command_name="activate_vendor_login",
        payload={
            "vendor_id": str(vendor_id),
            "invite_id": str(usable.id),
            "kind": kind,
        },
    )
    return login


# --- Shutting access and opening it again -------------------------------------


def shut_access(vendor: Vendor) -> bool:
    """Shut a vendor's access. The caller holds the lock on the vendor's row.

    A login that is on is turned off, its password thrown away and the
    invite that set it forgotten. Throwing the password away ends every open
    session for good, since a session is checked against the password on
    every request. A vendor with no login gets one that is off, with no
    email and no password, so that a link sent to the wrong address is dead
    before it is used. Either way every invite made so far is spent, and
    stays spent when access is opened again.

    Returns False, with nothing changed, for a vendor that has no login and
    was never invited. A login that is already off is left as it is.
    """
    login = login_of(vendor.id)
    if login is None:
        if not VendorPortalInvite.objects.filter(vendor_id=vendor.id).exists():
            return False
        VendorPortalUser(
            company_id=vendor.company_id,
            vendor_id=vendor.id,
            email=None,
            password=make_password(None),
            is_active=False,
            access_changed_at=Now(),
        ).save(force_insert=True)
        return True
    if login.is_active:
        VendorPortalUser.objects.filter(pk=login.pk).update(
            is_active=False,
            password=make_password(None),
            password_invite=None,
            access_changed_at=Now(),
        )
    return True


def open_access(vendor: Vendor) -> bool:
    """Open a vendor's access again. The caller holds the lock on the
    vendor's row. Nothing that existed comes back: the password is thrown
    away once more and the invite that set it forgotten, in case the login
    was turned off in some other way than `shut_access`, with its password
    still in place. Every earlier invite stays spent, so the vendor needs a
    new link.

    Returns False, with nothing changed, for a vendor that has no login. A
    login that is already on is left as it is.
    """
    login = login_of(vendor.id)
    if login is None:
        return False
    if not login.is_active:
        VendorPortalUser.objects.filter(pk=login.pk).update(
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
