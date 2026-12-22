"""The reading inside the request
(docs/specs/m4-8-architectural-request-agent.md, "Which way it runs").

While `ARCHITECTURAL_STAND_IN` is on, the request that stores an owner's
architectural request has the stand-in read it at once, by the runner's own
code and in the request's own transaction. The stand-in calls no model: no
request waits for one. While the setting is off this does nothing, and the
runner's command reads.

The owner's request is stored whatever happens here. The reading is made
inside a savepoint, and what it raises is caught: everything of it is rolled
back, the request waits with nothing read for it, and one line is logged
that holds the request's id and the error's class, and never its text, which
could hold a request's.
"""

import logging
from types import TracebackType
from typing import Self
from uuid import UUID

from django.conf import settings
from django.db import transaction

from agents.architectural_request import read_requests
from agents.architectural_request_stand_in import StandInRequestReader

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
    """Have the stand-in read a request that was just stored, where the
    setting says so. A request that was read before is left as it is."""
    if not settings.ARCHITECTURAL_STAND_IN:
        return
    caught = _Caught()
    with caught, transaction.atomic():
        read_requests(company_id, [request_id], StandInRequestReader())
    if caught.error is not None:
        logger.error(
            "architectural request %s could not be read: %s", request_id, caught.error
        )
