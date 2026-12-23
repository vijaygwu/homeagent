"""The command endpoints, the proposals list, and the handler that audits a
command request refused before it reached the action layer."""

import json
from collections.abc import Callable
from typing import Annotated, Any, Literal
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Field, NinjaAPI, Query, Router, Schema, Status
from ninja.errors import ValidationError
from pydantic import AfterValidator, create_model
from pydantic_core import PydanticCustomError

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import NUL, CommandOutcome, execute, record_rejected
from actions.models import Proposal
from actions.registry import Command, registered_commands
from agents import checks
from audit.api import iso_utc, page_newest_first

router = Router()

_COMMAND_URL_PREFIX = "command_"

# The operations that stand for a command and are not its own: the name of
# the operation's URL, and the command. Such an operation takes what a
# payload must not hold, a file's bytes, and calls the command itself. A
# body of it that is refused as not valid is audited as that command's,
# with the payload `{}`: the body has no `payload` object, and nothing
# else of it is kept.
OPERATIONS_FOR_A_COMMAND = {
    "inspection_photograph_upload": "add_inspection_photograph",
}

# rejected_invalid codes with a status of their own. Every other code a
# handler raises is a conflict with the current state: 409.
_REJECTED_STATUS = {"validation_error": 422, "not_found": 404}


def _no_nul(value: str) -> str:
    """The database cannot take a NUL character in a text."""
    if NUL in value:
        raise PydanticCustomError("nul_character", "must not hold a NUL character")
    return value


# The key of a command's request body, for every operation that takes one.
IdempotencyKey = Annotated[
    str, Field(min_length=1, max_length=200), AfterValidator(_no_nul)
]


class CommandErrorOut(Schema):
    """The body of every command response that is not a success."""

    outcome: Literal["rejected_invalid", "denied_permission", "failed"]
    error_code: str
    detail: str
    audit_id: UUID


class CommandSuccessOut(Schema):
    """What every successful command response holds besides its `result`,
    which each operation types as its own command's Result."""

    outcome: Literal["executed"]
    audit_id: UUID


def http_status(outcome: CommandOutcome) -> int:
    """The HTTP status for the way a staff user's call ended."""
    if outcome.outcome == "executed":
        return 200
    if outcome.outcome == "rejected_invalid":
        return _REJECTED_STATUS.get(outcome.error_code or "", 409)
    if outcome.outcome == "denied_permission":
        return 403
    if outcome.outcome == "failed":
        return 500
    # proposed, held_over_cap and blocked_off happen only to agents, and
    # agents have no HTTP path.
    raise RuntimeError(f"a staff call cannot end as {outcome.outcome}")


def response_body(outcome: CommandOutcome) -> dict[str, Any]:
    """The body of a command's response, for the way the call ended. An
    operation that stands for a command answers with it too."""
    if outcome.outcome == "executed":
        return {
            "outcome": outcome.outcome,
            "result": outcome.result,
            "audit_id": outcome.audit_id,
        }
    return {
        "outcome": outcome.outcome,
        "error_code": outcome.error_code,
        "detail": outcome.detail,
        "audit_id": outcome.audit_id,
    }


def _command_view(command: type[Command]) -> Callable[..., Status[dict[str, Any]]]:
    name = command.name
    # The model's class name must be unique, or every operation would share
    # one body type in the exported schema.
    body_model = create_model(
        f"Command_{name}_Body",
        idempotency_key=(IdempotencyKey, ...),
        payload=(command.Payload, ...),
    )

    def view(request: StaffRequest, body: Any) -> Status[dict[str, Any]]:
        outcome = execute(
            name, body.payload, body.idempotency_key, Actor.for_staff(request.auth)
        )
        return Status(http_status(outcome), response_body(outcome))

    # Ninja reads the body type from the annotation and names the URL after
    # the function, which is how the validation handler below knows a command.
    view.__annotations__["body"] = body_model
    view.__name__ = f"{_COMMAND_URL_PREFIX}{name}"
    view.__doc__ = f"Run the {name} command as the signed-in staff user."
    return view


