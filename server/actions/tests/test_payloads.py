"""The payload models and the rules every command's payload follows."""

import datetime
from typing import Any, get_args
from uuid import UUID

import pytest
from pydantic import BaseModel, ValidationError

from actions.commands.create_association import CreateAssociationPayload
from actions.commands.create_person import CreatePersonPayload
from actions.commands.create_vendor import CreateVendorPayload, Trade
from actions.commands.reject_proposal import RejectProposalPayload
from actions.commands.set_autonomy_level import AutonomyLevel, SetAutonomyLevelPayload
from actions.commands.set_board_seat import SetBoardSeatPayload
from actions.commands.set_ownership import SetOwnershipPayload
from actions.commands.set_residency import SetResidencyPayload
from actions.commands.set_spend_cap import SetSpendCapPayload
from actions.commands.test_spend import TestSpendPayload
from actions.commands.update_vendor import UpdateVendorPayload
from actions.models import AUTONOMY_LEVELS
from actions.registry import CONTROL_COMMANDS, registered_commands
from tenancy.models import ASSOCIATION_KINDS, BOARD_TITLES, VENDOR_TRADES

ID_A = "01960000-0000-7000-8000-0000000000a1"
ID_B = "01960000-0000-7000-8000-0000000000a2"


def errors_of(model: type[BaseModel], payload: dict[str, Any]) -> list[str]:
    """`field: type` for each error the payload raises; [] if it is valid."""
    try:
        model.model_validate(payload)
    except ValidationError as exc:
        return [
            f"{'.'.join(str(part) for part in error['loc'])}: {error['type']}"
            for error in exc.errors()
        ]
    return []


def test_every_payload_forbids_unknown_fields_and_strips_strings() -> None:
    """Every registered payload refuses unknown fields and strips strings."""
    for name, command in registered_commands().items():
        config = command.Payload.model_config
        assert config.get("extra") == "forbid", name
        assert config.get("str_strip_whitespace") is True, name
    vendor = {"name": "Green Lawn Co", "trade": "landscaping"}
    assert errors_of(CreateVendorPayload, {**vendor, "surprise": 1}) == [
        "surprise: extra_forbidden"
    ]


def test_payload_and_result_class_names_are_unique() -> None:
    """Each command has its own Payload and Result class name, so each
    operation gets its own typed body in the exported schema."""
    commands = registered_commands().values()
    names = [c.Payload.__name__ for c in commands] + [
        c.Result.__name__ for c in commands
    ]
    assert len(set(names)) == len(names)
    assert all(c.Payload.__name__.endswith("Payload") for c in commands)
    assert all(c.Result.__name__.endswith("Result") for c in commands)


def test_strings_are_stripped_before_validation() -> None:
    """Surrounding whitespace is removed, and what is left is what is checked."""
    payload = CreateVendorPayload.model_validate(
        {"name": "  Green Lawn Co \n", "trade": "landscaping"}
    )
    assert payload.name == "Green Lawn Co"
    assert errors_of(CreateVendorPayload, {"name": "   ", "trade": "pool"}) == [
        "name: string_too_short"
    ]


@pytest.mark.parametrize(
    ("length", "expected"),
    [
        (0, ["name: string_too_short"]),
        (1, []),
        (200, []),
        (201, ["name: string_too_long"]),
    ],
)
def test_required_text_is_1_to_200_characters(length: int, expected: list[str]) -> None:
    """Required text accepts 1 to 200 characters and nothing outside that."""
    payload = {"name": "n" * length, "trade": "pool"}
    assert errors_of(CreateVendorPayload, payload) == expected


def test_required_text_must_be_present() -> None:
    """A required field that is omitted or null is an error."""
    assert errors_of(CreateVendorPayload, {"trade": "pool"}) == ["name: missing"]
    assert errors_of(CreateVendorPayload, {"name": None, "trade": "pool"}) == [
        "name: string_type"
    ]


def test_optional_fields_may_be_omitted_or_null() -> None:
    """Omitted and null both mean absent."""
    omitted = CreatePersonPayload.model_validate({"full_name": "Pat Example"})
    null = CreatePersonPayload.model_validate(
        {"full_name": "Pat Example", "email": None, "phone": None}
    )
    assert omitted == null
    assert (omitted.email, omitted.phone) == (None, None)


def test_email_is_checked_and_lowercased() -> None:
    """An email passes Django's validator and is stored lowercase."""
    payload = CreatePersonPayload.model_validate(
        {"full_name": "Pat Example", "email": " Pat@Example.COM "}
    )
    assert payload.email == "pat@example.com"
    for bad in ("not-an-email", "pat@", "@example.com", "pat example@example.com"):
        assert errors_of(CreatePersonPayload, {"full_name": "Pat", "email": bad}) == [
            "email: email_invalid"
        ], bad


