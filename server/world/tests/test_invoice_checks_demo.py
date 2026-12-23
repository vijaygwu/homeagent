"""The demo's step of the three bills to check, with real commands, on the
world of seed 1 at the small scale (docs/specs/a1-agent-track-record.md,
"The demo, and the gate", criterion 24; hosting rule 4 of CLAUDE.md).

A hosted copy holds what the first 81 steps loaded. Its next release runs
the whole list on that database: the 81 are found there, and the 82nd step
executes. Every release after that runs it again, on a database that
visitors have used, and it must then end well and execute nothing: a release
that fails is a deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale, as
in server/world/tests/test_owner_questions_demo.py. What the full world then
holds, 52 proposals that wait, is held by scripts/check_prod.sh. Every test
here is rolled back.
"""

import dataclasses
from collections import Counter
from pathlib import Path
from uuid import UUID

import pytest
from django.core.management import get_commands

from accounts.models import StaffUser
from actions.models import Proposal
from agents import checks
from agents.models import InboundEmail, InvoiceCheck, InvoiceCoding
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, executed
from tenancy.context import set_company
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import Json, read_id_map, run
from world.tests.owner_mailing import MANAGER, person
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, and the list's length
# with its one.
BEFORE = 81
ALL = 82
SEED = "seed_invoice_checks"
KEYS = ["check:1", "check:2", "check:3"]
# The matchings of the fourteen reconciled months, once more at a second
# load.
MATCHING = "match_bank_statement"
MATCHINGS = 28
# What the step leaves, an entry for each call. The agent is there, made by
# the step of the inbox's first emails.
BY_COMMAND = {
    "receive_invoice_email": 3,
    "record_vendor_invoice proposed": 3,
    "log_invoice_coding": 3,
}


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


def entries(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def queue(client: ApiClient, company_id: UUID) -> dict[str, Json]:
    """Each kind of the whole company's work, by its name."""
    response = client.get("/api/work/queue", {"scope": "all"})
    assert response.status_code == 200, response.content
    set_company(company_id)
    return {kind["kind"]: kind for kind in response.json()["kinds"]}


def test_the_step_is_the_demos_82nd() -> None:
    """protects=hosting rule 4: `load_demo` holds its new step after every
    step a hosted copy holds, and no step that exists is changed;
    fails_when=the list holds another number of steps than 82; the step is
    missing, stands twice or anywhere but at the end; it is given anything
    but the folder, writes a report or is handed `--expect-replay`; one of
    the 81 before it is changed or moved; or the help of `load_demo` does
    not name `--steps 81`;
    no_claim=the list alone: the test below runs it.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (one.command, one.command_line(folder, expect_replay=True))
        for one in demo.DEMO_STEPS
    ]
    assert lines[BEFORE] == lines[-1] == (SEED, ["--dir", str(folder)])
    assert demo.DEMO_STEPS[BEFORE].report is None
    assert [name for name, _ in lines].count(SEED) == 1
    assert [
        (one.command, one.command_line(folder, expect_replay=False))
        for one in demo.DEMO_STEPS[:BEFORE]
    ] == expected_steps(folder)[:BEFORE]
    assert get_commands()[SEED] == "agents"
    assert "--steps 81" in " ".join(command.Command.help.split())


@pytest.mark.django_db
def test_the_next_release_gains_three_bills_to_check_and_a_later_one_nothing(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=criterion 24 and hosting rule 4: the demo has three bills to
    check, one of them read wrong, and a release after a visitor checked
    them changes nothing;
    fails_when=the whole list on a copy that holds the first 81 steps gains
    other entries than the 28 matchings and the 9 of this step; the three
    are not three proposals that wait, all picked, each of 125000 cents, the
    third from an email that says it is 1,050.00; `DEMO-0001` is picked; a
    check is made; Work shows anything but one line of 3 for them, or
    counts one as a proposal; or, after a visitor checked one, approved it
    and rejected another, the list exits other than 0 or gains an entry;
    no_claim=seed 1 at the small scale, in one process; the full world and
    a new process are scripts/check_prod.sh's.
    """
    folder = tmp_path / "world"
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    set_company(company_id)
    manager = person(ids, MANAGER)
    assert manager.id is not None
    client = ApiClient()
    email = StaffUser.objects.values_list("email", flat=True).get(pk=manager.id)
    assert client.login(email).status_code == 200
    before = entries(company_id)
    waited = queue(client, company_id)
    assert waited["bill_to_check"]["count"] == 0
    pending = Proposal.objects.filter(status="pending").count()
    assert waited["proposal"]["count"] == pending
    (first_reading,) = InvoiceCoding.objects.filter(
        proposal__payload__invoice_number="DEMO-0001"
    )
    assert not first_reading.drawn

    ran = run("load_demo", folder, "--expect-replay")
    assert ran.exit_code == 0, ran.output
    total = MATCHINGS + sum(BY_COMMAND.values())
    assert total == 37
    assert ran.output.splitlines()[-1] == (
        f"load_demo: all {ALL} steps ran; the company gained {total} audit entries"
    )
    assert entries(company_id) - before == Counter({MATCHING: MATCHINGS} | BY_COMMAND)

    emails = list(
        InboundEmail.objects.filter(source_key__startswith="check:").order_by(
            "source_key"
        )
    )
    assert [one.source_key for one in emails] == KEYS
    codings = {
        coding.email_id: coding
        for coding in InvoiceCoding.objects.filter(
            email_id__in=[one.id for one in emails]
        ).select_related("proposal")
    }
    for place, one in enumerate(emails, start=1):
        coding = codings[one.id]
        assert coding.drawn and coding.model == "stand-in"
        assert coding.proposal is not None and coding.proposal.status == "pending"
        payload = coding.proposal.payload
        assert (payload["invoice_number"], payload["amount_cents"]) == (
            f"CHECK-{place:04d}",
            125_000,
        )
        assert payload["association_id"] == ids["associations"]["assoc-001"]
        assert payload["vendor_id"] == ids["vendors"]["vendor-002"]
    corrected = "the amount due is $1,050.00, not $1,250.00."
    assert [corrected in one.body for one in emails] == [False, False, True]
    assert emails[2].subject == "Corrected invoice CHECK-0003"
    assert not InvoiceCheck.objects.exists()

    assert checks.covered_count() == {company_id: 3}
    assert Proposal.objects.filter(status="pending").count() == pending + 3
    found = queue(client, company_id)
    assert found["proposal"]["count"] == pending
    assert found["bill_to_check"]["count"] == 3
    (line,) = found["bill_to_check"]["items"]
    assert (line["count"], line["association"]) == (3, None)

    # A visitor checks the first, approves it, and rejects the second.
    first, second = (codings[one.id].proposal for one in emails[:2])
    assert first is not None and second is not None
    bill = {
        name: value for name, value in first.payload.items() if name != "description"
    }
    executed(
        "check_invoice_coding",
        {"email_id": str(emails[0].id), "not_a_bill": False, "bill": bill},
        manager,
    )
    executed("approve_proposal", {"proposal_id": str(first.id)}, manager)
    executed("reject_proposal", {"proposal_id": str(second.id)}, manager)
    again = run("load_demo", folder, "--expect-replay", "--expect-entries", "0")
    assert again.exit_code == 0, again.output
    set_company(company_id)
    assert InvoiceCheck.objects.count() == 1
    assert checks.covered_count() == {company_id: 1}
    assert InboundEmail.objects.filter(source_key__in=KEYS).count() == 3
