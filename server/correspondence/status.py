"""An owner's email's status: the one rule
(docs/specs/m4-2-1-owner-emails.md, "One rule each", and
docs/specs/m4-2-2-owner-reply-agent.md, "Status, readings, Work and what
the log names").

An email's status is not stored. It is `replied` or `set_aside` by the
kind of its row of `owner_email_handling`. With no handling it is `new`
while the Owner reply agent has made nothing of it; `drafted` where its
row of `owner_reply_draft` is `proposed` and that draft's proposal is
pending, so that a drafted reply waits for a person; and `needs_person` in
every other case, which is a draft that needs a person or one whose
proposal was rejected.

`owner_email_status` is the rule for a row, and `owner_emails_with_status`,
`owner_emails_not_finished` and `owner_emails_to_answer` are the same rule
for a statement. Whoever shows or counts a status calls it here.
"""

from typing import Literal

from django.db.models import Exists, OuterRef, Q

from correspondence.models import (
    HANDLING_KINDS,
    OwnerEmailHandling,
    OwnerReplyDraft,
)

OwnerEmailStatus = Literal["new", "drafted", "needs_person", "replied", "set_aside"]
OWNER_EMAIL_STATUSES: tuple[str, ...] = (
    "new",
    "drafted",
    "needs_person",
    "replied",
    "set_aside",
)
# The statuses of an email that is not finished.
OWNER_EMAILS_NOT_FINISHED = ("new", "drafted", "needs_person")
# The statuses of an email a person writes the reply to: one the agent made
# nothing of, and one whose draft needs a person. A drafted email is not
# among them: it waits as its proposal.
OWNER_EMAILS_TO_ANSWER = ("new", "needs_person")

# What a draft's row and its proposal's row hold while the draft waits for
# a person.
_PROPOSED = "proposed"
_PENDING = "pending"


def owner_email_status(
    handling_kind: str | None,
    draft_outcome: str | None,
    proposal_status: str | None,
) -> str:
    """An email's status, from the kind of its handling, or None when
    nothing has finished it; the outcome of its draft, or None when the
    agent has made none; and the status of that draft's proposal, or None
    when the draft names none."""
    if handling_kind is not None:
        return handling_kind
    if draft_outcome is None:
        return "new"
    if draft_outcome == _PROPOSED and proposal_status == _PENDING:
        return "drafted"
    return "needs_person"


def owner_emails_with_status(status: str) -> Q:
    """The same rule as a condition on an email, for where a page of
    emails is filtered by a status or the emails of one are counted."""
    handlings = OwnerEmailHandling.objects.filter(email_id=OuterRef("pk"))
    if status in HANDLING_KINDS:
        return Q(Exists(handlings.filter(kind=status)))
    drafts = OwnerReplyDraft.objects.filter(email_id=OuterRef("pk"))
    waiting = drafts.filter(outcome=_PROPOSED, proposal__status=_PENDING)
    if status == "new":
        return ~Q(Exists(handlings)) & ~Q(Exists(drafts))
    if status == "drafted":
        return ~Q(Exists(handlings)) & Q(Exists(waiting))
    if status == "needs_person":
        return ~Q(Exists(handlings)) & Q(Exists(drafts)) & ~Q(Exists(waiting))
    raise ValueError(f"{status!r} is no status of an owner's email")


def _any_of(statuses: tuple[str, ...]) -> Q:
    """The conditions `owner_emails_with_status` gives for these statuses,
    joined by "or", and no condition of its own."""
    condition = Q()
    for status in statuses:
        condition |= owner_emails_with_status(status)
    return condition


def owner_emails_not_finished() -> Q:
    """The emails that are not finished, as a condition: the conditions
    `owner_emails_with_status` gives for the statuses of
    OWNER_EMAILS_NOT_FINISHED, joined by "or", and no condition of its
    own. It is `status=waiting` of the list of the emails."""
    return _any_of(OWNER_EMAILS_NOT_FINISHED)


def owner_emails_to_answer() -> Q:
    """The emails a person writes the reply to, as a condition: the
    conditions `owner_emails_with_status` gives for the statuses of
    OWNER_EMAILS_TO_ANSWER, joined by "or", and no condition of its own.
    They are the items of the kind `owner_email` on Work."""
    return _any_of(OWNER_EMAILS_TO_ANSWER)