@pytest.mark.parametrize(
    ("state", "valid"),
    [
        ("TX", True),
        ("FL", True),
        ("tx", False),
        ("TEX", False),
        ("T", False),
        ("T1", False),
    ],
)
def test_state_is_two_uppercase_letters(state: str, valid: bool) -> None:
    """`state` is exactly two uppercase letters."""
    payload = {"name": "Alder Commons", "kind": "hoa", "state": state}
    assert (errors_of(CreateAssociationPayload, payload) == []) is valid


def test_fiscal_year_start_month_defaults_to_1_and_is_1_to_12() -> None:
    """The month defaults to January and must be an integer from 1 to 12."""
    base = {"name": "Alder Commons", "kind": "hoa", "state": "TX"}
    assert CreateAssociationPayload.model_validate(base).fiscal_year_start_month == 1
    for month in (1, 12):
        assert (
            errors_of(
                CreateAssociationPayload, {**base, "fiscal_year_start_month": month}
            )
            == []
        )
    bad_months: list[Any] = [0, 13, "7", 7.0, True]
    for bad in bad_months:
        assert errors_of(
            CreateAssociationPayload, {**base, "fiscal_year_start_month": bad}
        ), bad
    assert errors_of(CreateAssociationPayload, {**base, "kind": "coop"}) == [
        "kind: literal_error"
    ]


def test_dates_are_yyyy_mm_dd() -> None:
    """A date is a YYYY-MM-DD string, or a date object in process; not a
    timestamp, not a number, and not a day that does not exist."""
    base = {"unit_id": ID_A, "person_ids": [ID_B]}
    parsed = SetOwnershipPayload.model_validate({**base, "start_date": "2025-03-01"})
    assert parsed.start_date == datetime.date(2025, 3, 1)
    in_process = SetOwnershipPayload.model_validate(
        {**base, "start_date": datetime.date(2025, 3, 1)}
    )
    assert in_process == parsed
    assert parsed.model_dump(mode="json")["start_date"] == "2025-03-01"

    for bad in ("2025-03-01T00:00:00", "03/01/2025", "2025-3-1", 1740787200, None):
        assert errors_of(SetOwnershipPayload, {**base, "start_date": bad}), bad
    assert errors_of(SetOwnershipPayload, {**base, "start_date": "2025-02-30"}) == [
        "start_date: date_from_datetime_parsing"
    ]
    assert errors_of(
        SetOwnershipPayload,
        {**base, "start_date": datetime.datetime(2025, 3, 1, tzinfo=datetime.UTC)},
    ) == ["start_date: date_format"]


@pytest.mark.parametrize(
    ("cents", "valid"),
    [
        (0, True),
        (10_000, True),
        (10**12, True),
        (-1, False),
        (10**12 + 1, False),
        (1.5, False),
        (100.0, False),
        ("100", False),
        (True, False),
        (None, False),
    ],
)
def test_cents_are_integers_from_0_to_10_to_the_12(cents: Any, valid: bool) -> None:
    """Money is integer cents from 0 to 10^12: no strings, floats or booleans."""
    spend = {"association_id": ID_A, "amount_cents": cents}
    assert (errors_of(TestSpendPayload, spend) == []) is valid
    cap = {"command_name": "test_spend", "cap_cents": cents}
    assert (errors_of(SetSpendCapPayload, cap) == []) is valid


def test_person_ids_bounds_and_no_repeats() -> None:
    """Ownership takes 1 to 4 persons, residency 0 to 8, and neither a
    repeated id."""
    ids = [f"01960000-0000-7000-8000-00000000000{n}" for n in range(9)]
    base = {"unit_id": ID_A, "start_date": "2025-01-01"}

    def owners(person_ids: list[str]) -> list[str]:
        return errors_of(SetOwnershipPayload, {**base, "person_ids": person_ids})

    def residents(person_ids: list[str]) -> list[str]:
        return errors_of(SetResidencyPayload, {**base, "person_ids": person_ids})

    assert owners([]) == ["person_ids: too_short"]
    assert owners(ids[:1]) == [] and owners(ids[:4]) == []
    assert owners(ids[:5]) == ["person_ids: too_long"]
    assert owners([ids[0], ids[1], ids[0]]) == ["person_ids: repeated_id"]

    assert residents([]) == [] and residents(ids[:8]) == []
    assert residents(ids[:9]) == ["person_ids: too_long"]
    assert residents([ids[0], ids[0]]) == ["person_ids: repeated_id"]
    assert errors_of(SetOwnershipPayload, base) == ["person_ids: missing"]
    assert errors_of(SetResidencyPayload, base) == ["person_ids: missing"]


