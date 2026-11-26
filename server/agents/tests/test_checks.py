"""The checks on a model's answer that need no database."""

from typing import Any
from uuid import UUID

import pytest

from agents.invoice import (
    EXPENSE_ACCOUNTS,
    CheckedCoding,
    NeedsPerson,
    check_answer,
    check_reply,
)
from agents.model import (
    CURRENT_PROMPT,
    AssociationEntry,
    EmailText,
    InvoiceAnswer,
    ModelReply,
    ModelRequest,
    NoAnswer,
    VendorEntry,
)
from tenancy.models import VENDOR_TRADES

ASSOCIATION = UUID("01960000-0000-7000-8000-0000000000a1")
OTHER_ASSOCIATION = UUID("01960000-0000-7000-8000-0000000000a2")
VENDOR = UUID("01960000-0000-7000-8000-0000000000c1")
NOT_SENT = "01960000-0000-7000-8000-0000000000ff"

REQUEST = ModelRequest(
    prompt=CURRENT_PROMPT,
    accounts=EXPENSE_ACCOUNTS,
    associations=(
        AssociationEntry(ASSOCIATION, "Abbott Townhomes", "townhome", "TX"),
        AssociationEntry(OTHER_ASSOCIATION, "Baker Condominiums", "condo", "FL"),
    ),
    vendors=(
        VendorEntry(VENDOR, "Greenway Lawn Care", "landscaping", "gw@example.com"),
    ),
    email=EmailText("gw@example.com", "Invoice 1", "2025-03-10", "Bill to: x"),
    purpose={"email": "test"},
)


def coded(**fields: Any) -> InvoiceAnswer:
    answer: dict[str, Any] = {
        "outcome": "coded",
        "reason": None,
        "association_id": str(ASSOCIATION),
        "vendor_id": str(VENDOR),
        "invoice_number": "GW-1001",
        "invoice_date": "2025-03-10",
        "amount_cents": 125_000,
        "account_role": "expense_landscaping",
        "description": "Mowing of the common areas",
    }
    answer.update(fields)
    return InvoiceAnswer.model_construct(**answer)


def person(reason: object) -> InvoiceAnswer:
    return coded(
        outcome="needs_person",
        reason=reason,
        association_id=None,
        vendor_id=None,
        invoice_number=None,
        invoice_date=None,
        amount_cents=None,
        account_role=None,
        description=None,
    )


def test_the_twelve_expense_accounts_are_the_vendor_trades() -> None:
    """The accounts sent to the model are the twelve of the vendor trades,
    in the chart's order, with the chart's names; bank fees is not one."""
    assert [entry.role for entry in EXPENSE_ACCOUNTS] == [
        "expense_landscaping",
        "expense_pool",
        "expense_janitorial",
        "expense_pest_control",
        "expense_plumbing",
        "expense_electrical",
        "expense_hvac",
        "expense_general_handyman",
        "expense_tree_service",
        "expense_roofing",
        "expense_painting",
        "expense_paving",
    ]
    assert {entry.role for entry in EXPENSE_ACCOUNTS} == {
        f"expense_{trade}" for trade in VENDOR_TRADES
    }
    names = {entry.role: entry.name for entry in EXPENSE_ACCOUNTS}
    assert names["expense_hvac"] == "Heating and cooling"
    assert names["expense_general_handyman"] == "General repairs"


def test_a_coded_answer_that_passes_keeps_its_seven_fields() -> None:
    """A coded answer backed by the lists comes out as the seven fields,
    with the ids as ids and the whitespace at the ends of its two texts
    removed, as a command's payload would remove it."""
    checked = check_answer(
        coded(invoice_number="  GW-1001 ", description=" Mowing of the common areas\n"),
        REQUEST,
    )
    assert checked == CheckedCoding(
        association_id=ASSOCIATION,
        vendor_id=VENDOR,
        invoice_number="GW-1001",
        invoice_date="2025-03-10",
        amount_cents=125_000,
        account_role="expense_landscaping",
        description="Mowing of the common areas",
    )


