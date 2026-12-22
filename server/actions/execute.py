"""The one path every change to data takes.

`execute()` validates, checks references and permission, claims the
idempotency key, applies the agent's autonomy level and spend cap, runs the
handler, and writes exactly one audit entry. The numbered comments are the
steps of docs/specs/m0-2-actions-audit.md.
"""

import hashlib
import json
import logging
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from django.db import IntegrityError, connection, models, transaction
from django.db.models import Value
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ValidationError

from accounts.models import StaffUser
from actions.actor import Actor, CommandContext
from actions.models import Agent, AutonomySetting, CommandResult, Proposal, SpendCap
from actions.registry import (
    CONTROL_COMMANDS,
    Command,
    CommandDenied,
    CommandError,
    error_text,
    get_command,
    payload_error_detail,
    references_exist,
    request_error_detail,
)
from audit.models import AuditEntry
from tenancy.context import set_company

logger = logging.getLogger(__name__)

# The outcomes that took effect. Their result is stored against the key and
# replayed; every other outcome frees the key so the call can be retried.
SUCCESS_OUTCOMES = frozenset({"executed", "proposed", "held_over_cap"})

# The one character PostgreSQL holds in no text and no JSON, and the
# character the audit entry of a refused call shows in its place.
NUL = "\x00"
NUL_SHOWN = "\N{SYMBOL FOR NULL}"


@dataclass(frozen=True)
class CommandOutcome:
    """How a call ended. `result` is always the JSON-ready dict, on a fresh
    call and on a replay alike."""

    outcome: str
    result: dict[str, Any] | None
    audit_id: UUID | None
    error_code: str | None
    detail: str | None
    replayed: bool


@dataclass
class _Call:
    """One call on its way through the steps: what the audit entry will say."""

    command: type[Command]
    actor: Actor
    # None only for a request refused before a usable key was read.
    idempotency_key: str | None
    request_id: UUID
    # The raw payload until step 2 passes, the validated one after.
    payload_json: Any
    association_id: UUID | None = None
    proposal_id: UUID | None = None
    # Set when this call inserted the command_result row in step 6.
    claim_id: UUID | None = None


def execute(
    name: str, payload: Any, idempotency_key: str, actor: Actor
) -> CommandOutcome:
    """Run the command `name` for `actor`. Must be called inside a transaction.

    `payload` is a dict, validated here, or an instance of the command's
    `Payload`, taken as valid. An exception raised here, outside the handler,
    propagates: the caller's transaction rolls back and nothing is recorded.
    """
    if not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key) <= 200:
        raise ValueError("idempotency_key must be a string of 1 to 200 characters")
    if NUL in idempotency_key:
        raise ValueError("idempotency_key must not hold a NUL character")
    command = get_command(name)
    if not connection.in_atomic_block:
        raise RuntimeError("execute() must be called inside a transaction")
    call = _Call(
        command=command,
        actor=actor,
        idempotency_key=idempotency_key,
        request_id=uuid4(),
        payload_json=_json_safe(payload),
    )

    # 1. Fence the transaction to the actor's company.
    set_company(actor.company_id)

    # 2. Validate the payload.
    if isinstance(payload, command.Payload):
        valid = payload
    else:
        try:
            valid = command.Payload.model_validate(payload)
        except ValidationError as exc:
            return _conclude(
                call,
                "rejected_invalid",
                error_code="validation_error",
                detail=payload_error_detail(exc.errors()),
            )
    payload_json = valid.model_dump(mode="json")
    # A text the database cannot take is refused here, for every command,
    # whatever its own payload checks. The entry keeps the cleaned payload.
    nuls = [{"loc": loc, "type": "nul_character"} for loc in _nul_places(payload_json)]
    if nuls:
        return _conclude(
            call,
            "rejected_invalid",
            error_code="validation_error",
            detail=payload_error_detail(nuls),
        )
    call.payload_json = payload_json
    digest = payload_sha256(call.payload_json)

    # 3. Replay check: a stored result for this key is returned as it is.
    stored = _stored_result(actor.company_id, idempotency_key)
    if stored is not None:
        return _replay_or_mismatch(call, stored, digest)

    # 4. Every row the payload names must exist in the actor's company.
    if not references_exist(command, valid):
        return _conclude(call, "rejected_invalid", error_code="not_found")
    call.association_id = command.association_of(valid)
    call.proposal_id = command.proposal_of(valid)

    # 5. Permission.
    if not _permitted(command, actor):
        return _conclude(call, "denied_permission", error_code="forbidden")

    # 6. Claim the key. Losing the race means another transaction claimed it
    # first and has since committed its result, which is now visible.
    call.claim_id = _claim_key(call, digest)
    if call.claim_id is None:
        stored = _stored_result(actor.company_id, idempotency_key)
        if stored is None:
            raise RuntimeError("idempotency key was claimed but no result is visible")
        return _replay_or_mismatch(call, stored, digest)

    if actor.type == "agent":
        # 7. Autonomy level.
        level = autonomy_level(call.association_id, command.name)
        # A command an agent may only propose: a stored `auto` is read as
        # `suggest`, so a row written before the rule existed, or around
        # set_autonomy_level, cannot carry it out either.
        if level == "auto" and not command.agent_may_execute:
            level = "suggest"
        if level == "off":
            return _conclude(call, "blocked_off", error_code="blocked_off")
        if level == "suggest":
            return _propose(call, reason="suggest", outcome="proposed")
        # 8. Spend cap. Fails closed: no cap row is a cap of zero.
        if command.moves_money and command.amount_cents(valid) > spend_cap_cents(
            call.association_id, command.name
        ):
            return _propose(call, reason="over_cap", outcome="held_over_cap")

    # 9. Run the handler in a nested block, so its rows go if it fails while
    # the audit entry written afterwards stays.
    ctx = CommandContext(
        actor=actor, company_id=actor.company_id, request_id=call.request_id
    )
    try:
        with transaction.atomic():
            result = command.handle(valid, ctx)
    except CommandError as exc:
        return _conclude(
            call, "rejected_invalid", error_code=exc.code, detail=exc.detail
        )
    except CommandDenied:
        return _conclude(call, "denied_permission", error_code="forbidden")
    except IntegrityError as exc:
        if isinstance(exc.__cause__, UniqueViolation):
            return _conclude(call, "rejected_invalid", error_code="duplicate")
        logger.exception("command %s failed", command.name)
        return _failed(call, exc)
    except Exception as exc:
        # Anything the handler did not expect. The caller is told only that
        # it failed; the traceback goes to the log.
        logger.exception("command %s failed", command.name)
        return _failed(call, exc)
    return _conclude(call, "executed", result=result.model_dump(mode="json"))