def add_command_operations(router: Router) -> None:
    """Add POST /commands/<name> for every registered command."""
    for name, command in registered_commands().items():
        success = create_model(
            f"Command_{name}_Response",
            __base__=CommandSuccessOut,
            result=(command.Result, ...),
        )
        router.add_api_operation(
            f"/commands/{name}",
            ["POST"],
            _command_view(command),
            auth=StaffSessionAuth(),
            operation_id=f"{_COMMAND_URL_PREFIX}{name}",
            response={
                200: success,
                403: CommandErrorOut,
                404: CommandErrorOut,
                409: CommandErrorOut,
                422: CommandErrorOut,
                500: CommandErrorOut,
            },
        )


def _rejected_request(request: HttpRequest) -> tuple[dict[str, Any], str | None]:
    """What a refused command request held: its payload if that is an object,
    else {}; its idempotency key if that is usable, else None."""
    try:
        body = json.loads(request.body)
    except ValueError:
        body = None
    if not isinstance(body, dict):
        return {}, None
    payload = body.get("payload")
    key = body.get("idempotency_key")
    return (
        payload if isinstance(payload, dict) else {},
        key
        if isinstance(key, str) and 1 <= len(key) <= 200 and NUL not in key
        else None,
    )


def on_validation_error(
    api: NinjaAPI, request: HttpRequest, exc: ValidationError
) -> HttpResponse:
    """Answer a request Ninja could not validate with 422.

    For a command it also writes the audit entry, since the request never
    reached `execute()`. The response is returned, not raised, so the request
    transaction commits and the entry stays. Every other endpoint gets
    Ninja's default body and nothing is written.
    """
    match = request.resolver_match
    url_name = (match.url_name if match else None) or ""
    staff = getattr(request, "auth", None)
    command_name: str | None = None
    keeps_payload = False
    if url_name.startswith(_COMMAND_URL_PREFIX):
        command_name = url_name.removeprefix(_COMMAND_URL_PREFIX)
        keeps_payload = True
    elif url_name in OPERATIONS_FOR_A_COMMAND:
        command_name = OPERATIONS_FOR_A_COMMAND[url_name]
    if command_name is None or not isinstance(staff, StaffUser):
        return api.create_response(request, {"detail": exc.errors}, status=422)
    payload, idempotency_key = _rejected_request(request)
    outcome = record_rejected(
        command_name,
        # Of the body of an operation that stands for a command nothing is
        # copied but its idempotency key, whatever names it holds.
        payload if keeps_payload else {},
        idempotency_key,
        Actor.for_staff(staff),
        exc.errors,
    )
    return api.create_response(request, response_body(outcome), status=422)


class ProposalListParams(Schema):
    status: Literal["pending", "approved", "rejected"] | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class ProposedByOut(Schema):
    agent_id: UUID
    name: str


class ProposalOut(Schema):
    id: UUID
    command_name: str
    association_id: UUID | None
    payload: Any
    reason: Literal["suggest", "over_cap"]
    proposed_by: ProposedByOut
    status: Literal["pending", "approved", "rejected"]
    created_at: str
    # Whether this is a bill the invoice agent read that waits for a
    # person's blind check, by the one rule of `agents/checks.py`. Its
    # `payload` and `association_id` are then null, whatever is stored.
    withheld: bool


class ProposalPage(Schema):
    items: list[ProposalOut]
    next_cursor: str | None


@router.get("/proposals", auth=StaffSessionAuth(), response=ProposalPage)
def list_proposals(
    request: StaffRequest, params: Query[ProposalListParams]
) -> dict[str, Any]:
    """The company's proposals, newest first, one page at a time. One that
    waits for its blind check is listed with its details withheld."""
    proposals = Proposal.objects.select_related("proposed_by_agent")
    if params.status is not None:
        proposals = proposals.filter(status=params.status)
    page, next_cursor = page_newest_first(
        proposals, "created_at", params.cursor, params.limit
    )
    # One statement more for a page, whatever it holds.
    covered = checks.covered_ids(proposal.id for proposal in page)
    items = [
        {
            "id": proposal.id,
            "command_name": proposal.command_name,
            "association_id": None
            if proposal.id in covered
            else proposal.association_id,
            "payload": None if proposal.id in covered else proposal.payload,
            "reason": proposal.reason,
            "proposed_by": {
                "agent_id": proposal.proposed_by_agent_id,
                "name": proposal.proposed_by_agent.name,
            },
            "status": proposal.status,
            "created_at": iso_utc(proposal.created_at),
            "withheld": proposal.id in covered,
        }
        for proposal in page
    ]
    return {"items": items, "next_cursor": next_cursor}
