"""When a bill the invoice agent read is picked for a blind check, and what
is stored of it (docs/specs/a1-agent-track-record.md, "The draw", criteria
3, 4 and 5). What the function gives is `actions/tests/test_draw.py`'s.

No model is called: the real client speaks to a transport that answers from
canned replies, and the other models are scripted.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import transaction
from pytest_django.fixtures import Settings

from actions.draw import drawn as is_drawn
from actions.execute import execute
from actions.models import Proposal
from agents import invoice as invoice_runner
from agents import model as model_module
from agents.handling import agent_key
from agents.invoice import code_emails
from agents.model import ModelReply, ModelRequest, StandInInvoiceModel
from agents.models import InvoiceCoding
from agents.tests.check_support import (
    STAND_IN,
    an_email_that_is,
    check,
    read_bill,
    track_record,
    version_of,
)
from agents.tests.support import (
    CannedTransport,
    Inbox,
    ScriptedInvoiceModel,
    manage,
    message,
    needs_person,
)
from conftest import run_command
from ledger.tests.actors import system_actor
from tenancy.context import set_company

MODEL = "claude-opus-5-5"


def _a_secret_that(
    company_id: UUID, email_id: UUID, settings: Settings
) -> dict[bool, str]:
    """A secret under which this email's proposal is picked, and one under
    which it is not. The one in force is put back."""
    kept = settings.SECRET_KEY
    found: dict[bool, str] = {}
    for number in range(200):
        settings.SECRET_KEY = f"a secret of this test, number {number}"
        found.setdefault(is_drawn(company_id, agent_key(email_id)), settings.SECRET_KEY)
        if len(found) == 2:
            break
    settings.SECRET_KEY = kept
    assert set(found) == {True, False}
    return found


# --- After the answer (criterion 3) ---------------------------------------------------


@pytest.mark.django_db
def test_the_draw_is_asked_for_after_the_answer(inbox: Inbox) -> None:
    """protects=criterion 3: nothing the model is sent, and nothing it does,
    can know whether its answer will be checked;
    fails_when=the draw is asked for before the model has answered, more
    than once for an email, for another email, or for one the agent
    stopped at, whose coding then holds a draw;
    no_claim=a model of this test that writes down each step.
    """
    steps: list[str] = []

    class Noting(ScriptedInvoiceModel):
        def answer(self, request: ModelRequest) -> ModelReply:
            steps.append("asked")
            reply = super().answer(request)
            steps.append("answered")
            return ModelReply(
                answer=reply.answer,
                no_answer=None,
                model=STAND_IN[0],
                prompt_version=STAND_IN[1],
            )

    def draw(email_id: UUID) -> bool:
        steps.append(f"draw {email_id}")
        return True

    read, stopped = inbox.take_in(), inbox.take_in()
    code_emails(
        inbox.company_id,
        [read, stopped],
        Noting(inbox.coded(), needs_person("the vendor is not on file")),
        draw=draw,
    )
    assert steps == ["asked", "answered", f"draw {read}", "asked", "answered"]
    assert dict(
        InvoiceCoding.objects.filter(email_id__in=[read, stopped]).values_list(
            "email_id", "drawn"
        )
    ) == {read: True, stopped: None}


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_the_model_is_sent_the_same_bytes_whether_or_not_it_is_picked(
    inbox: Inbox, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 3: the agent cannot tell a bill that will be
    checked from one that will not;
    fails_when=the bytes `code_invoice_emails` sends for one email under a
    secret that picks it are not those it sends under one that does not; or
    the command stores another draw than the secret gives, as when it hands
    the runner none;
    no_claim=the real client over a transport that answers from canned
    replies: one email, read twice, the first reading taken back.
    """
    email_id = inbox.take_in()
    sent = {}
    for drawn, secret in _a_secret_that(inbox.company_id, email_id, settings).items():
        transport = CannedTransport(message(inbox.coded().model_dump()))
        monkeypatch.setattr(model_module, "testing_transport", transport)
        settings.SECRET_KEY = secret
        with transaction.atomic():
            ran = manage(
                "code_invoice_emails",
                "--company",
                str(inbox.company_id),
                "--model",
                MODEL,
            )
            assert ran.exit_code == 0, ran.output
            # Nothing the command says gives the draw away either.
            assert "drawn" not in ran.output and "check" not in ran.output
            coding = InvoiceCoding.objects.get(email_id=email_id)
            assert (coding.model, coding.drawn) == (MODEL, drawn)
            transaction.set_rollback(True)
        set_company(inbox.company_id)
        (sent[drawn],) = transport.bodies
    assert sent[True] == sent[False]
    assert sent[True]


