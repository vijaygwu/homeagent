"""A proposed day and a person's own at one moment, in two real connections
(criterion 9 of docs/specs/m4-8-architectural-request-agent.md, and "One
lock").

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own and leave its rows behind: the tables are append-only
for every role, and the fence keeps the rows from every other company.
Each holds a thread still blocked after a second, so each is marked
`serial`. This file holds no test that is rolled back.
"""

import secrets
import threading
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import transaction

from actions import execute as execute_module
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Agent
from agents.architectural_request import AGENT_NAME, read_requests
from architectural.models import (
    ArchitecturalDecideBy,
    ArchitecturalReading,
    ArchitecturalRequest,
)
from architectural.reading_at_once import read_at_once
from architectural.submitting import submit
from architectural.tests.reading_support import (
    ScriptedReader,
    found,
    record_rules_as,
    the_reading,
)
from architectural.tests.support import DAY, SUBMIT
from assistant.tests.test_real_commit import (
    OWNER_PASSWORD,
    _at_once,
    _committed_asker,
)
from conftest import executed
from ledger.tests.actors import system_actor
from ledger.tests.closing import GIVE_UP_AFTER, STILL_BLOCKED_AFTER, thread_for
from portal import logins
from portal.models import PortalUser
from portal.tests.support import invite, new_person, set_owners, token_of
from tenancy.context import set_company
from tenancy.models import Unit


def _committed_request(label: str) -> tuple[UUID, Actor, UUID]:
    """A committed request with the rules of its association: the company,
    its admin and the request."""
    company_id, admin, login_id, unit_id = _committed_asker(label)
    with transaction.atomic():
        sent = execute(
            SUBMIT,
            {
                "portal_user_id": str(login_id),
                "unit_id": str(unit_id),
                "kind": "fence",
                "text": "A fence.",
                "follows_id": None,
            },
            f"commit:{uuid4().hex}",
            system_actor(company_id),
        )
        assert sent.result is not None, sent
        set_company(company_id)
        request = ArchitecturalRequest.objects.get(pk=sent.result["request_id"])
        record_rules_as(admin, request.association_id)
    return company_id, admin, request.id


def _by_hand(admin: Actor, request_id: UUID) -> Callable[[], CommandOutcome]:
    payload = {"request_id": str(request_id), "day": "2099-01-01"}
    return lambda: execute(DAY, payload, f"commit:{uuid4().hex}", admin)


def _days(company_id: UUID, request_id: UUID) -> list[str]:
    with transaction.atomic():
        set_company(company_id)
        rows = ArchitecturalDecideBy.objects.filter(request_id=request_id)
        return [str(row.day) for row in rows.order_by("id")]


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize("person_first", [True, False])
def test_a_day_and_an_approval_at_once_take_turns(
    django_db_blocker: Any, person_first: bool
) -> None:
    """protects=criterion 9: a person's day that came first is not replaced
    by the approval that waited for it, and one that came second stands
    after it;
    fails_when=the second does not wait, or the approval that came second
    records its day;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        company_id, admin, request_id = _committed_request(f"A day {person_first}")
        read_requests(company_id, [request_id], ScriptedReader(found()))
        with transaction.atomic():
            set_company(company_id)
            proposal = the_reading(request_id).proposal
        assert proposal is not None

        def approval() -> CommandOutcome:
            return execute(
                "approve_proposal",
                {"proposal_id": str(proposal.id)},
                f"commit:{uuid4().hex}",
                admin,
            )

        by_hand = _by_hand(admin, request_id)
        pair = (by_hand, approval) if person_first else (approval, by_hand)
        first, second = _at_once(*pair)
        assert first.outcome == "executed", first
        if person_first:
            assert (second.outcome, second.error_code) == (
                "rejected_invalid",
                "day_recorded_meanwhile",
            )
            assert _days(company_id, request_id) == ["2099-01-01"]
        else:
            assert second.outcome == "executed", second
            assert _days(company_id, request_id) == [
                proposal.payload["day"],
                "2099-01-01",
            ]


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_the_runner_waits_for_a_day_that_is_being_recorded(
    django_db_blocker: Any,
) -> None:
    """protects="One lock": the runner's writing takes the lock the day's
    command takes, so it sees the day and proposes none;
    fails_when=the runner does not wait, or a proposal is made for a request
    that has a day;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        company_id, admin, request_id = _committed_request("The runner waits")
        done: list[Any] = []

        def runs() -> Any:
            done.extend(
                read_requests(company_id, [request_id], ScriptedReader(found()))
            )

        first, _ = _at_once(_by_hand(admin, request_id), runs)
        assert first.outcome == "executed", first
        (one,) = done
        assert (one.state, one.outcome, one.proposal_id) == ("recorded", "read", None)
        assert one.day is not None
        assert _days(company_id, request_id) == ["2099-01-01"]


