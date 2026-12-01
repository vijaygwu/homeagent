"""An owner's email's status: the one rule
(docs/specs/m4-2-1-owner-emails.md, "One rule each").

An email's status is not stored. It is `replied` or `set_aside` by the
kind of its row of `owner_email_handling`, and `new` with none.
`owner_email_status` is the rule for a row, and `owner_emails_with_status`
and `owner_emails_not_finished` are the same rule for a statement. Whoever
shows or counts a status calls it here. The second piece adds its states
here.
"""

from typing import Literal

from django.db.models import Exists, OuterRef, Q

from correspondence.models import HANDLING_KINDS, OwnerEmailHandling

OwnerEmailStatus = Literal["new", "replied", "set_aside"]
OWNER_EMAIL_STATUSES: tuple[str, ...] = ("new", "replied", "set_aside")
# The statuses of an email that is not finished.
OWNER_EMAILS_NOT_FINISHED = ("new",)


def owner_email_status(handling_kind: str | None) -> str:
    """An email's status, from the kind of its handling, or None when
    nothing has finished it."""
    return "new" if handling_kind is None else handling_kind


def owner_emails_with_status(status: str) -> Q:
    """The same rule as a condition on an email, for where a page of
    emails is filtered by a status or the emails of one are counted."""
    handlings = OwnerEmailHandling.objects.filter(email_id=OuterRef("pk"))
    if status in HANDLING_KINDS:
        return Q(Exists(handlings.filter(kind=status)))
    if status == "new":
        return ~Q(Exists(handlings))
    raise ValueError(f"{status!r} is no status of an owner's email")


def owner_emails_not_finished() -> Q:
    """The emails that are not finished, as a condition: the conditions
    `owner_emails_with_status` gives for the statuses of
    OWNER_EMAILS_NOT_FINISHED, joined by "or", and no condition of its
    own. It is `status=waiting` of the list of the emails."""
    waiting = Q()
    for status in OWNER_EMAILS_NOT_FINISHED:
        waiting |= owner_emails_with_status(status)
    return waiting
