"""The reading inside the request
(docs/specs/m5-1-association-onboarding.md, "Which way it runs").

While `ONBOARDING_STAND_IN` is on, **Read the documents** is answered by the
stand-in in the press's own transaction, by the runner's own code. The
stand-in calls no model: no press waits for one. While the setting is off
this does nothing, and the request waits for the runner.

The request is stored whatever happens here. The reading is made inside a
savepoint, and what it raises is caught: everything of it is rolled back, no
proposal is left, and the request is recorded as one whose call failed, so
that the sheet says that the documents could not be read and offers **Ask
again** at once. One line is logged that holds the request's id and the
error's class, and never its text, which could hold a document's.
"""

import logging
from types import TracebackType
from typing import Self
from uuid import UUID

from django.conf import settings
from django.db import transaction

from agents.onboarding import read_sheets, record_failure
from agents.onboarding_stand_in import StandInSheetReader

logger = logging.getLogger(__name__)


class _Caught:
    """A block whose error goes no further: its class name is kept, and
    never its text."""

    error: str | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        raised: BaseException | None,
        trace: TracebackType | None,
    ) -> bool:
        if isinstance(raised, Exception):
            self.error = type(raised).__name__
            return True
        return False


def read_at_once(company_id: UUID, request_id: UUID) -> None:
    """Have the stand-in answer a request that was just stored, where the
    setting says so. One that was answered before is left as it is."""
    if not settings.ONBOARDING_STAND_IN:
        return
    reader = StandInSheetReader()
    caught = _Caught()
    with caught, transaction.atomic():
        read_sheets(company_id, [request_id], reader)
    if caught.error is None:
        return
    logger.error("sheet request %s could not be read: %s", request_id, caught.error)
    # The savepoint is gone, and what is written now is not part of it. Where
    # this fails too the request waits, and can be asked again in twenty
    # minutes.
    failed = _Caught()
    with failed, transaction.atomic():
        record_failure(company_id, request_id, reader.model_id)
    if failed.error is not None:
        logger.error(
            "sheet request %s could not be recorded as failed: %s",
            request_id,
            failed.error,
        )
