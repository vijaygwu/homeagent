"""The commands of who checked and what was sent. Importing this package
registers the four there are."""

import datetime
from importlib import import_module
from uuid import UUID

from actions.actor import CommandContext
from actions.registry import CommandDenied


def recording_staff_id(ctx: CommandContext) -> UUID:
    """The staff member who records. Each of the four records is a
    person's word, stored under that person, so the system actor is
    refused as not allowed: it has no staff user to name, and the tables
    cannot hold it. An agent never gets this far: it may propose one of the
    four and no more, whatever level is set, and a proposal a staff member
    approves runs as that staff member."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


def utc_day(moment: datetime.datetime) -> datetime.date:
    """The UTC day of a stored time: the day a page shows for the time a
    packet was made and a sheet was finalized."""
    return moment.astimezone(datetime.UTC).date()


# Imported after the two helpers, which the command modules take from here.
for _module in (
    "record_answer_sheet_sent",
    "record_packet_given",
    "record_packet_ratified",
    "review_bank_reconciliation",
):
    import_module(f"{__name__}.{_module}")
