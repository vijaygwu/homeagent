"""The two commands of docs/specs/v3-insurance-required.md, in process and
over HTTP (criteria 2 to 6): what each stores, what a payload must hold,
who may call one, and that the command before them is as it was.

Two admins at one moment are in test_insurance_real_commit.py.
"""

import datetime
from typing import Any
from uuid import UUID

import pytest

from actions.execute import autonomy_level, payload_sha256
from actions.models import Proposal
from actions.registry import registered_commands
from actions.tests.world import ROLES, World, audit_entry_of, post_command
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from tenancy.context import set_company
from vendors.models import (
    MAX_ALSO_INSURED,
    MAX_COVER_CENTS,
    LiabilityRequirement,
    VendorInsuranceCertificate,
    VendorInsuranceDetail,
)
from vendors.tests.support import (
    CARRIER,
    CERTIFICATE,
    INSURANCE,
    LEAST_EACH,
    LEAST_TOTAL,
    REQUIRE,
    certificate_payload,
    compensation_payload,
    cover_payload,
    hold_to,
    insurance_payload,
    new_vendor,
    record_certificate,
    record_insurance,
    requirement_payload,
    run_sql,
    state,
)

MISSING = "01960000-0000-7000-8000-00000000dead"
# The SHA-256 of `record_vendor_insurance`'s payload for MISSING, as it was
# before this piece: worked out from the text of the payload, sorted and
# compact, by `shasum` and not by the code under test.
EARLIER_CALL = "30df37ec5de63f43523a23708f1b5201545b67a6ed93d231f25269a5c08183ae"


def _requirements() -> list[tuple[Any, ...]]:
    """Every requirement of the company that is set, the oldest first."""
    return list(
        LiabilityRequirement.objects.order_by("id").values_list(
            "certificate_required",
            "least_each_cents",
            "least_total_cents",
            "recorded_by_type",
            "recorded_by_id",
        )
    )


# --- Criteria 2 and 3: the requirement --------------------------------------------


@pytest.mark.django_db
def test_what_stands_already_is_not_set_again(world: World) -> None:
    """protects=criterion 3: a requirement is one row for each change, and
    the row recorded last is the one a new one is held to;
    fails_when=setting what stands writes a row, one that stood before the
    last is refused, or a change of any of the three is not a change;
    no_claim=one caller after another.
    """
    admin = world.admin
    by = ("staff", world.staff_ids["admin"])
    asked: list[tuple[bool, int | None, int | None]] = [
        (True, LEAST_EACH, LEAST_TOTAL),
        (True, LEAST_EACH, None),
        (True, None, LEAST_TOTAL),
        (True, None, None),
        # Never asked and asked for nothing are two things.
        (False, None, None),
        # What stood first, again: it does not stand now.
        (True, LEAST_EACH, LEAST_TOTAL),
        (True, LEAST_EACH, LEAST_EACH),
        (True, MAX_COVER_CENTS, MAX_COVER_CENTS),
        (True, 1, 1),
    ]
    for number, (required, each, total) in enumerate(asked, start=1):
        payload = requirement_payload(
            certificate_required=required,
            least_each_cents=each,
            least_total_cents=total,
        )
        result = executed(REQUIRE, payload, admin)
        assert set(result) == {"requirement_id"}
        newest = LiabilityRequirement.objects.order_by("-id").first()
        assert newest is not None and str(newest.id) == result["requirement_id"]
        assert _requirements() == [(*one, *by) for one in asked[:number]]
        stored = state()
        again = run_command(REQUIRE, payload, admin)
        assert (again.outcome, again.error_code) == ("rejected_invalid", "unchanged")
        assert state() == stored
        assert len(_requirements()) == number


