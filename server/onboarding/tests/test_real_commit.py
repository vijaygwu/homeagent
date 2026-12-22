"""Two calls about one association's rule sheet at one moment, in two real
connections (criteria 16 to 18 of docs/specs/m5-1-association-onboarding.md).

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own and leave its rows behind: the tables are append-only
for every role, and the fence keeps the rows from every other company.
Each holds a thread still blocked after a second, so each is marked
`serial`. This file holds no test that is rolled back.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import transaction

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Agent
from agents.onboarding import AGENT_NAME, read_sheets
from agents.onboarding_stand_in import StandInSheetReader
from assistant.tests.test_real_commit import _at_once
from ledger.tests.books import commit_books
from onboarding.models import SheetReading, SheetRequest
from onboarding.tests.support import (
    ASK,
    REFUSED,
    Commons,
    new_commons,
    reading_of,
    record_rules,
    standing,
    typed,
)
from tenancy.context import set_company

Call = Callable[[], CommandOutcome]


def _committed(label: str) -> tuple[UUID, Actor, Commons]:
    """A committed company with Quillmere Commons and its documents."""
    committed = commit_books(label)
    with transaction.atomic():
        set_company(committed.company_id)
        commons = new_commons(committed.admin)
    return committed.company_id, committed.admin, commons


def _press(admin: Actor, association_id: UUID) -> Call:
    payload = {"association_id": str(association_id)}
    return lambda: execute(ASK, payload, f"commit:{uuid4().hex}", admin)


def _read(company_id: UUID, admin: Actor, commons: Commons) -> SheetReading:
    with transaction.atomic():
        set_company(company_id)
        outcome = _press(admin, commons.association_id)()
        assert outcome.result is not None, outcome
        return reading_of(UUID(outcome.result["request_id"]))


def _approval(admin: Actor, proposal_id: str) -> Call:
    return lambda: execute(
        "approve_proposal",
        {"proposal_id": proposal_id},
        f"commit:{uuid4().hex}",
        admin,
    )


def _document(admin: Actor, commons: Commons) -> Call:
    payload = {
        "association_id": str(commons.association_id),
        "kind": "rules",
        "title": "Rules of the pond",
        "effective_date": "2024-01-01",
        "amends_document_id": None,
        "sections": [{"number": "1", "heading": "Lamps", "body": "A lamp is green."}],
    }
    return lambda: execute("record_document", payload, f"commit:{uuid4().hex}", admin)


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize("stand_in", [True, False])
def test_two_presses_at_once_store_one_request(
    django_db_blocker: Any, settings: Any, stand_in: bool
) -> None:
    """protects=criterion 16: of two presses of Read the documents at one
    moment one asks, whether the press reads or the request waits;
    fails_when=two requests or two readings are stored, or the second does
    not wait for the first;
    no_claim=two threads of one process, each with its own connection.
    """
    settings.ONBOARDING_STAND_IN = stand_in
    with django_db_blocker.unblock():
        company_id, admin, commons = _committed(f"Two presses {stand_in}")
        press = _press(admin, commons.association_id)
        first, second = _at_once(press, press)
        assert first.outcome == "executed", first
        assert (second.outcome, second.error_code) == (
            REFUSED,
            "already_read" if stand_in else "already_asked",
        )
        with transaction.atomic():
            set_company(company_id)
            assert SheetRequest.objects.count() == 1
            assert SheetReading.objects.count() == int(stand_in)


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_associations_read_at_once_share_one_new_agent(
    django_db_blocker: Any, settings: Any
) -> None:
    """protects="Which way it runs": two people read two associations of one
    company at one moment, before the company has the agent;
    fails_when=a press fails or is recorded as one whose call failed, or two
    agents are made;
    no_claim=two threads of one process, each with its own connection.
    """
    settings.ONBOARDING_STAND_IN = True
    with django_db_blocker.unblock():
        company_id, admin, commons = _committed("Two associations")
        with transaction.atomic():
            set_company(company_id)
            other = new_commons(admin, "Other Commons")
            assert not Agent.objects.filter(name=AGENT_NAME).exists()
        outcomes = _at_once(
            _press(admin, commons.association_id), _press(admin, other.association_id)
        )
        assert [one.outcome for one in outcomes] == ["executed", "executed"]
        with transaction.atomic():
            set_company(company_id)
            readings = SheetReading.objects.all()
            assert [one.disposition for one in readings] == ["usable", "usable"]
            assert Agent.objects.filter(name=AGENT_NAME).count() == 1


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_who_confirm_one_group_at_once_store_it_once(
    django_db_blocker: Any, settings: Any
) -> None:
    """protects=criterion 17: of two people who confirm one group at one
    moment one is stored whole and the other not at all;
    fails_when=a rule of the group is stored twice, the second does not
    wait, or it ends anything but `proposal_not_pending`;
    no_claim=two threads of one process, each with its own connection.
    """
    settings.ONBOARDING_STAND_IN = True
    with django_db_blocker.unblock():
        company_id, admin, commons = _committed("Two who confirm")
        proposal_id = _read(company_id, admin, commons).proposals["money"]
        approval = _approval(admin, proposal_id)
        first, second = _at_once(approval, approval)
        assert first.outcome == "executed", first
        assert (second.outcome, second.error_code) == (REFUSED, "proposal_not_pending")
        with transaction.atomic():
            set_company(company_id)
            rows = standing(commons.association_id)
            assert "late_fee" in rows
            assert rows["late_fee"].reading_id is not None


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize("person_first", [True, False])
def test_a_rule_recorded_as_its_group_is_confirmed_takes_turns(
    django_db_blocker: Any, settings: Any, person_first: bool
) -> None:
    """protects=criterion 17: a person's own value and a confirmation of its
    group at one moment take turns, and the second reads what the first left
    and is refused whole;
    fails_when=both are stored, so that one person's value replaces another's
    unseen; the second does not wait; or a part of the group is stored;
    no_claim=two threads of one process, each with its own connection.
    """
    settings.ONBOARDING_STAND_IN = True
    with django_db_blocker.unblock():
        company_id, admin, commons = _committed(f"A rule meanwhile {person_first}")
        approval = _approval(
            admin, _read(company_id, admin, commons).proposals["money"]
        )

        def by_hand() -> CommandOutcome:
            return record_rules(admin, commons.association_id, typed("late_fee", 1_200))

        pair = (by_hand, approval) if person_first else (approval, by_hand)
        first, second = _at_once(*pair)
        assert first.outcome == "executed", first
        assert (second.outcome, second.error_code) == (REFUSED, "changed_meanwhile")
        with transaction.atomic():
            set_company(company_id)
            rows = standing(commons.association_id)
            assert rows["late_fee"].number == (1_200 if person_first else 5_000)
            assert (set(rows) == {"late_fee"}) is person_first


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_a_document_recorded_at_once_stops_a_confirmation_and_a_reading(
    django_db_blocker: Any, settings: Any
) -> None:
    """protects=criterion 18 and "One lock": a document that is being
    recorded is waited for, by a confirmation and by the runner, and each
    then sees it;
    fails_when=a group is confirmed, or rules are proposed, from documents
    that had changed; or either does not wait;
    no_claim=two threads of one process, each with its own connection.
    """
    settings.ONBOARDING_STAND_IN = True
    with django_db_blocker.unblock():
        company_id, admin, commons = _committed("A document at once")
        approval = _approval(
            admin, _read(company_id, admin, commons).proposals["money"]
        )
        first, second = _at_once(_document(admin, commons), approval)
        assert first.outcome == "executed", first
        assert (second.outcome, second.error_code) == (REFUSED, "documents_changed")

        settings.ONBOARDING_STAND_IN = False
        with transaction.atomic():
            other = new_commons(admin, "Read meanwhile")
            outcome = _press(admin, other.association_id)()
        assert outcome.result is not None, outcome
        request_id = UUID(outcome.result["request_id"])
        done: list[Any] = []

        def runs() -> Any:
            done.extend(read_sheets(company_id, [request_id], StandInSheetReader()))

        first, _ = _at_once(_document(admin, other), runs)
        assert first.outcome == "executed", first
        assert [one.disposition for one in done] == ["documents_changed"]
        with transaction.atomic():
            set_company(company_id)
            assert reading_of(request_id).proposals == {}
