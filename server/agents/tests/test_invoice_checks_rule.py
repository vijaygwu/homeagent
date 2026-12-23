"""The rules of the invoice agent's track record that need no database: in
what a check differs, what a picked coding has come to, and what is stored
of a coding's payload (docs/specs/a1-agent-track-record.md, criteria 5, 7
and 10).
"""

import dataclasses
import datetime
import itertools
from typing import Any, get_args
from uuid import UUID

import pytest

from actions.execute import payload_sha256
from actions.registry import get_command
from agents import checks
from agents.checks import (
    BillValues,
    CheckField,
    CheckState,
    Verdict,
    differences,
    state_of,
)
from agents.models import CHECK_FIELDS, VERDICTS

ONE = UUID("01960000-0000-7000-8000-000000000001")
OTHER = UUID("01960000-0000-7000-8000-000000000002")

BILL = BillValues(
    association_id=ONE,
    vendor_id=ONE,
    invoice_number="Gw-17",
    invoice_date=datetime.date(2025, 3, 10),
    amount_cents=125_000,
    expense_account_id=ONE,
)
# One other value for each name a check may differ in but `not_a_bill`.
CHANGED: dict[str, dict[str, Any]] = {
    "association": {"association_id": OTHER},
    "vendor": {"vendor_id": OTHER},
    "invoice_number": {"invoice_number": "Gw-18"},
    "invoice_date": {"invoice_date": datetime.date(2025, 3, 11)},
    "amount": {"amount_cents": 125_001},
    "account": {"expense_account_id": OTHER},
}


def _with(*names: str) -> BillValues:
    changes: dict[str, Any] = {}
    for name in names:
        changes |= CHANGED[name]
    return dataclasses.replace(BILL, **changes)


def test_the_names_of_a_payload_are_the_names_the_database_holds() -> None:
    """protects=one list of the fields a check may differ in, and one of
    the verdicts, for a payload, an answer and the database;
    fails_when=the names of `CheckField` or `Verdict` of agents/checks.py
    are others than CHECK_FIELDS or VERDICTS of agents/models.py, or stand
    in another order, or are not those written out here;
    no_claim=the database's own checks are the tables' test's.
    """
    assert (
        get_args(CheckField)
        == tuple(CHECK_FIELDS)
        == (*CHANGED, "not_a_bill")
        == (
            "association",
            "vendor",
            "invoice_number",
            "invoice_date",
            "amount",
            "account",
            "not_a_bill",
        )
    )
    assert get_args(Verdict) == tuple(VERDICTS) == ("agent_right", "agent_wrong")


def test_a_check_differs_in_exactly_the_fields_that_differ() -> None:
    """protects=criterion 7: a check says in what the person's answer is
    not the agent's, exactly;
    fails_when=two equal bills differ, a bill that differs in one field
    gives another name or a second one, one that differs in three gives
    other than the three in their order, an answer that is no bill gives
    anything but `not_a_bill`, or either side can be the changed one with
    another outcome;
    no_claim=the values are made here; that a check compares with the
    payload its proposal stored is the commands' test's.
    """
    assert differences(BILL, _with()) == []
    for name in CHANGED:
        assert differences(_with(name), BILL) == [name]
        assert differences(BILL, _with(name)) == [name]
    for names in itertools.combinations(CHANGED, 3):
        assert differences(_with(*names), BILL) == list(names)
    assert differences(_with(*CHANGED), BILL) == list(CHANGED)
    assert differences(None, BILL) == ["not_a_bill"]


@pytest.mark.parametrize(
    ("typed", "differs"),
    [
        ("  Gw-17\t", []),
        ("Gw-17\n", []),
        ("GW-17", ["invoice_number"]),
        ("gw-17", ["invoice_number"]),
        ("Gw 17", ["invoice_number"]),
        ("Gw-017", ["invoice_number"]),
    ],
)
def test_a_number_is_compared_as_it_was_typed(typed: str, differs: list[str]) -> None:
    """protects=criterion 7: white space at the two ends of an invoice
    number is no difference, and everything else is;
    fails_when=a number with white space at its ends differs, on either
    side, or one in the letters of another case, with a space for a dash or
    with a nought more is the same;
    no_claim=six spellings of one number.
    """
    other = dataclasses.replace(BILL, invoice_number=typed)
    assert differences(other, BILL) == differences(BILL, other) == differs


