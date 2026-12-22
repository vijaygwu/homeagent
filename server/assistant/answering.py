"""The answer inside the request
(docs/specs/m4-3-homeowner-assistant.md, "Which way it runs").

While `ASSISTANT_STAND_IN` is on, the request that stores a question has the
stand-in read it at once, by the runner's own code and in the request's own
transaction. The stand-in calls no model: no request waits for one. While
the setting is off this does nothing, and the runner's command answers.

The question is stored whatever happens here. The reading is made inside a
savepoint, and what it raises is caught: everything of it is rolled back,
the question stays `new`, which is on the staff's list, and one line is
logged that holds the question's id and the error's class, and never its
text, which could hold a question's.
"""

import logging
from types import TracebackType
from typing import Self
from uuid import UUID

from django.conf import settings
from django.db import transaction

from agents.homeowner_assistant import answer_questions
from agents.homeowner_assistant_model import StandInHomeownerModel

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


def answer_at_once(company_id: UUID, question_id: UUID) -> None:
    """Have the stand-in read a question that was just stored, where the
    setting says so. A question that was read before is left as it is."""
    if not settings.ASSISTANT_STAND_IN:
        return
    caught = _Caught()
    with caught, transaction.atomic():
        answer_questions(company_id, [question_id], StandInHomeownerModel())
    if caught.error is not None:
        logger.error(
            "the assistant could not read question %s: %s", question_id, caught.error
        )
