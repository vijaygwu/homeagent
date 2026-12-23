"""A pasted document is refused before its text is read
(docs/specs/m5-1-association-onboarding.md, decision 3 as narrowed
on 2026-12-22).

The founder approved on 2026-12-22 that a hosted copy refuses a pasted document
before reading it and logs the attempt without its text. That the entry is
written by the middleware, outside the action layer, is this piece's way of
doing it.

The action layer keeps the whole payload of every call in the audit log, a
refused one's too. On a copy that takes in no document from a person, which
every hosted copy is, a refusal inside the command would so keep the very
text the copy must not hold, for good, where the next visitor can read it.
So there the call is answered here, before anything has read the request's
body, and the entry says who, when, which command and why, and holds `{}`.

This is the fourth file that writes an audit entry outside the action layer,
after the bootstrap and the two kinds of login. It cannot go through it:
`execute` is handed a payload and keeps it. The command's own refusal stays,
for an approval and for a call inside the process.

One command is closed and no other. A text sent by hand to another command
is kept as it always was, which the spec names as a known limit.
"""

from collections.abc import Callable
from typing import Any
from uuid import uuid4

from django.conf import settings
from django.db import transaction
from django.http import HttpRequest, HttpResponse, QueryDict
from ninja.errors import HttpError

from accounts.auth import StaffSessionAuth
from accounts.models import StaffUser
from actions.api import http_status, response_body
from actions.execute import CommandOutcome
from actions.registry import error_text
from audit.models import AuditEntry

# The name actions/api.py gives the command's address.
_URL_NAME = "command_record_document"
_CODE = "document_entry_off"
# The name onboarding/api.py gives the address a PDF is sent to.
_PDF_URL_NAME = "document_pdf"


class DocumentEntryOff:
    """Answers `POST /api/commands/record_document` while `DOCUMENT_ENTRY` is
    off, and keeps the forgery check from reading a PDF that is sent.
    Django's own forgery check passes the API's addresses by, and ninja makes
    that check inside `StaffSessionAuth`. That one reads a form's fields, and
    the empty `request.POST` below is what stops it."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self._get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        return self._get_response(request)

    def process_view(
        self,
        request: HttpRequest,
        _view: Callable[..., HttpResponse],
        _args: tuple[Any, ...],
        _kwargs: dict[str, Any],
    ) -> HttpResponse | None:
        """The refusal, or None for every other request and for a caller who
        is not signed in or fails the forgery check: the view then answers as
        it does today, and its own look at both comes before it reads the
        body."""
        match = request.resolver_match
        if match is not None and match.url_name == _PDF_URL_NAME:
            # On every copy: a file sent as a form would otherwise be read, and
            # a large one written to a disk, by the forgery check below, before
            # anything asked who sends it. The view refuses it unread
            # (docs/specs/m5-2-a-pdf-that-holds-text.md, "The upload").
            request.POST = QueryDict()
            # Nor does Django hold a transaction while the file arrives and is
            # read: the view has its own, around what it asks the database.
            transaction.non_atomic_requests(_view)
            return None
        if (
            settings.DOCUMENT_ENTRY
            or request.method != "POST"
            or match is None
            or match.url_name != _URL_NAME
        ):
            return None
        # Ninja's forgery check, in the auth below, looks for its token among
        # a form's fields first, and would read the body for them. Set here to
        # no fields, it takes the header, which is where the product's own
        # pages put it. This line is what keeps the body unread.
        request.POST = QueryDict()
        # A middleware runs outside the request's own transaction, and the
        # company is set for one transaction alone.
        with transaction.atomic():
            try:
                staff = StaffSessionAuth()(request)
            except HttpError:
                return None
            if not isinstance(staff, StaffUser):
                return None
            outcome = _refused(staff)
        # Not at the top: the API's module reads every router of the product.
        from homeagent.api import api

        return api.create_response(
            request, response_body(outcome), status=http_status(outcome)
        )


def _refused(staff: StaffUser) -> CommandOutcome:
    """Record the attempt, with nothing of what was sent, and give the
    outcome `execute` gives for the command's own refusal. The company must
    be set."""
    detail = error_text(_CODE)
    entry = AuditEntry.objects.create(
        company_id=staff.company_id,
        actor_type="staff",
        actor_id=staff.id,
        command_name="record_document",
        payload={},
        outcome="rejected_invalid",
        request_id=uuid4(),
        error_code=_CODE,
        error_detail=detail,
    )
    return CommandOutcome(
        outcome="rejected_invalid",
        result=None,
        audit_id=entry.id,
        error_code=_CODE,
        detail=detail,
        replayed=False,
    )
