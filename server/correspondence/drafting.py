"""What stands in the way of a draft: the one function
(docs/specs/m4-2-2-owner-reply-agent.md, "Which emails it drafts").

The Owner reply agent drafts a reply only for an email whose sender code
can place in one association. `why_no_draft` gives the first of four
things that stands in the way, or None: the email is finished or drafted
already; the sender's address is on no record of someone who owns a home
today; the sender's homes are of more than one association; or
`finalize_owner_reply` is switched off for agents in that association.

The agent's runner asks it before the model is called and once more
before it writes, and the email's reading asks it for an email whose
status is `new`, so that a page says what the runner would do. It reads
the email's handling and draft, the sender's homes and the level, and
nothing else: no text of an email, no document and no account. What a
request would hold, and whether anything can be sent, is the runner's own
to ask, in `agents/owner_reply.py`.

Code, and never a model or an email's text, says which association and
which home an email is about: `association_of` and `home_of` read them
from the sender the one rule of `correspondence/sender.py` gave.
"""

from uuid import UUID

from actions.execute import autonomy_level
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReplyDraft
from correspondence.sender import Sender, SenderHome

# The command a draft waits as a proposal of.
FINALIZE_COMMAND = "finalize_owner_reply"

# What stands in the way of a draft, in the order it is asked.
GONE = "gone"
NO_ASSOCIATION = "no_association"
SEVERAL_ASSOCIATIONS = "several_associations"
LEVEL_OFF = "level_off"
NO_DRAFT_REASONS = (GONE, NO_ASSOCIATION, SEVERAL_ASSOCIATIONS, LEVEL_OFF)


def association_of(found: Sender) -> UUID | None:
    """The one association of the sender's homes, or None where the sender
    owns no home today or owns homes of more than one association."""
    associations = {home.association_id for home in found.homes}
    if len(associations) != 1:
        return None
    return next(iter(associations))


def home_of(found: Sender) -> SenderHome | None:
    """The sender's one home, where the sender owns exactly one, and none
    where the sender owns several: which of several homes an email is
    about is a person's choice."""
    return found.homes[0] if found.standing == "owner_of_one" else None


def why_no_draft(email: OwnerEmail, found: Sender) -> str | None:
    """The first thing that stands in the way of a draft of this email,
    whose sender the one rule found, or None where nothing of the four
    does."""
    # The email has a handling or a draft: an email is finished once and
    # drafted once.
    if (
        OwnerEmailHandling.objects.filter(email_id=email.id).exists()
        or OwnerReplyDraft.objects.filter(email_id=email.id).exists()
    ):
        return GONE
    # An address on no record, or on the record of someone who owns no
    # home today, has no association by code: a person chooses it.
    if found.standing in ("unknown", "owns_no_home"):
        return NO_ASSOCIATION
    association_id = association_of(found)
    if association_id is None:
        return SEVERAL_ASSOCIATIONS
    if autonomy_level(association_id, FINALIZE_COMMAND) == "off":
        return LEVEL_OFF
    return None
