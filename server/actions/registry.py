"""The command registry, and what every command is built from.

One class per command lives in actions/commands/<name>.py and registers
itself here. `actions.execute` looks commands up by name; nothing else runs
them.
"""

import datetime
import re
from collections.abc import Iterable, Mapping
from typing import Annotated, Any, ClassVar
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import models
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext

# Role sets used in the commands' `permission_roles`.
ADMIN = frozenset({"admin"})
ADMIN_MANAGER = frozenset({"admin", "manager"})
ADMIN_MANAGER_ACCOUNTANT = frozenset({"admin", "manager", "accountant"})

# Commands an agent can never call, at any autonomy level: they set the
# agents' own limits or decide the agents' own proposals, the four after
# them are how the system, and nothing else, records what an agent did, the
# one after those takes a photograph's bytes beside its call, which a
# proposal cannot hold, the two after it are how the system records what
# the agent that reads the photographs read and which closings its runner
# proposed, the one after those is how it records what the agent that drafts
# replies to owners' emails made of an email, the six after that are how the
# system asks a question and then a person for a signed-in owner of the
# portal, records what the assistant read, sends an invoice for a signed-in
# vendor, sends an architectural request for a signed-in owner, and records
# what the agent that reads such a request found in the documents, the two
# after those are how a person asks for an association's documents to be
# read, which can cost money, and how the system records what was read in
# them, and the last three are how a person checks what the invoice agent
# read, rules on that check and reports a mistake in its bill: no agent has a
# word in its own record, not even as a proposal.
CONTROL_COMMANDS = frozenset(
    {
        "set_autonomy_level",
        "set_spend_cap",
        "create_agent",
        "approve_proposal",
        "reject_proposal",
        "log_invoice_coding",
        "log_questionnaire_draft",
        "log_board_report_draft",
        "log_close_preparation",
        "add_inspection_photograph",
        "log_photograph_reading",
        "log_closing_proposal",
        "log_owner_reply_draft",
        "ask_owner_question",
        "ask_for_a_person",
        "log_assistant_reading",
        "submit_vendor_invoice",
        "submit_architectural_request",
        "log_architectural_reading",
        "request_sheet_reading",
        "log_sheet_reading",
        "check_invoice_coding",
        "settle_invoice_check",
        "report_invoice_mistake",
    }
)


class UnknownCommand(Exception):
    """No command is registered under this name."""