def test_end_date_must_be_after_start_date() -> None:
    """A board seat's end date, when given, is after its start date."""
    base = {
        "association_id": ID_A,
        "person_id": ID_B,
        "title": "treasurer",
        "start_date": "2025-01-01",
    }
    assert errors_of(SetBoardSeatPayload, base) == []
    assert errors_of(SetBoardSeatPayload, {**base, "end_date": None}) == []
    assert errors_of(SetBoardSeatPayload, {**base, "end_date": "2025-01-02"}) == []
    for end in ("2025-01-01", "2024-12-31"):
        assert errors_of(SetBoardSeatPayload, {**base, "end_date": end}) == [
            "end_date: end_not_after_start"
        ]
    assert errors_of(SetBoardSeatPayload, {**base, "title": "chair"}) == [
        "title: literal_error"
    ]


def test_update_vendor_needs_a_field_besides_the_id() -> None:
    """update_vendor with nothing to change is refused; `false` is a change."""
    assert errors_of(UpdateVendorPayload, {"vendor_id": ID_A}) == [": no_changes"]
    all_null = {"vendor_id": ID_A, "name": None, "email": None, "is_active": None}
    assert errors_of(UpdateVendorPayload, all_null) == [": no_changes"]
    assert errors_of(UpdateVendorPayload, {"vendor_id": ID_A, "is_active": False}) == []
    assert errors_of(UpdateVendorPayload, {"vendor_id": ID_A, "trade": "pool"}) == []
    assert errors_of(UpdateVendorPayload, {"vendor_id": ID_A, "is_active": "no"}) == [
        "is_active: bool_type"
    ]


def test_autonomy_level_refuses_unknown_and_control_commands() -> None:
    """A level can be set only for a registered command an agent may call."""
    assert (
        errors_of(
            SetAutonomyLevelPayload, {"command_name": "create_unit", "level": "auto"}
        )
        == []
    )
    assert errors_of(
        SetAutonomyLevelPayload, {"command_name": "no_such_command", "level": "auto"}
    ) == ["command_name: command_unknown"]
    for name in sorted(CONTROL_COMMANDS):
        assert errors_of(
            SetAutonomyLevelPayload, {"command_name": name, "level": "auto"}
        ) == ["command_name: command_is_control"], name
    assert errors_of(
        SetAutonomyLevelPayload, {"command_name": "create_unit", "level": "full"}
    ) == ["level: literal_error"]


def test_spend_cap_refuses_commands_that_move_no_money() -> None:
    """A cap can be set only on a registered, non-control command that moves
    money, which in M0 is test_spend alone."""

    def cap(command_name: str) -> list[str]:
        return errors_of(
            SetSpendCapPayload, {"command_name": command_name, "cap_cents": 100}
        )

    assert cap("test_spend") == []
    assert cap("create_unit") == ["command_name: command_moves_no_money"]
    assert cap("no_such_command") == ["command_name: command_unknown"]
    assert cap("set_spend_cap") == ["command_name: command_is_control"]
    money_movers = [n for n, c in registered_commands().items() if c.moves_money]
    assert money_movers == ["pay_vendor_bill", "test_spend", "transfer_between_funds"]


def test_reject_reason_is_optional_and_up_to_2000_characters() -> None:
    """`reason` may be omitted and holds up to 2,000 characters."""
    assert RejectProposalPayload.model_validate({"proposal_id": ID_A}).reason is None
    ok = {"proposal_id": ID_A, "reason": "r" * 2000}
    assert errors_of(RejectProposalPayload, ok) == []
    too_long = {"proposal_id": ID_A, "reason": "r" * 2001}
    assert errors_of(RejectProposalPayload, too_long) == ["reason: string_too_long"]


def test_ids_must_be_uuids() -> None:
    """An id that is not a UUID is a validation error, not a lookup."""
    assert errors_of(RejectProposalPayload, {"proposal_id": "42"}) == [
        "proposal_id: uuid_parsing"
    ]
    parsed = RejectProposalPayload.model_validate({"proposal_id": ID_A})
    assert parsed.proposal_id == UUID(ID_A)


def test_payload_choices_match_the_table_constraints() -> None:
    """The choices a payload accepts are the ones the database accepts."""
    assert list(get_args(Trade)) == VENDOR_TRADES
    assert list(get_args(AutonomyLevel)) == AUTONOMY_LEVELS
    kind = CreateAssociationPayload.model_fields["kind"].annotation
    assert list(get_args(kind)) == ASSOCIATION_KINDS
    title = SetBoardSeatPayload.model_fields["title"].annotation
    assert list(get_args(title)) == BOARD_TITLES