def test_the_description_is_never_compared() -> None:
    """protects=criterion 7: two people word a bill differently, and that is
    no mistake of the agent's;
    fails_when=the values that are compared hold a description, or
    `proposed_values` reads another field of the payload than the six;
    no_claim=none beyond protects.
    """
    assert "description" not in {f.name for f in dataclasses.fields(BillValues)}
    payload = {
        "association_id": str(ONE),
        "vendor_id": str(ONE),
        "invoice_number": "Gw-17",
        "invoice_date": "2025-03-10",
        "amount_cents": 125_000,
        "expense_account_id": str(ONE),
    }
    assert (
        checks.proposed_values({**payload, "description": "Mowing"})
        == checks.proposed_values({**payload, "description": "Edging"})
        == BILL
    )


# --- The five states ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("facts", "state"),
    [
        ({"decided": True}, "skipped"),
        ({}, "to_check"),
        ({"checked": True, "differs": True}, "to_settle"),
        ({"checked": True, "differs": True, "verdict": "agent_wrong"}, "wrong"),
        ({"checked": True, "mistaken": True}, "wrong"),
        ({"checked": True}, "right"),
        ({"checked": True, "differs": True, "verdict": "agent_right"}, "right"),
        # Each pair of the table that can apply at once, the first standing.
        ({"decided": True, "mistaken": True}, "skipped"),
        ({"checked": True, "decided": True}, "right"),
        ({"checked": True, "differs": True, "mistaken": True}, "wrong"),
        ({"checked": True, "differs": True, "decided": True}, "to_settle"),
        (
            {
                "checked": True,
                "differs": True,
                "verdict": "agent_right",
                "mistaken": True,
                "decided": True,
            },
            "wrong",
        ),
    ],
)
def test_a_picked_coding_is_in_the_first_state_that_applies(
    facts: dict[str, Any], state: str
) -> None:
    """protects=criterion 10: what a picked coding came to, in the order of
    the spec's table;
    fails_when=any case below gives another state than the one beside it:
    a bill decided without its check is anything but `skipped`, a mistake
    reported later leaves a bill right, or a check that differs with no
    ruling counts;
    no_claim=the cases are written out here; that the readings hand the
    right facts in is their own tests'.
    """
    nothing: dict[str, Any] = {
        "decided": False,
        "checked": False,
        "differs": False,
        "verdict": None,
        "mistaken": False,
    }
    assert state_of(**{**nothing, **facts}) == state
    assert state in get_args(CheckState)


# --- What is stored of a coding's payload ---------------------------------------------

_LOGGED: dict[str, Any] = {
    "email_id": "01960000-0000-7000-8000-0000000000c1",
    "agent_id": "01960000-0000-7000-8000-0000000000a1",
    "model": "stand-in",
    "prompt_version": "stand-in",
    "input_tokens": 0,
    "output_tokens": 0,
    "cache_read_tokens": 0,
    "cache_write_tokens": 0,
}
_STOPPED: dict[str, Any] = {
    **_LOGGED,
    "outcome": "needs_person",
    "disposition": "declined",
    "proposal_id": None,
    "reason": "no association is named",
}
_PROPOSED: dict[str, Any] = {
    **_LOGGED,
    "outcome": "proposed",
    "disposition": "coded",
    "proposal_id": "01960000-0000-7000-8000-0000000000b1",
    "reason": None,
}


@pytest.mark.parametrize(
    ("payload", "digest"),
    [
        (_STOPPED, "4cc371d684c5c9b0d5612a59f6296d79a133174878cc1ff1e4a013d195488928"),
        (_PROPOSED, "19d4b23d1a87015d5ca3307c318e9428e4b8c2ed19aa35b1c5ba23a23d7e1abb"),
    ],
)
def test_a_coding_with_no_draw_has_the_hash_it_had(
    payload: dict[str, Any], digest: str
) -> None:
    """protects=criterion 5 and due day rule 3: a call of
    `log_invoice_coding` stored before the draw came is the same call when
    it is sent again;
    fails_when=the SHA-256 of what is stored of a payload with no `drawn`,
    or with a null one, is not the digest the code before this change gave
    for it, or a payload that says true or false is stored without it;
    no_claim=the two digests were worked out once by running commit 590a6d6
    on these two payloads.
    """
    model = get_command("log_invoice_coding").Payload

    def stored(**more: Any) -> dict[str, Any]:
        dumped: dict[str, Any] = model.model_validate({**payload, **more}).model_dump(
            mode="json"
        )
        return dumped

    assert payload_sha256(stored()) == digest
    assert payload_sha256(stored(drawn=None)) == digest
    for drawn in (True, False):
        assert stored(drawn=drawn)["drawn"] is drawn
        assert payload_sha256(stored(drawn=drawn)) != digest