def record_rejected(
    name: str,
    payload: Any,
    idempotency_key: str | None,
    actor: Actor,
    errors: Iterable[Mapping[str, Any]],
) -> CommandOutcome:
    """Audit a command request that was refused before `execute()` could run.

    The API calls this when Ninja rejects a request body, so that a call with
    a bad payload leaves the same trace over HTTP as it does in process.
    """
    command = get_command(name)
    set_company(actor.company_id)
    call = _Call(
        command=command,
        actor=actor,
        idempotency_key=idempotency_key,
        request_id=uuid4(),
        payload_json=_json_safe(payload),
    )
    return _conclude(
        call,
        "rejected_invalid",
        error_code="validation_error",
        detail=request_error_detail(errors),
    )


def payload_sha256(payload_json: Any) -> str:
    """SHA-256 of the validated payload as JSON with sorted keys and compact
    separators. Two calls are the same call only if this matches."""
    canonical = json.dumps(payload_json, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def autonomy_level(association_id: UUID | None, command_name: str) -> str:
    """The level for a command: the association's row, else the company's
    row, else `suggest`."""
    level = _scoped_value(AutonomySetting, "level", association_id, command_name)
    return "suggest" if level is None else str(level)


def spend_cap_cents(association_id: UUID | None, command_name: str) -> int:
    """The cap for a command: the association's row, else the company's row,
    else zero."""
    cap = _scoped_value(SpendCap, "cap_cents", association_id, command_name)
    return 0 if cap is None else int(cap)


def _scoped_value(
    model: type[models.Model],
    field: str,
    association_id: UUID | None,
    command_name: str,
) -> Any:
    rows = model._default_manager.filter(command_name=command_name)
    if association_id is not None:
        for (value,) in rows.filter(association_id=association_id).values_list(field):
            return value
    for (value,) in rows.filter(association_id__isnull=True).values_list(field):
        return value
    return None


def _json_safe(payload: Any) -> Any:
    """The payload as plain JSON data the audit log can hold, whatever the
    caller handed over: each NUL character is written as `NUL_SHOWN`."""
    if isinstance(payload, BaseModel):
        return _nul_shown(payload.model_dump(mode="json"))
    return _nul_shown(json.loads(json.dumps(payload, default=str)))


def _nul_shown(value: Any) -> Any:
    """JSON data with each NUL character, in a key or a text, made visible."""
    if isinstance(value, str):
        return value.replace(NUL, NUL_SHOWN)
    if isinstance(value, list):
        return [_nul_shown(item) for item in value]
    if isinstance(value, dict):
        return {_nul_shown(key): _nul_shown(item) for key, item in value.items()}
    return value


def _nul_places(
    value: Any, place: tuple[str | int, ...] = ()
) -> Iterator[tuple[str | int, ...]]:
    """Where JSON data holds a NUL character, in a key or a text."""
    if isinstance(value, str):
        if NUL in value:
            yield place
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _nul_places(item, (*place, index))
    elif isinstance(value, dict):
        for key, item in value.items():
            if NUL in key:
                yield (*place, key)
            yield from _nul_places(item, (*place, key))


def _stored_result(company_id: UUID, idempotency_key: str) -> CommandResult | None:
    return CommandResult.objects.filter(
        company_id=company_id, idempotency_key=idempotency_key
    ).first()


def _replay_or_mismatch(
    call: _Call, stored: CommandResult, digest: str
) -> CommandOutcome:
    """Step 3's rule: the same call gets the stored result and nothing else
    happens; any other call under the same key is refused."""
    same_call = (
        stored.command_name == call.command.name
        and stored.payload_sha256 == digest
        and stored.actor_type == call.actor.type
        and stored.actor_id == call.actor.id
    )
    if not same_call:
        return _conclude(call, "rejected_invalid", error_code="key_reuse_mismatch")
    if stored.outcome is None:
        raise RuntimeError("stored command result has no outcome")
    return CommandOutcome(
        outcome=stored.outcome,
        result=stored.result,
        audit_id=stored.audit_id,
        error_code=None,
        detail=None,
        replayed=True,
    )


def _permitted(command: type[Command], actor: Actor) -> bool:
    if actor.type == "system":
        return True
    if actor.id is None:
        return False
    if actor.type == "agent":
        if command.name in CONTROL_COMMANDS:
            return False
        return Agent.objects.filter(pk=actor.id, is_active=True).exists()
    role = (
        StaffUser.objects.filter(pk=actor.id, is_active=True)
        .values_list("role", flat=True)
        .first()
    )
    return role is not None and role in command.permission_roles


def _claim_key(call: _Call, digest: str) -> UUID | None:
    """Insert the command_result row for this key. Returns its id, or None
    when a row for the key already exists.

    If another transaction holds an uncommitted row for the key, this waits
    for it: it inserts nothing if that row is committed, and inserts if it is
    deleted or rolled back.
    """
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO command_result (company_id, idempotency_key, "
            "command_name, payload_sha256, actor_type, actor_id) "
            "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING id",
            [
                call.actor.company_id,
                call.idempotency_key,
                call.command.name,
                digest,
                call.actor.type,
                call.actor.id,
            ],
        )
        row = cursor.fetchone()
    if row is None:
        return None
    claim_id: UUID = row[0]
    return claim_id


def _propose(call: _Call, reason: str, outcome: str) -> CommandOutcome:
    """Hold the call as a proposal for staff to approve or reject."""
    agent_id = call.actor.id
    if agent_id is None:
        raise RuntimeError("only an agent's call can become a proposal")
    proposal = Proposal.objects.create(
        company_id=call.actor.company_id,
        association_id=call.association_id,
        command_name=call.command.name,
        payload=call.payload_json,
        proposed_by_agent_id=agent_id,
        reason=reason,
    )
    call.proposal_id = proposal.id
    return _conclude(call, outcome, result={"proposal_id": str(proposal.id)})


def _failed(call: _Call, exc: Exception) -> CommandOutcome:
    """End the call as `failed`. The response says only `internal error`;
    the audit entry keeps the exception's class name and nothing more."""
    return _conclude(
        call, "failed", error_code="internal_error", error_detail=type(exc).__name__
    )


def _conclude(
    call: _Call,
    outcome: str,
    *,
    result: dict[str, Any] | None = None,
    error_code: str | None = None,
    detail: str | None = None,
    error_detail: str | None = None,
) -> CommandOutcome:
    """Steps 10 and 11: write the one audit entry, then settle the key."""
    if error_code is not None and detail is None:
        detail = error_text(error_code)
    if detail is not None:
        # A field's name the caller made up stands in the detail.
        detail = _nul_shown(detail)

    # 10. One audit entry, in the outer transaction.
    entry = AuditEntry.objects.create(
        company_id=call.actor.company_id,
        association_id=call.association_id,
        actor_type=call.actor.type,
        actor_id=call.actor.id,
        command_name=call.command.name,
        # A bare None would be stored as SQL NULL, which the column refuses.
        payload=(
            Value(None, models.JSONField())
            if call.payload_json is None
            else call.payload_json
        ),
        outcome=outcome,
        proposal_id=call.proposal_id,
        idempotency_key=call.idempotency_key,
        request_id=call.request_id,
        error_code=error_code,
        # The same string the caller gets, except for an internal error.
        error_detail=error_detail if error_detail is not None else detail,
    )

    # 11. Keep the result against the key, or free the key for a retry.
    if call.claim_id is not None:
        claim = CommandResult.objects.filter(pk=call.claim_id)
        if outcome in SUCCESS_OUTCOMES:
            claim.update(outcome=outcome, result=result, audit_id=entry.id)
        else:
            claim.delete()

    return CommandOutcome(
        outcome=outcome,
        result=result,
        audit_id=entry.id,
        error_code=error_code,
        detail=detail,
        replayed=False,
    )