# --- The same draw again, and no draw of one's own (criterion 4) -------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("drawn", [True, False])
def test_a_run_that_failed_after_the_draw_draws_the_same_again(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch, drawn: bool
) -> None:
    """protects=criterion 4: nobody gets another draw by trying again;
    fails_when=a run that ended after its draw and before its coding was
    logged leaves a coding or a proposal, or the run after it stores
    another draw than the first one asked for;
    no_claim=the run is made to fail at the call that logs the coding.
    """
    email_id = an_email_that_is(inbox, drawn)
    asked: list[bool] = []

    def draw(which: UUID) -> bool:
        asked.append(is_drawn(inbox.company_id, agent_key(which)))
        return asked[-1]

    reply = ModelReply(
        answer=inbox.coded(), no_answer=None, model=MODEL, prompt_version="v2"
    )

    def code() -> None:
        code_emails(
            inbox.company_id, [email_id], ScriptedInvoiceModel(reply), draw=draw
        )

    proposals = Proposal.objects.count()
    real = execute

    def broken(name: str, *args: Any) -> Any:
        if name == "log_invoice_coding":
            raise RuntimeError("the connection is gone")
        return real(name, *args)

    with monkeypatch.context() as patch:
        patch.setattr(invoice_runner, "execute", broken)
        with pytest.raises(RuntimeError), transaction.atomic():
            code()
    set_company(inbox.company_id)
    assert not InvoiceCoding.objects.filter(email_id=email_id).exists()
    assert Proposal.objects.count() == proposals
    code()
    assert asked == [drawn, drawn]
    assert InvoiceCoding.objects.get(email_id=email_id).drawn is drawn


@pytest.mark.django_db
@pytest.mark.parametrize("drawn", [True, False])
def test_a_draw_that_is_not_the_servers_is_refused(inbox: Inbox, drawn: bool) -> None:
    """protects=criterion 4: the picks are the server's, for every model
    that is judged;
    fails_when=`log_invoice_coding` takes a `drawn` for a real model that is
    not what `actions/draw.py` gives for the agent's own call, or refuses
    the one that is; refuses either for the stand-in; or takes `drawn` true
    for a coding that needs a person, whatever the model; or a refusal
    leaves a coding;
    no_claim=the command is called as the system actor, as the runner does.
    """
    system = system_actor(inbox.company_id)

    def log(email_id: UUID, model: str, **change: Any) -> tuple[str, str | None]:
        outcome = run_command(
            "log_invoice_coding",
            {
                "email_id": str(email_id),
                "agent_id": str(inbox.world.company.agent_id),
                "outcome": "proposed",
                "disposition": "coded",
                "proposal_id": str(inbox.world.pending_proposal()),
                "model": model,
                "prompt_version": "v2",
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                **change,
            },
            system,
        )
        return outcome.outcome, outcome.error_code

    email_id = an_email_that_is(inbox, drawn)
    wrong = ("rejected_invalid", "wrong_draw")
    assert log(email_id, MODEL, drawn=not drawn) == wrong
    stopped = {
        "outcome": "needs_person",
        "disposition": "declined",
        "proposal_id": None,
        "reason": "the vendor is not on file",
    }
    for model in (MODEL, STAND_IN[0]):
        assert log(email_id, model, drawn=True, **stopped) == wrong
    assert not InvoiceCoding.objects.filter(email_id=email_id).exists()
    assert log(email_id, MODEL, drawn=drawn) == ("executed", None)
    # The stand-in is judged by nobody: the demo picks its bills by hand.
    other = an_email_that_is(inbox, drawn)
    assert log(other, STAND_IN[0], drawn=not drawn) == ("executed", None)


# --- Outside the record (criterion 5) ------------------------------------------------------


@pytest.mark.django_db
def test_a_run_with_no_draw_is_in_no_count_of_checks(inbox: Inbox) -> None:
    """protects=criterion 5 and the piece's rule 5: what an eval reads is no
    part of the record, in a company that has checks of its own;
    fails_when=a coding of a run that hands in no draw, as the eval's does,
    or of `code_invoice_emails` with the stand-in, holds anything but null,
    is checked, or moves a count of the checks;
    no_claim=two such codings beside one that was picked and checked.
    """
    client = inbox.world.client("read_only")
    set_company(inbox.company_id)
    mine = read_bill(inbox, drawn=True)
    check(inbox, mine)
    before = track_record(client)["checks"]
    assert version_of({"checks": before})["checked"] == 1

    email_id = inbox.take_in()
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    by_command = inbox.take_in()
    ran = manage(
        "code_invoice_emails",
        "--company",
        str(inbox.company_id),
        "--model",
        "stand-in",
    )
    assert ran.exit_code == 0, ran.output
    set_company(inbox.company_id)
    for read in (email_id, by_command):
        coding = InvoiceCoding.objects.get(email_id=read)
        assert (coding.outcome, coding.drawn) == ("proposed", None)
        assert coding.proposal is not None
        refused = run_command(
            "check_invoice_coding",
            {"email_id": str(read), "not_a_bill": True, "bill": None},
            inbox.world.actors["accountant"],
        )
        assert (refused.outcome, refused.error_code) == (
            "rejected_invalid",
            "not_drawn",
        )
    assert track_record(client)["checks"] == before
