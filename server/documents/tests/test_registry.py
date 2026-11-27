"""The registry holds the documents' one command (D1-22)."""

import os
import subprocess
import sys
from typing import get_args

import pytest

from actions.registry import CONTROL_COMMANDS, registered_commands
from documents.api import DocumentKindOut
from documents.commands.record_document import DocumentKind
from documents.models import DOCUMENT_KINDS
from world import documents as world_documents


def test_registry_holds_record_document() -> None:
    """The registry holds `record_document` for an admin and a manager,
    closed to agents and not moving money, and it is the one command that
    comes from the package `documents.commands.`."""
    from_the_package = {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("documents.commands.")
    }
    assert list(from_the_package) == ["record_document"]
    command = from_the_package["record_document"]
    assert command.name == "record_document"
    assert command.__module__ == "documents.commands.record_document"
    assert command.permission_roles == frozenset({"admin", "manager"})
    assert command.agent_may_execute is False
    assert command.moves_money is False
    assert "record_document" not in CONTROL_COMMANDS
    assert command.Payload.__name__ == "RecordDocumentPayload"
    assert command.Result.__name__ == "RecordDocumentResult"
    assert set(command.Result.model_fields) == {"document_id", "section_count"}
    assert set(command.Payload.model_fields) == {
        "association_id",
        "kind",
        "title",
        "effective_date",
        "amends_document_id",
        "sections",
    }


@pytest.mark.parametrize("testing", [False, True])
def test_record_document_registers_at_start_up(testing: bool) -> None:
    """A new Python process registers the command when Django starts, with
    and without TESTING. Checked in fresh processes, because this one has
    already imported the module."""
    env = {key: value for key, value in os.environ.items() if key != "HA_TESTING"}
    env["DJANGO_SETTINGS_MODULE"] = "homeagent.settings"
    if testing:
        env["HA_TESTING"] = "1"
    script = (
        "import django; django.setup(); "
        "from actions.registry import registered_commands; "
        "print(' '.join(name for name, command in registered_commands().items() "
        "if command.__module__.startswith('documents.commands.')))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.split() == ["record_document"]


def test_the_six_kinds_are_written_once_in_each_place() -> None:
    """The six kinds of document are the same six, in the same order, in
    the model, in the command's payload, in the endpoints' answers and in
    the world's module, which may import none of the others."""
    kinds = (
        "declaration",
        "bylaws",
        "rules",
        "insurance_summary",
        "reserve_study",
        "amendment",
    )
    assert DOCUMENT_KINDS == kinds
    assert get_args(DocumentKind) == kinds
    assert get_args(DocumentKindOut) == kinds
    assert world_documents.DOCUMENT_KINDS == kinds