@pytest.mark.parametrize(
    ("fields", "rule"),
    [
        ({"association_id": NOT_SENT}, "association_id is not one of the associations"),
        ({"association_id": str(VENDOR)}, "association_id is not one of"),
        ({"association_id": str(ASSOCIATION).upper()}, "association_id is not one of"),
        ({"vendor_id": NOT_SENT}, "vendor_id is not one of the vendors"),
        ({"vendor_id": str(ASSOCIATION)}, "vendor_id is not one of the vendors"),
        (
            {"account_role": "expense_bank_fees"},
            "account_role is not one of the twelve",
        ),
        ({"account_role": "Roofing"}, "account_role is not one of the twelve"),
        ({"amount_cents": 0}, "amount_cents is not from 1 to"),
        ({"amount_cents": -5}, "amount_cents is not from 1 to"),
        ({"amount_cents": 10**12 + 1}, "amount_cents is not from 1 to"),
        ({"amount_cents": True}, "amount_cents is not from 1 to"),
        ({"amount_cents": "125000"}, "amount_cents is not from 1 to"),
        ({"invoice_date": "2025-02-30"}, "invoice_date is not a day of the calendar"),
        ({"invoice_date": "03/10/2025"}, "invoice_date is not a date written"),
        ({"invoice_date": "2025-3-10"}, "invoice_date is not a date written"),
        ({"invoice_number": "N" * 101}, "invoice_number is not 1 to 100"),
        ({"invoice_number": "   "}, "invoice_number is not 1 to 100"),
        ({"description": "d" * 201}, "description is not 1 to 200"),
        ({"description": ""}, "description is not 1 to 200"),
        ({"vendor_id": None}, "left out vendor_id"),
        ({"association_id": None, "description": None}, "left out association_id"),
        ({"outcome": "approved"}, "neither coded nor needs_person"),
    ],
)
def test_a_coded_answer_that_breaks_a_rule_is_invalid(
    fields: dict[str, object], rule: str
) -> None:
    """Each rule a coded answer can break gives an `invalid_answer` whose
    reason the system wrote: it names the rule and holds nothing of the
    answer."""
    checked = check_answer(coded(**fields), REQUEST)
    assert isinstance(checked, NeedsPerson)
    assert checked.disposition == "invalid_answer"
    assert rule in checked.reason
    assert 1 <= len(checked.reason) <= 500
    assert checked.reason.startswith("The model's answer was not usable: ")
    for value in fields.values():
        if isinstance(value, str) and len(value) > 20:
            assert value not in checked.reason


@pytest.mark.parametrize(
    "left_out",
    [
        "association_id",
        "vendor_id",
        "invoice_number",
        "invoice_date",
        "amount_cents",
        "account_role",
        "description",
    ],
)
def test_a_coded_answer_needs_each_of_its_seven_fields(left_out: str) -> None:
    """A coded answer with any one of the seven fields left out is an
    `invalid_answer` that names the field: none of them is made up, and a
    missing text is not taken for the word None."""
    checked = check_answer(coded(**{left_out: None}), REQUEST)
    assert checked == NeedsPerson(
        "invalid_answer",
        f"The model's answer was not usable: its coding left out {left_out}.",
    )


def test_the_edges_of_a_coded_answer_pass() -> None:
    """The largest amount, the smallest, a number of 100 characters and a
    description of 200 pass."""
    for fields in (
        {"amount_cents": 1},
        {"amount_cents": 10**12},
        {"invoice_number": "N" * 100},
        {"description": "d" * 200},
        {"invoice_date": "2024-02-29"},
    ):
        assert isinstance(check_answer(coded(**fields), REQUEST), CheckedCoding), fields


def test_a_decline_needs_a_reason_of_1_to_500_characters() -> None:
    """A `needs_person` answer with a reason is a decline, and the reason is
    the model's own. With no reason, an empty one or one of 501 characters
    it is an `invalid_answer` with a reason the system wrote."""
    declined = check_answer(person("  no association is named "), REQUEST)
    assert declined == NeedsPerson("declined", "no association is named")
    assert check_answer(person("r" * 500), REQUEST) == NeedsPerson(
        "declined", "r" * 500
    )
    for reason in (None, "", "   ", "r" * 501, 17):
        invalid = check_answer(person(reason), REQUEST)
        assert isinstance(invalid, NeedsPerson)
        assert invalid.disposition == "invalid_answer", reason
        assert "without a reason of 1 to 500 characters" in invalid.reason
        assert "rrrr" not in invalid.reason


@pytest.mark.parametrize(
    ("kind", "reason"),
    [
        ("refused", "The model refused to answer for this email."),
        ("truncated", "The model's reply was cut off before it was complete."),
        ("unparsed", "The model's reply could not be read as an answer."),
    ],
)
def test_a_reply_with_no_answer_is_handed_over(kind: NoAnswer, reason: str) -> None:
    """A refusal, a reply cut off for length and a reply that does not parse
    are not answers: each goes to a person under its own disposition."""
    reply = ModelReply(answer=None, no_answer=kind, model="m", prompt_version="v")
    assert check_reply(reply, REQUEST) == NeedsPerson(kind, reason)