@pytest.mark.django_db
def test_only_an_admin_says_what_is_required(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 2: an admin alone sets the requirement;
    fails_when=a manager, an accountant or a read-only member sets one, or
    an admin is refused;
    no_claim=an agent's call is in `test_an_agent_only_proposes`.
    """
    before = state()
    for role in ROLES:
        if role == "admin":
            continue
        outcome = run_command(REQUIRE, requirement_payload(), world.actors[role])
        assert (outcome.outcome, outcome.error_code) == (
            "denied_permission",
            "forbidden",
        ), role
        response = post_command(clients[role], REQUIRE, requirement_payload())
        assert response.status_code == 403, role
        set_company(world.company.id)
        assert state() == before
        assert _requirements() == []
    response = post_command(clients["admin"], REQUIRE, requirement_payload())
    assert response.status_code == 200, response.content
    set_company(world.company.id)
    assert _requirements() == [
        (True, LEAST_EACH, LEAST_TOTAL, "staff", world.staff_ids["admin"])
    ]


@pytest.mark.django_db
def test_an_agent_only_proposes(world: World) -> None:
    """protects=criterion 2, and the same for a certificate: an agent's
    call is only ever a proposal;
    fails_when=an agent's call writes a row at any level, or `auto` can be
    set for either;
    no_claim=one agent; the stored `auto` row is written by raw SQL.
    """
    vendor_id = new_vendor(world.admin)
    for command, payload in (
        (REQUIRE, requirement_payload()),
        (CERTIFICATE, certificate_payload(vendor_id)),
    ):
        registered = registered_commands()[command]
        assert registered.agent_may_execute is False
        assert registered.moves_money is False
        refused = run_command(
            "set_autonomy_level",
            {"command_name": command, "level": "auto"},
            world.admin,
        )
        assert (refused.outcome, refused.detail) == (
            "rejected_invalid",
            "payload: level_not_allowed",
        )
        assert autonomy_level(None, command) == "suggest"
        for level, ending in (
            (None, "proposed"),
            ("auto", "proposed"),
            ("suggest", "proposed"),
            ("off", "blocked_off"),
        ):
            if level is not None:
                run_sql(
                    "DELETE FROM autonomy_setting WHERE command_name = %s", [command]
                )
                run_sql(
                    "INSERT INTO autonomy_setting (company_id, association_id, "
                    "command_name, level) VALUES (%s, NULL, %s, %s)",
                    [world.company.id, command, level],
                )
            outcome = run_command(command, payload, world.agent)
            assert outcome.outcome == ending, (command, level, outcome)
            assert _requirements() == []
            assert not VendorInsuranceCertificate.objects.filter(
                vendor_id=vendor_id
            ).exists()
            assert not VendorInsuranceDetail.objects.exists()
            if ending == "proposed":
                assert outcome.result is not None
                proposal = Proposal.objects.get(pk=outcome.result["proposal_id"])
                assert (proposal.command_name, proposal.status) == (command, "pending")


# --- Criterion 4: a certificate ---------------------------------------------------


@pytest.mark.django_db
def test_a_certificate_with_two_covers_is_four_rows(world: World) -> None:
    """protects=criterion 4: each cover is a certificate's row, as
    `record_vendor_insurance` writes one, and a row of what stands on it;
    fails_when=a field is changed, lost or given to the other cover, a text
    keeps the space around it, the caller is not recorded, or the ids are
    in another order than the covers;
    no_claim=one vendor.
    """
    vendor_id = new_vendor(world.admin)
    manager = world.actors["manager"]
    by = ("staff", world.staff_ids["manager"])
    ids = record_certificate(
        manager,
        vendor_id,
        compensation_payload(begins_on="2024-07-01", expires_on="2031-07-01"),
        cover_payload(carrier=f"  {CARRIER}\n"),
        insured_name="  Made-up  Roofing LLC ",
        also_insured=[" The First Association", "The Second & Third"],
    )
    assert len(ids) == 2
    assert list(
        VendorInsuranceCertificate.objects.filter(vendor_id=vendor_id)
        .order_by("id")
        .values_list(
            "id",
            "kind",
            "carrier",
            "policy_number",
            "expires_on",
            "recorded_by_type",
            "recorded_by_id",
        )
    ) == [
        (
            ids[0],
            "workers_compensation",
            CARRIER,
            "DEMO-WC-000042",
            datetime.date(2031, 7, 1),
            *by,
        ),
        (
            ids[1],
            "general_liability",
            CARRIER,
            "DEMO-GL-000042",
            datetime.date(2031, 6, 1),
            *by,
        ),
    ]
    names = ("Made-up  Roofing LLC", ["The First Association", "The Second & Third"])
    assert list(
        VendorInsuranceDetail.objects.order_by("id").values_list(
            "certificate_id",
            "begins_on",
            "each_occurrence_cents",
            "total_cents",
            "insured_name",
            "also_insured",
            "recorded_by_type",
            "recorded_by_id",
        )
    ) == [
        (ids[0], datetime.date(2024, 7, 1), None, None, *names, *by),
        (ids[1], datetime.date(2024, 6, 1), LEAST_EACH, LEAST_TOTAL, *names, *by),
    ]


@pytest.mark.django_db
def test_a_certificate_is_all_of_its_rows_or_none(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 4: with the second detail made to fail, no row of
    the certificate stands;
    fails_when=the first cover's rows, or the second's certificate, are
    kept;
    no_claim=the failure is put in place of the second detail's save.
    """
    vendor_id = new_vendor(world.admin)
    real = VendorInsuranceDetail.save
    saved: list[UUID] = []

    def second_fails(self: VendorInsuranceDetail, *args: Any, **kwargs: Any) -> None:
        saved.append(self.certificate_id)
        if len(saved) == 2:
            raise RuntimeError("the second detail")
        real(self, *args, **kwargs)

    before = state()
    payload = certificate_payload(vendor_id, cover_payload(), compensation_payload())
    with monkeypatch.context() as patch:
        patch.setattr(VendorInsuranceDetail, "save", second_fails)
        outcome = run_command(CERTIFICATE, payload, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("failed", "internal_error")
    assert audit_entry_of(outcome).error_detail == "RuntimeError"
    # It got as far as the second, and nothing of either is left.
    assert len(set(saved)) == 2
    after = state()
    assert after[0] == before[0]
    for table in ("vendor_insurance_certificate", "vendor_insurance_detail"):
        assert after[1][table] == before[1][table]
    assert len(record_certificate(world.admin, vendor_id, *payload["covers"])) == 2


@pytest.mark.django_db
def test_who_records_a_certificate(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=a certificate is recorded by the roles that record
    insurance today, and by no read-only member;
    fails_when=one of the three is refused or a read-only member is not;
    no_claim=an agent's call is in `test_an_agent_only_proposes`.
    """
    vendor_id = new_vendor(world.admin)
    earlier = registered_commands()[INSURANCE].permission_roles
    assert registered_commands()[CERTIFICATE].permission_roles == earlier
    for role in ROLES:
        before = state()
        payload = certificate_payload(vendor_id)
        response = post_command(clients[role], CERTIFICATE, payload)
        set_company(world.company.id)
        if role == "read_only":
            assert response.status_code == 403
            assert state() == before
            continue
        assert response.status_code == 200, (role, response.content)
        (row_id,) = response.json()["result"]["certificate_ids"]
        detail = VendorInsuranceDetail.objects.get(certificate_id=row_id)
        assert detail.recorded_by_id == world.staff_ids[role]


# --- Criterion 5: what a payload must hold ----------------------------------------


def _refused_requirements() -> list[dict[str, Any]]:
    refused = [
        requirement_payload(certificate_required=False),
        requirement_payload(certificate_required=False, least_total_cents=None),
        requirement_payload(certificate_required=False, least_each_cents=None),
        requirement_payload(least_total_cents=LEAST_EACH - 1),
        requirement_payload(note="DEMO"),
        requirement_payload(company_id=MISSING),
    ]
    for value in (None, 1, "true", ""):
        refused.append(requirement_payload(certificate_required=value))
    for amount in (0, -1, MAX_COVER_CENTS + 1, 1.0, 1.5, "100", True, ""):
        refused.append(
            requirement_payload(least_each_cents=amount, least_total_cents=None)
        )
        refused.append(
            requirement_payload(least_each_cents=None, least_total_cents=amount)
        )
    for field in requirement_payload():
        payload = requirement_payload()
        del payload[field]
        refused.append(payload)
    return refused


def _refused_certificates(vendor_id: UUID) -> list[dict[str, Any]]:
    def of(*covers: dict[str, Any], **fields: Any) -> dict[str, Any]:
        return certificate_payload(vendor_id, *covers, **fields)

    refused = [
        of(covers=[]),
        of(covers=None),
        of(covers=cover_payload()),
        # A kind twice, whether or not the two are alike.
        of(cover_payload(), cover_payload()),
        of(compensation_payload(), compensation_payload(policy_number="DEMO-WC-2")),
        of(cover_payload(), compensation_payload(), cover_payload()),
        # Workers' compensation has no amounts here.
        of(compensation_payload(each_occurrence_cents=1)),
        of(compensation_payload(total_cents=1)),
        of(cover_payload(), compensation_payload(total_cents=1)),
        # The first day after the last.
        of(cover_payload(begins_on="2031-06-02")),
        of(also_insured=["n"] * (MAX_ALSO_INSURED + 1)),
        of(also_insured=None),
        of(also_insured="The First Association"),
        of(note="DEMO"),
        certificate_payload("not-an-id"),
    ]
    for name in ("", "   ", "n" * 201, None, 7):
        refused += [
            of(insured_name=name),
            of(also_insured=[name]),
            of(also_insured=["The First Association", name]),
            of(cover_payload(carrier=name)),
        ]
    for kind in ("umbrella", "General_liability", "", None):
        refused.append(of(cover_payload(kind=kind)))
    for number in ("", "-DEMO", "DEMO_GL", "D" * 41, None, 7):
        refused.append(of(cover_payload(policy_number=number)))
    for day in ("2026-02-31", "today", "", "20260101", 20260101, None):
        refused.append(of(cover_payload(begins_on=day)))
        refused.append(of(cover_payload(expires_on=day)))
    for amount in (0, -1, MAX_COVER_CENTS + 1, 1.0, "100", True):
        refused.append(of(cover_payload(each_occurrence_cents=amount)))
        refused.append(of(cover_payload(total_cents=amount)))
    refused.append(of(cover_payload(note="DEMO")))
    for field in certificate_payload(vendor_id):
        payload = certificate_payload(vendor_id)
        del payload[field]
        refused.append(payload)
    for field in cover_payload():
        cover = cover_payload()
        del cover[field]
        refused.append(of(cover))
    return refused


@pytest.mark.django_db
def test_what_the_two_commands_refuse(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=criterion 5: each payload outside the rules answers 422 and
    writes nothing, and a vendor of another company is not found;
    fails_when=one of them is accepted, answers anything else, or leaves
    anything but its audit entry;
    no_claim=the payloads listed here.
    """
    vendor_id = new_vendor(world.admin)
    refused = [
        *((REQUIRE, payload) for payload in _refused_requirements()),
        *((CERTIFICATE, payload) for payload in _refused_certificates(vendor_id)),
    ]
    before = state()
    audits = AuditEntry.objects.count()
    for command, payload in refused:
        response = post_command(clients["admin"], command, payload)
        assert response.status_code == 422, (command, payload, response.content)
        body = response.json()
        assert (body["outcome"], body["error_code"]) == (
            "rejected_invalid",
            "validation_error",
        ), (command, payload, body)
    set_company(world.company.id)
    assert state() == before
    assert AuditEntry.objects.count() == audits + len(refused)

    for other in (two_companies.b.vendor_id, MISSING):
        response = post_command(
            clients["admin"], CERTIFICATE, certificate_payload(other)
        )
        assert response.status_code == 404, response.content
    set_company(world.company.id)
    assert state() == before


@pytest.mark.django_db
def test_what_the_paper_says_is_recorded(world: World) -> None:
    """protects=criterion 5: a total below the amount for each occurrence is
    recorded as the certificate states it, and so are the edges of the
    rules;
    fails_when=one of these is refused or changed;
    no_claim=the edges listed here.
    """
    vendor_id = new_vendor(world.admin)
    for each, total in (
        (LEAST_TOTAL, LEAST_EACH),
        (1, 1),
        (MAX_COVER_CENTS, MAX_COVER_CENTS),
        (None, None),
        (LEAST_EACH, None),
        (None, LEAST_TOTAL),
    ):
        # A cover of one day begins on the day it ends.
        cover = cover_payload(
            begins_on="2031-06-01", each_occurrence_cents=each, total_cents=total
        )
        names = ["n" * 200] * MAX_ALSO_INSURED
        (row_id,) = record_certificate(
            world.admin, vendor_id, cover, insured_name="n" * 200, also_insured=names
        )
        detail = VendorInsuranceDetail.objects.get(certificate_id=row_id)
        assert (detail.each_occurrence_cents, detail.total_cents) == (each, total)
        assert detail.begins_on == datetime.date(2031, 6, 1)
        assert detail.also_insured == names


# --- Criterion 6: the command before these ----------------------------------------


def test_the_earlier_command_is_the_same_call() -> None:
    """protects=criterion 6: a call of `record_vendor_insurance` that was
    made before this piece is the same call after it, so that loading the
    world's records again replays every line;
    fails_when=a field is added to its payload, taken from it or written
    another way, which changes the hash;
    no_claim=one payload; that a second load executes nothing is held by
    world/tests/test_vendor_records_load.py.
    """
    command = registered_commands()[INSURANCE]
    assert list(command.Payload.model_fields) == [
        "vendor_id",
        "kind",
        "carrier",
        "policy_number",
        "expires_on",
    ]
    assert list(command.Result.model_fields) == ["certificate_id"]
    valid = command.Payload.model_validate(insurance_payload(MISSING))
    assert payload_sha256(valid.model_dump(mode="json")) == EARLIER_CALL


@pytest.mark.django_db
def test_the_earlier_command_writes_no_detail(world: World) -> None:
    """protects=criterion 6: `record_vendor_insurance` writes the one row it
    wrote;
    fails_when=it writes a row of what stands on the certificate, or is
    refused where a requirement stands;
    no_claim=one call.
    """
    hold_to(world.admin)
    vendor_id = new_vendor(world.admin)
    before = state()[1]
    record_insurance(world.admin, vendor_id)
    after = state()[1]
    assert {
        table: count - before[table]
        for table, count in after.items()
        if count != before[table]
    } == {"vendor_insurance_certificate": 1, "command_result": 1}
