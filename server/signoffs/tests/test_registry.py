"""The registry holds the four commands of who checked and what was sent
(R1-9)."""

import os
import subprocess
import sys
from typing import get_args

import pytest

from actions.registry import CONTROL_COMMANDS, registered_commands
from signoffs.commands.record_answer_sheet_sent import SentMethod
from signoffs.commands.record_packet_given import GivenMethod
from signoffs.models import GIVEN_METHODS, MAX_TO_LENGTH, SENT_METHODS
from signoffs.reading import AnswerSheetDeliveryOut, PacketDeliveryOut
from signoffs.tests.support import ROLES_OF

# In name order, as the registry lists them.
COMMANDS = (
    "record_answer_sheet_sent",
    "record_packet_given",
    "record_packet_ratified",
    "review_bank_reconciliation",
)


def test_registry_holds_the_four_commands() -> None:
    """protects=the registry holds exactly the four commands of who
    checked and what was sent, each for a person only, with the roles the
    spec gives it;
    fails_when=a command is missing or one more comes from the package,
    one is open to agents, moves money, is a control command, allows
    another role than its own, as when an accountant may record that a
    sheet was sent or a read-only member may review, or its payload or its
    result holds another name;
    no_claim=what the registry says; what a call does is in the tests of
    each command.
    """
    from_the_package = {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("signoffs.commands.")
    }
    assert tuple(from_the_package) == COMMANDS
    for name, command in from_the_package.items():
        assert command.name == name
        assert command.__module__ == f"signoffs.commands.{name}"
        assert command.agent_may_execute is False
        assert command.moves_money is False
        assert name not in CONTROL_COMMANDS
    assert {
        name: command.permission_roles for name, command in from_the_package.items()
    } == {
        "review_bank_reconciliation": {"admin", "manager", "accountant"},
        "record_packet_given": {"admin", "manager", "accountant"},
        "record_packet_ratified": {"admin", "manager", "accountant"},
        # As `finalize_lender_questionnaire`: no accountant.
        "record_answer_sheet_sent": {"admin", "manager"},
    }
    assert {
        name: command.permission_roles for name, command in from_the_package.items()
    } == dict(ROLES_OF)
    fields = {
        name: (
            command.Payload.__name__,
            set(command.Payload.model_fields),
            command.Result.__name__,
            set(command.Result.model_fields),
        )
        for name, command in from_the_package.items()
    }
    assert fields == {
        "review_bank_reconciliation": (
            "ReviewBankReconciliationPayload",
            # No day and no text: a person types neither for a review.
            {"reconciliation_id"},
            "ReviewBankReconciliationResult",
            {"review_id"},
        ),
        "record_packet_given": (
            "RecordPacketGivenPayload",
            {"board_packet_id", "given_on", "method", "given_to"},
            "RecordPacketGivenResult",
            {"delivery_id"},
        ),
        "record_packet_ratified": (
            "RecordPacketRatifiedPayload",
            {"board_packet_id", "ratified_on"},
            "RecordPacketRatifiedResult",
            {"ratification_id"},
        ),
        "record_answer_sheet_sent": (
            "RecordAnswerSheetSentPayload",
            {"answer_sheet_id", "sent_on", "method", "sent_to"},
            "RecordAnswerSheetSentResult",
            {"delivery_id"},
        ),
    }


@pytest.mark.parametrize("testing", [False, True])
def test_the_four_commands_register_at_start_up(testing: bool) -> None:
    """protects=the four commands are there when the server starts, with
    and without TESTING;
    fails_when=a new Python process that sets Django up does not hold the
    four, or holds another from the package, as when the app is left out
    of the installed apps or its `ready` imports no command;
    no_claim=checked in fresh processes, because this one has already
    imported the modules.
    """
    env = {key: value for key, value in os.environ.items() if key != "HA_TESTING"}
    env["DJANGO_SETTINGS_MODULE"] = "homeagent.settings"
    if testing:
        env["HA_TESTING"] = "1"
    script = (
        "import django; django.setup(); "
        "from actions.registry import registered_commands; "
        "print(' '.join(name for name, command in registered_commands().items() "
        "if command.__module__.startswith('signoffs.commands.')))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.split() == list(COMMANDS)


def test_the_ways_are_written_once_in_each_place() -> None:
    """protects=the four ways a packet is given and the four ways a sheet
    is sent are the same four, in the same order, in the model, in the
    command's payload and in the reading's answer, and the text of to whom
    has one length;
    fails_when=one of those places holds another list or another order, or
    the model's length is not the payload's 200;
    no_claim=the database's checks are held to them in test_tables.py.
    """
    assert list(get_args(GivenMethod)) == GIVEN_METHODS
    assert list(get_args(PacketDeliveryOut.model_fields["method"].annotation)) == (
        GIVEN_METHODS
    )
    assert GIVEN_METHODS == ["email", "meeting", "portal", "paper"]
    assert list(get_args(SentMethod)) == SENT_METHODS
    assert list(get_args(AnswerSheetDeliveryOut.model_fields["method"].annotation)) == (
        SENT_METHODS
    )
    assert SENT_METHODS == ["email", "lender_portal", "fax", "mail"]
    # `Text` of the action layer is 1 to 200 characters after stripping.
    assert MAX_TO_LENGTH == 200
    registered = registered_commands()
    for name, field in (
        ("record_packet_given", "given_to"),
        ("record_answer_sheet_sent", "sent_to"),
    ):
        metadata = registered[name].Payload.model_fields[field].metadata
        shortest = {m.min_length for m in metadata if hasattr(m, "min_length")}
        longest = {m.max_length for m in metadata if hasattr(m, "max_length")}
        assert (shortest, longest) == ({1}, {MAX_TO_LENGTH}), (name, metadata)