class CommandError(Exception):
    """Raised by a handler to end the call as `rejected_invalid / <code>`."""

    def __init__(self, code: str, detail: str | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail if detail is not None else error_text(code)


class CommandDenied(Exception):
    """Raised by a handler to end the call as `denied_permission / forbidden`."""


class Command:
    """The base of every command. Subclasses set the attributes and override
    the hooks they need; the hooks are static, so a command is never
    instantiated."""

    name: ClassVar[str]
    # Pydantic models whose class names are unique across the project, so each
    # operation gets its own typed body in the exported schema.
    Payload: ClassVar[type[BaseModel]]
    Result: ClassVar[type[BaseModel]]
    # The staff roles allowed to call it.
    permission_roles: ClassVar[frozenset[str]]
    # Whether the spend cap applies. No M0 command moves money.
    moves_money: ClassVar[bool] = False
    # Whether an agent may carry the command out at the level `auto`. False
    # for a command that can take cash out with no cash check and no spend
    # cap, and for one that only a person may decide, such as adopting a
    # budget: an agent can propose it and nothing more, whatever level is
    # set.
    agent_may_execute: ClassVar[bool] = True

    @staticmethod
    def amount_cents(payload: Any) -> int:
        """The amount the call would move, compared with the spend cap."""
        return 0

    @staticmethod
    def references(payload: Any) -> list[tuple[type[models.Model], UUID]]:
        """Every (Model, id) the payload names. Each must exist in the
        actor's company, or the call ends `not_found`."""
        return []

    @staticmethod
    def association_of(payload: Any) -> UUID | None:
        """The association the call concerns, or None for the whole company.
        Called only after the references are known to exist."""
        return None

    @staticmethod
    def proposal_of(payload: Any) -> UUID | None:
        """The proposal the call decides, for the audit entry. None for every
        command but approval and rejection."""
        return None

    @staticmethod
    def handle(payload: Any, ctx: CommandContext) -> BaseModel:
        """Do the work and return a `Result`."""
        raise NotImplementedError


_REGISTRY: dict[str, type[Command]] = {}


def register[C: type[Command]](command: C) -> C:
    """Class decorator: add a command to the registry under its name."""
    if command.name in _REGISTRY:
        raise RuntimeError(f"command {command.name!r} is registered twice")
    _REGISTRY[command.name] = command
    return command


def get_command(name: str) -> type[Command]:
    """The command registered as `name`. Raises UnknownCommand."""
    try:
        return _REGISTRY[name]
    except KeyError:
        raise UnknownCommand(name) from None


def registered_commands() -> dict[str, type[Command]]:
    """Every registered command by name, in name order."""
    return dict(sorted(_REGISTRY.items()))


def references_exist(command: type[Command], payload: Any) -> bool:
    """Whether every row the payload names is visible to the set company.

    The lookup goes through the fence, so a row of another company and a row
    that does not exist give the same answer.
    """
    return all(
        model._default_manager.filter(pk=reference).exists()
        for model, reference in command.references(payload)
    )


# --- Error text -----------------------------------------------------------


def error_text(code: str) -> str:
    """The `detail` that goes with an error code, when the code has no
    details of its own to report."""
    if code == "not_found":
        return "not found"
    if code == "internal_error":
        return "internal error"
    return code


def _validation_detail(errors: Iterable[tuple[tuple[Any, ...], str]]) -> str:
    """`<loc joined by dots>: <type>` per error, joined by `; `. No input
    values, so nothing a caller sent is echoed back or stored."""
    return "; ".join(
        f"{'.'.join(str(part) for part in loc)}: {kind}" for loc, kind in errors
    )


def payload_error_detail(errors: Iterable[Mapping[str, Any]]) -> str:
    """Error text for a payload validated in process: every `loc` starts
    with `payload`, as it does when the payload arrives over HTTP."""
    return _validation_detail(
        (("payload", *error["loc"]), error["type"]) for error in errors
    )


def request_error_detail(errors: Iterable[Mapping[str, Any]]) -> str:
    """Error text for a request body Ninja rejected: every leading `body`
    segment is dropped, so a missing key reads `idempotency_key: missing`."""
    pairs = []
    for error in errors:
        loc = list(error["loc"])
        while loc and loc[0] == "body":
            del loc[0]
        # Nothing left means the body itself was the wrong shape.
        pairs.append((tuple(loc) or ("body",), error["type"]))
    return _validation_detail(pairs)


# --- Payload building blocks ----------------------------------------------


class CommandPayload(BaseModel):
    """The base of every payload: unknown fields are refused and strings are
    stripped of surrounding whitespace before they are validated."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _valid_email(value: str) -> str:
    try:
        validate_email(value)
    except DjangoValidationError:
        raise PydanticCustomError("email_invalid", "is not an email address") from None
    return value.lower()


_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _iso_date(value: object) -> object:
    """Accept a date, or a string written as YYYY-MM-DD, and nothing else:
    not a timestamp, not a number of seconds."""
    if isinstance(value, datetime.date) and not isinstance(value, datetime.datetime):
        return value
    if isinstance(value, str) and _ISO_DATE.fullmatch(value.strip()):
        return value.strip()
    raise PydanticCustomError("date_format", "must be a date written as YYYY-MM-DD")


# Required text is 1 to 200 characters after stripping.
Text = Annotated[str, Field(min_length=1, max_length=200)]
# Checked with Django's validator and lowercased, so it is stored lowercase.
Email = Annotated[Text, AfterValidator(_valid_email)]
IsoDate = Annotated[datetime.date, BeforeValidator(_iso_date)]
# Money is integer cents: no strings, no floats, no booleans.
Cents = Annotated[int, Field(strict=True, ge=0, le=10**12)]


def unique_ids(value: list[UUID]) -> list[UUID]:
    """Field validator: a list of ids must not repeat one."""
    if len(set(value)) != len(value):
        raise PydanticCustomError("repeated_id", "must not repeat an id")
    return value