def _another_owner(company_id: UUID, admin: Actor, unit_id: UUID) -> tuple[UUID, UUID]:
    """A committed owner of a new home beside another home, with a login: the
    login and the home."""
    with transaction.atomic():
        set_company(company_id)
        association_id = Unit.objects.get(pk=unit_id).association_id
        made = executed(
            "create_unit",
            {
                "association_id": str(association_id),
                "label": f"Q{secrets.token_hex(3)}",
                "street": "2 Made-up Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
            admin,
        )
        person_id = new_person(admin)
        set_owners(admin, UUID(made["unit_id"]), [person_id])
        token = token_of(invite(admin, person_id))
        logins.set_password(*logins.read_token(token), OWNER_PASSWORD)
        login = PortalUser.objects.get(person_id=person_id)
    return login.id, UUID(made["unit_id"])


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_owners_who_send_at_once_share_one_new_agent(
    django_db_blocker: Any, settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects="Which way it runs": two owners of one company send at one
    moment, before the company has the agent. The second waits for the first
    to have made it and takes the same one;
    fails_when=a request is lost, one of them is left unread, or two agents
    are made;
    no_claim=two threads of one process, each with its own connection, which
    do what the endpoint does in its order.
    """
    settings.ARCHITECTURAL_STAND_IN = True
    with django_db_blocker.unblock():
        company_id, admin, login_id, unit_id = _committed_asker("Two owners send")
        askers = {
            "a": (login_id, unit_id),
            "b": _another_owner(company_id, admin, unit_id),
        }
        with transaction.atomic():
            set_company(company_id)
            record_rules_as(admin, Unit.objects.get(pk=unit_id).association_id)
            assert not Agent.objects.filter(name=AGENT_NAME).exists()

        def sending(name: str) -> Callable[[], str]:
            of_login, home = askers[name]

            def sends() -> str:
                set_company(company_id)
                fields = {
                    "unit_id": str(home),
                    "kind": "fence",
                    "text": f"A fence of {name}.",
                    "follows_id": None,
                }
                sent = submit(PortalUser.objects.get(pk=of_login), fields, uuid4())
                assert sent.outcome == "executed" and sent.result is not None, sent
                read_at_once(company_id, UUID(sent.result["request_id"]))
                return str(sent.result["request_id"])

            return sends

        reached, release = threading.Event(), threading.Event()
        real = execute_module._conclude

        def held(call: Any, *args: Any, **kwargs: Any) -> Any:
            """The first stops where it has written the agent's row and not
            committed it."""
            if (
                threading.current_thread().name == "thread-a"
                and call.command.name == "create_agent"
            ):
                reached.set()
                assert release.wait(GIVE_UP_AFTER), "the first was never released"
            return real(call, *args, **kwargs)

        monkeypatch.setattr(execute_module, "_conclude", held)
        outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
        threads = {name: thread_for(name, sending(name), outs[name]) for name in outs}
        try:
            threads["a"].start()
            assert reached.wait(GIVE_UP_AFTER), "the first never made the agent"
            threads["b"].start()
            threads["b"].join(STILL_BLOCKED_AFTER)
            assert threads["b"].is_alive(), f"the second finished: {outs['b']}"
        finally:
            release.set()
            for thread in threads.values():
                if thread.ident is not None:
                    thread.join(GIVE_UP_AFTER)
        for name, out in outs.items():
            assert "error" not in out, (name, out)
        with transaction.atomic():
            set_company(company_id)
            sent_by = ArchitecturalRequest.objects.values_list("portal_user_id", "id")
            assert {login: str(sent) for login, sent in sent_by} == {
                askers[name][0]: outs[name]["result"] for name in outs
            }
            agent = Agent.objects.get(name=AGENT_NAME)
            readings = ArchitecturalReading.objects.all()
            assert sorted(str(one.request_id) for one in readings) == sorted(
                outs[name]["result"] for name in outs
            )
            assert {(one.agent_id, one.outcome) for one in readings} == {
                (agent.id, "read")
            }
