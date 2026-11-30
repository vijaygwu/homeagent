"""A questionnaire's return-by day and the lender's contact
(docs/specs/w1-when-it-is-due.md, W1-1 to W1-6, W1-8, W1-9 and the
questionnaire's part of W1-41): the four are taken in with the
questionnaire, stored as they came and never changed; an earlier call of the
command hashes as it did; nothing of the four reaches a model; the two
readings give them; and the questionnaires that are not finished stand by
return-by day.

Every day here is a fixed day. The contact is made up for this project: the
two names are the spec's, every address is at example.com and every phone
number is of the world's kind.
"""

import dataclasses
import datetime
import hashlib
import itertools
import json
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import call_command
from django.db import IntegrityError, ProgrammingError, connection, transaction
from django.test.utils import CaptureQueriesContext

from actions.execute import payload_sha256
from actions.models import CommandResult, Proposal
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
    table_rows,
)
from agents.commands.receive_lender_questionnaire import (
    LATER_FIELDS,
    ReceiveLenderQuestionnairePayload,
)
from agents.datasheet import data_sheet
from agents.models import LenderQuestionnaire
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import (
    QuestionnaireReply,
    QuestionnaireRequest,
    StandInQuestionnaireModel,
    system_texts,
    user_text,
)
from agents.tests.lender_support import (
    LENDER,
    Desk,
    ScriptedQuestionnaireModel,
    build_desk,
    no_draft,
    not_found,
)
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, TwoCompanies, executed, run_command
from conftest import staff_actor as actor_of_staff
from ledger.tests.actors import system_actor
from ledger.tests.books import run_sql
from tenancy.context import set_company
from world import demo
from world.management.commands import load_demo as load_demo_command
from world.questions import KINDS_BY_CODE
from world.tests.loading import read_id_map, read_world, run

Json = dict[str, Any]

RECEIVE = "receive_lender_questionnaire"
LIST = "/api/lender-questionnaires"
# The four names the payload gained, written out here and held to the
# command's own list below.
FOUR = ("return_by", "contact_name", "contact_email", "contact_phone")
# The five a questionnaire always had, in the payload's order.
FIVE = ("association_id", "unit_id", "lender_name", "received_date", "questions")
# A day and a contact, as a form would send them. The address has capital
# letters: it is stored as it was typed.
DAY = "2025-03-26"
NAME = "Marlow Quince"
EMAIL = "Marlow.Quince@Example.com"
PHONE = "555-0147"
GIVEN: Json = {
    "return_by": DAY,
    "contact_name": NAME,
    "contact_email": EMAIL,
    "contact_phone": PHONE,
}
# A question the stand-in answers from a figure, so that a draft of it is a
# proposal that waits.
RESERVE_CASH = KINDS_BY_CODE["F01"].wordings[0]
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000f1")
REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def desk(world: World) -> Desk:
    return build_desk(world)


def refused(outcome: Any) -> tuple[str, str | None]:
    return (outcome.outcome, outcome.error_code)


def stored_four(
    questionnaire_id: UUID | str, using: str = "default"
) -> tuple[Any, ...]:
    """The four columns of one questionnaire, as the database holds them."""
    ((*four,),) = run_sql(
        "SELECT return_by, contact_name, contact_email, contact_phone "
        "FROM lender_questionnaire WHERE id = %s",
        [questionnaire_id],
        using,
    )
    return tuple(four)


def listed(client: ApiClient, **query: Any) -> Any:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    return response.json()


def detail(client: ApiClient, questionnaire_id: UUID | str) -> Any:
    response = client.get(f"{LIST}/{questionnaire_id}")
    assert response.status_code == 200, response.content
    return response.json()


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def test_the_four_names_are_the_commands_own() -> None:
    """protects=the four names this file writes out are the ones the
    payload leaves out of its dump when they are not given;
    fails_when=the command's list gains or loses a name and this file does
    not follow;
    no_claim=the names alone.
    """
    assert LATER_FIELDS == FOUR
    assert tuple(ReceiveLenderQuestionnairePayload.model_fields) == (*FIVE, *FOUR)


# --- W1-1: stored as they came --------------------------------------------------------


@pytest.mark.django_db
def test_the_four_are_stored_as_they_came(desk: Desk) -> None:
    """protects=W1-1: a return-by day and a lender's contact are stored as
    they were sent, each alone or with the others, and the five a
    questionnaire always had are stored as before;
    fails_when=a text is stored with the white space of its two ends or
    with anything inside it changed, the email address is put in lower
    case, a field that was not sent is stored as anything but null, or a
    field that was sent is lost;
    no_claim=one association; the sixteen ways of sending some of the
    four, and no other value of each than the one here.
    """
    questions = ["How many units are in the project?", "Is it in a flood zone?"]
    sent: Json = {
        "return_by": f" {DAY} ",
        "contact_name": "  Marlow   Quince \n",
        "contact_email": f"\t{EMAIL} ",
        "contact_phone": f" {PHONE}  ext. 12 ",
    }
    # As stored: the white space at the two ends removed, and nothing
    # inside changed, the address's capital letters among it.
    kept: Json = {
        "return_by": datetime.date(2025, 3, 26),
        "contact_name": "Marlow   Quince",
        "contact_email": "Marlow.Quince@Example.com",
        "contact_phone": "555-0147  ext. 12",
    }
    assert kept["contact_email"] != kept["contact_email"].lower()

    seen = 0
    for size in range(len(FOUR) + 1):
        for names in itertools.combinations(FOUR, size):
            seen += 1
            before = table_counts()
            outcome = run_command(
                RECEIVE,
                desk.payload(
                    questions,
                    lender_name="  Tessway Mortgage ",
                    **{name: sent[name] for name in names},
                ),
                desk.admin,
            )
            assert outcome.outcome == "executed" and outcome.result is not None, names
            questionnaire_id = outcome.result["questionnaire_id"]
            assert stored_four(questionnaire_id) == tuple(
                kept[name] if name in names else None for name in FOUR
            ), names
            stored = LenderQuestionnaire.objects.get(pk=questionnaire_id)
            assert (
                stored.lender_name,
                stored.received_date,
                stored.questions,
                stored.association_id,
                stored.unit_id,
                stored.received_by_type,
                stored.received_by_id,
            ) == (
                "Tessway Mortgage",
                datetime.date(2025, 2, 10),
                questions,
                desk.association_id,
                desk.unit_ids[0],
                "staff",
                desk.admin.id,
            ), names
            assert table_counts() == {
                **before,
                "lender_questionnaire": before["lender_questionnaire"] + 1,
                "command_result": before["command_result"] + 1,
                "audit_entry": before["audit_entry"] + 1,
            }, names
    # None, each alone, each pair, each three and all four.
    assert seen == 16


# --- W1-2: payload rules ----------------------------------------------------------------


def _address(length: int) -> str:
    """An address at example.com of that many characters."""
    domain = "@example.com"
    return "a" * (length - len(domain)) + domain


def _phone(length: int) -> str:
    """A phone number of the world's kind, drawn out to that length."""
    return PHONE.ljust(length, "0")


@pytest.mark.django_db
def test_payload_rules_of_the_four(desk: Desk) -> None:
    """protects=W1-2: each of the four is held to its rule by the payload,
    and a call outside a rule stores nothing but its audit entry;
    fails_when=a return-by day that is no day, a time or a number is
    taken; an empty contact name or one of 201 characters, an address that
    is empty, of 321 characters or no address, an empty phone number or
    one of 41, or a field that is not the command's is taken; the field is
    not named in the refusal; a name of 200, an address of 320 or a phone
    number of 40 is refused; or a return-by day before the day received is
    refused;
    no_claim=the values tried here; that the database refuses the same
    lengths is W1-5's.
    """
    assert len(_address(320)) == 320 and len(_phone(40)) == 40
    refusals: list[tuple[str, Json, str]] = [
        ("a day that is none", {"return_by": "2025-02-30"}, "return_by: "),
        ("a time", {"return_by": "2025-03-26T10:00:00"}, "return_by: date_format"),
        ("a number", {"return_by": 20250326}, "return_by: date_format"),
        ("an empty name", {"contact_name": ""}, "contact_name: string_too_short"),
        ("a name of spaces", {"contact_name": "  "}, "contact_name: string_too_short"),
        (
            "a name of 201",
            {"contact_name": "N" * 201},
            "contact_name: string_too_long",
        ),
        ("an empty address", {"contact_email": ""}, "contact_email: string_too_short"),
        (
            "an address of 321",
            {"contact_email": _address(321)},
            "contact_email: string_too_long",
        ),
        (
            "no address",
            {"contact_email": "marlow.quince at example.com"},
            "contact_email: email_invalid",
        ),
        ("an empty phone", {"contact_phone": ""}, "contact_phone: string_too_short"),
        (
            "a phone of 41",
            {"contact_phone": _phone(41)},
            "contact_phone: string_too_long",
        ),
        (
            "a field that is not the command's",
            {"contact_fax": PHONE},
            "contact_fax: extra_forbidden",
        ),
    ]
    for label, parts, error in refusals:
        before = table_counts()
        outcome = run_command(RECEIVE, desk.payload(**GIVEN | parts), desk.admin)
        assert refused(outcome) == ("rejected_invalid", "validation_error"), label
        assert f"payload.{error}" in (outcome.detail or ""), (label, outcome.detail)
        # Nothing but the one audit entry.
        assert table_counts() == {
            **before,
            "audit_entry": before["audit_entry"] + 1,
        }, label
    # Over HTTP such a call answers 422, and the page reads the field.
    invalid = post_command(
        desk.world.client("manager"),
        RECEIVE,
        desk.payload(contact_email="marlow.quince at example.com"),
    )
    assert (invalid.status_code, invalid.json()["error_code"]) == (
        422,
        "validation_error",
    )
    assert "payload.contact_email: email_invalid" in invalid.json()["detail"]

    # The most each allows.
    most = executed(
        RECEIVE,
        desk.payload(
            contact_name="N" * 200,
            contact_email=_address(320),
            contact_phone=_phone(40),
        ),
        desk.admin,
    )
    assert stored_four(most["questionnaire_id"]) == (
        None,
        "N" * 200,
        _address(320),
        _phone(40),
    )
    # A form can arrive after the day it names: nothing compares the two
    # days, and the day is stored as it came.
    late = executed(
        RECEIVE,
        desk.payload(received_date="2025-02-10", return_by="2025-02-01"),
        desk.admin,
    )
    assert stored_four(late["questionnaire_id"])[0] == datetime.date(2025, 2, 1)


# --- W1-3: who may call -----------------------------------------------------------------


@pytest.mark.django_db
def test_who_may_take_one_in(desk: Desk) -> None:
    """protects=W1-3: the four fields change nothing of who may take a
    questionnaire in;
    fails_when=`admin`, `manager` or `accountant` is refused a call that
    holds the four, `read_only` is let through, or the system actor is
    refused;
    no_claim=an agent's call, which follows the level set, as for every
    command that moves no money.
    """
    payload = desk.payload(**GIVEN)
    for role in ROLES:
        outcome = run_command(RECEIVE, payload, desk.world.actors[role])
        if role == "read_only":
            assert refused(outcome) == ("denied_permission", "forbidden")
            continue
        assert outcome.outcome == "executed" and outcome.result is not None, role
        assert stored_four(outcome.result["questionnaire_id"]) == (
            datetime.date(2025, 3, 26),
            NAME,
            EMAIL,
            PHONE,
        ), role
        row = LenderQuestionnaire.objects.get(pk=outcome.result["questionnaire_id"])
        assert (row.received_by_type, row.received_by_id) == (
            "staff",
            desk.world.actors[role].id,
        )
    by_system = run_command(RECEIVE, payload, system_actor(desk.company_id))
    assert by_system.outcome == "executed" and by_system.result is not None
    row = LenderQuestionnaire.objects.get(pk=by_system.result["questionnaire_id"])
    assert (row.received_by_type, row.received_by_id) == ("system", None)
    assert row.contact_email == EMAIL
    response = post_command(desk.world.client("read_only"), RECEIVE, payload)
    assert response.status_code == 403


# --- W1-4: an earlier call's stored hash ----------------------------------------------


@pytest.mark.django_db
def test_an_earlier_calls_hash_is_as_it_was(desk: Desk) -> None:
    """protects=W1-4 and the money path's replay: a call of the command
    that sends none of the four is stored and hashed as it was before the
    payload gained them, so a call made before still replays under its key;
    fails_when=the dump of a five-field payload holds a sixth name, its
    hash is not the SHA-256 of the five-field text written out here, a null
    is another call than a field left out, the same five under a key is
    not a replay or writes an audit entry, a call with a return-by day
    under that key is carried out, an audit entry or a proposal of a call
    with none of the four names one of them, one of a call with all four
    lacks one, or the request's schema loses one of the four or asks for
    one;
    no_claim=the schema of what the payload writes out, which is a bare
    object and is held by nothing; one home and two questions.
    """
    questions = ["How many units are in the project?", "Is it in a flood zone?"]
    five = desk.payload(questions)
    assert tuple(five) == FIVE
    dumped = ReceiveLenderQuestionnairePayload.model_validate(five).model_dump(
        mode="json"
    )
    # Exactly the five names, and the text they hash to, written out by
    # hand in the order the hash sorts them.
    assert tuple(dumped) == FIVE
    canonical = (
        f'{{"association_id":"{desk.association_id}",'
        '"lender_name":"Larkmoor Home Loans",'
        '"questions":["How many units are in the project?",'
        '"Is it in a flood zone?"],'
        '"received_date":"2025-02-10",'
        f'"unit_id":"{desk.unit_ids[0]}"}}'
    )
    expected = hashlib.sha256(canonical.encode()).hexdigest()
    assert payload_sha256(dumped) == expected
    # A field sent as null is the same call as one that leaves it out.
    nulls = {**five, **dict.fromkeys(FOUR)}
    assert (
        ReceiveLenderQuestionnairePayload.model_validate(nulls).model_dump(mode="json")
        == dumped
    )
    # A field that is given is in the dump, with the five before it.
    whole = ReceiveLenderQuestionnairePayload.model_validate({**five, **GIVEN})
    assert whole.model_dump(mode="json") == {**dumped, **GIVEN}
    for name in FOUR:
        alone = ReceiveLenderQuestionnairePayload.model_validate(
            {**five, name: GIVEN[name]}
        )
        assert alone.model_dump(mode="json") == {**dumped, name: GIVEN[name]}, name

    # A call under a key, as one made before this piece.
    key = "earlier:lender:1"
    first = run_command(RECEIVE, five, desk.admin, key)
    assert first.outcome == "executed" and first.result is not None
    assert first.replayed is False
    stored = CommandResult.objects.get(idempotency_key=key)
    assert stored.payload_sha256 == expected
    assert audit_entry_of(first).payload == dumped
    entries = AuditEntry.objects.count()
    questionnaires = LenderQuestionnaire.objects.count()
    # Made again with the same five, and with the four sent as null: a
    # replay each time, which writes nothing.
    for again in (five, nulls):
        replay = run_command(RECEIVE, again, desk.admin, key)
        assert (replay.outcome, replay.replayed) == ("executed", True)
        assert replay.result == first.result
        assert replay.audit_id == first.audit_id
    assert AuditEntry.objects.count() == entries
    assert LenderQuestionnaire.objects.count() == questionnaires
    # With a return-by day it is another call, and the key holds the first.
    other = run_command(RECEIVE, {**five, "return_by": DAY}, desk.admin, key)
    assert refused(other) == ("rejected_invalid", "key_reuse_mismatch")
    assert LenderQuestionnaire.objects.count() == questionnaires
    assert AuditEntry.objects.count() == entries + 1
    assert CommandResult.objects.get(idempotency_key=key).payload_sha256 == expected

    # What is stored of a call: its audit entry and, for an agent's call,
    # its proposal. With none of the four neither names one; with all four
    # both hold all four.
    with_four = run_command(RECEIVE, {**five, **GIVEN}, desk.admin)
    assert with_four.outcome == "executed"
    assert audit_entry_of(with_four).payload == {**dumped, **GIVEN}
    proposals = {}
    for label, payload in (("none", five), ("four", {**five, **GIVEN})):
        proposed = run_command(RECEIVE, payload, desk.agent)
        assert proposed.outcome == "proposed" and proposed.result is not None, label
        proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
        proposals[label] = proposal
        entry = audit_entry_of(proposed).payload
        assert proposal.payload == entry, label
        assert (set(FOUR) & set(entry)) == (set() if label == "none" else set(FOUR))
    assert proposals["none"].payload == dumped
    assert proposals["four"].payload == {**dumped, **GIVEN}
    # An approval validates the stored payload and dumps it the same way:
    # each proposal is carried out as it was proposed.
    for label, wanted in (
        ("none", (None, None, None, None)),
        ("four", (datetime.date(2025, 3, 26), NAME, EMAIL, PHONE)),
    ):
        approved = executed(
            "approve_proposal",
            {"proposal_id": str(proposals[label].id)},
            desk.world.actors["manager"],
        )
        assert stored_four(approved["result"]["questionnaire_id"]) == wanted, label

    # The schema a request is read by: the four are names of the payload,
    # each optional, and the five are asked for as before.
    schema = json.loads((REPO_ROOT / "web" / "openapi.json").read_bytes())
    payload_schema = schema["components"]["schemas"][
        "ReceiveLenderQuestionnairePayload"
    ]
    assert sorted(payload_schema["properties"]) == sorted((*FIVE, *FOUR))
    assert sorted(payload_schema["required"]) == sorted(FIVE)
    assert payload_schema["additionalProperties"] is False


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first, as
    agents/tests/test_lender_demo.py has them: step 1 then generates the
    world of seed 1 at the small scale."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.command == "generate_world"
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(load_demo_command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


@pytest.mark.django_db
def test_the_demos_two_keys_hash_as_they_did(tmp_path: Path, small_demo: None) -> None:
    """protects=W1-4 and hosting rule 4: the demo's 53rd step replays on a
    copy that holds it, since what it stored under `demo:lender:1` and
    `demo:lender:2` hashes as it did before the payload gained four fields;
    fails_when=the hash stored for either key is not the SHA-256 of the
    five-field text written out here, or `seed_lender_questionnaires` run
    a second time executes a command;
    no_claim=the small world of seed 1, loaded through the close of
    January 2025 of `assoc-001` and no further; the whole demo, with its
    62 steps, is agents/tests/test_return_by_demo.py's and the production
    check's.
    """
    folder = tmp_path / "world"
    # The demo's first six steps: the world, January of assoc-001 replayed,
    # its budget adopted, the month reconciled and closed. So the step's
    # first questionnaire has a closed month to be drafted as of.
    assert [step.command for step in demo.DEMO_STEPS[:6]] == [
        "generate_world",
        "load_world",
        "replay_events",
        "adopt_world_budget",
        "reconcile_month",
        "close_month",
    ]
    assert run("load_demo", folder, "--steps", "6").exit_code == 0
    assert demo.DEMO_STEPS[52].command == "seed_lender_questionnaires"

    first_run = run("seed_lender_questionnaires", folder)
    assert first_run.exit_code == 0, first_run.output
    entries = demo.audit_entry_count(folder)
    second_run = run("seed_lender_questionnaires", folder)
    assert second_run.exit_code == 0, second_run.output
    # The second run executed nothing: a replay writes no audit entry.
    assert demo.audit_entry_count(folder) == entries

    world, ids = read_world(folder), read_id_map(folder)
    set_company(UUID(ids["company"]))
    assert LenderQuestionnaire.objects.count() == 2
    for number, association in ((1, "assoc-001"), (2, "assoc-002")):
        first_home = min(
            unit["key"] for unit in world["units"] if unit["association"] == association
        )
        # The five fields, in the order the hash sorts them, with the five
        # questions the step sends written out.
        canonical = (
            f'{{"association_id":"{ids["associations"][association]}",'
            '"lender_name":"Larkmoor Home Loans",'
            '"questions":['
            '"What is the balance of the reserve account, in dollars?",'
            '"How many units are more than 60 days past due on assessments?",'
            '"How many units are owner-occupied?",'
            '"What amount, in dollars, is past due on the subject unit?",'
            '"Is the association a party to any pending litigation?"],'
            '"received_date":"2025-03-10",'
            f'"unit_id":"{ids["units"][first_home]}"}}'
        )
        stored = CommandResult.objects.get(idempotency_key=f"demo:lender:{number}")
        assert stored.command_name == RECEIVE
        assert stored.payload_sha256 == hashlib.sha256(canonical.encode()).hexdigest()
        assert stored.result is not None
        assert stored_four(stored.result["questionnaire_id"]) == (None,) * 4


# --- W1-5: never changed ----------------------------------------------------------------


def _owner_questionnaire() -> UUID:
    """A company with one questionnaire that holds all four, written through
    the owner alias, which the fixtures' uncommitted rows are invisible
    to."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Return-by Management')",
        [OWNER_COMPANY],
        "owner",
    )
    ((association_id,),) = run_sql(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Return-by Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
        "owner",
    )
    ((unit_id,),) = run_sql(
        "INSERT INTO unit (company_id, association_id, label, street, city, "
        "postal_code) VALUES (%s, %s, '1', '1 Owner Way', 'Springfield', '00000') "
        "RETURNING id",
        [OWNER_COMPANY, association_id],
        "owner",
    )
    return _insert(_row(OWNER_COMPANY, association_id, unit_id, **GIVEN), "owner")


def _row(company_id: UUID, association_id: UUID, unit_id: UUID, **columns: Any) -> Json:
    """A questionnaire's row as raw SQL writes it."""
    return {
        "company_id": company_id,
        "association_id": association_id,
        "unit_id": unit_id,
        "lender_name": "Tessway Mortgage",
        "received_date": "2025-02-10",
        "questions": json.dumps(["How many units are in the project?"]),
        "received_by_type": "system",
        "received_by_id": None,
        **columns,
    }


def _insert(row: Json, using: str = "default") -> UUID:
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO lender_questionnaire ({columns}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    inserted: UUID = row_id
    return inserted


# What an update of each of the four would set.
CHANGES = (
    ("return_by", "DATE '2025-04-01'"),
    ("contact_name", "'Ines Calloway'"),
    ("contact_email", "'ines.calloway@example.com'"),
    ("contact_phone", "'555-0163'"),
)


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_four_columns_cannot_be_changed(two_companies: TwoCompanies) -> None:
    """protects=W1-5 and questionnaire rule 1: a return-by day and a
    contact are never changed once stored, and the database holds each
    text to its length;
    fails_when=the app role or the owner role can update one of the four
    columns or delete a questionnaire that holds them, the app role can
    truncate the table, or a row with an empty contact name, one of 201
    characters, an address of 321 or a phone number of 41 is taken;
    no_claim=the owner role's `TRUNCATE`, which
    agents/tests/test_lender_tables.py holds in a test that inserts no row;
    the owner role can still drop a trigger or a check.
    """
    a = two_companies.a
    set_company(a.id)
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    # A questionnaire of company A that holds all four, beside the
    # fixture's, which holds none.
    with_four = _insert(_row(a.id, a.association_ids[1], a.unit_ids[1], **GIVEN))
    assert stored_four(with_four) == (datetime.date(2025, 3, 26), NAME, EMAIL, PHONE)
    assert stored_four(a.questionnaire_id) == (None,) * 4
    stored = run_sql("SELECT * FROM lender_questionnaire ORDER BY id")
    assert len(stored) == 2

    # The app role: an update of each of the four, to a value and to null,
    # a delete and a truncate.
    attempts = [
        *(
            f"UPDATE lender_questionnaire SET {column} = {value}"
            for column, value in CHANGES
        ),
        *(f"UPDATE lender_questionnaire SET {column} = NULL" for column, _ in CHANGES),
        "DELETE FROM lender_questionnaire",
        "TRUNCATE lender_questionnaire",
        "TRUNCATE lender_questionnaire CASCADE",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        LenderQuestionnaire.objects.update(return_by=None)
    assert run_sql("SELECT * FROM lender_questionnaire ORDER BY id") == stored

    # The owner role, which holds every privilege, is refused by the
    # table's trigger: an update of each of the four and a delete.
    owned = _owner_questionnaire()
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    owner_stored = run_sql("SELECT * FROM lender_questionnaire", using="owner")
    assert len(owner_stored) == 1
    assert stored_four(owned, "owner") == (
        datetime.date(2025, 3, 26),
        NAME,
        EMAIL,
        PHONE,
    )
    for sql in (
        *(
            f"UPDATE lender_questionnaire SET {column} = {value} WHERE id = %s"
            for column, value in CHANGES
        ),
        *(
            f"UPDATE lender_questionnaire SET {column} = NULL WHERE id = %s"
            for column, _ in CHANGES
        ),
        "DELETE FROM lender_questionnaire WHERE id = %s",
    ):
        with (
            pytest.raises(
                ProgrammingError, match="lender_questionnaire is append-only"
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [owned], "owner")
    assert run_sql("SELECT * FROM lender_questionnaire", using="owner") == owner_stored

    # The lengths, by the database: each by its named check.
    checks: list[tuple[str, Json]] = [
        ("lender_questionnaire_contact_name_check", {"contact_name": ""}),
        ("lender_questionnaire_contact_name_check", {"contact_name": "N" * 201}),
        ("lender_questionnaire_contact_email_check", {"contact_email": ""}),
        (
            "lender_questionnaire_contact_email_check",
            {"contact_email": _address(321)},
        ),
        ("lender_questionnaire_contact_phone_check", {"contact_phone": ""}),
        ("lender_questionnaire_contact_phone_check", {"contact_phone": _phone(41)}),
    ]
    for constraint, columns in checks:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            _insert(_row(a.id, a.association_ids[1], a.unit_ids[1], **columns))
        assert _constraint(error.value) == constraint, columns
    # The most each allows is taken, and so is a row that names none.
    longest = _insert(
        _row(
            a.id,
            a.association_ids[1],
            a.unit_ids[1],
            contact_name="N" * 200,
            contact_email=_address(320),
            contact_phone=_phone(40),
        )
    )
    assert stored_four(longest) == (None, "N" * 200, _address(320), _phone(40))
    assert len(run_sql("SELECT id FROM lender_questionnaire")) == 3


# --- W1-6: nothing of them is sent to a model ---------------------------------------


class KeepingStandIn(StandInQuestionnaireModel):
    """A model in the stand-in's place: it keeps the request it is handed
    and then answers as the stand-in does."""

    def __init__(self) -> None:
        self.requests: list[QuestionnaireRequest] = []

    def answer(self, request: QuestionnaireRequest) -> QuestionnaireReply:
        self.requests.append(request)
        return super().answer(request)


def _holds(text: str, needles: tuple[str, ...]) -> list[str]:
    """The needles a text holds, whatever the case of either."""
    lowered = text.lower()
    return [needle for needle in needles if needle.lower() in lowered]


@pytest.mark.django_db
def test_nothing_of_the_day_or_the_contact_reaches_a_model(desk: Desk) -> None:
    """protects=W1-6 and questionnaire rule 5: neither the return-by day
    nor the lender's contact is sent to a model, put on the data sheet,
    stored with a draft or carried by the proposal's thing on Work;
    fails_when=the request of a questionnaire that holds the four differs
    from the request of one beside it that holds none, the request gains a
    field, or one of the four texts stands in the system prompt, in the
    user message, in a figure of the data sheet, in the draft's row, in
    the proposal's payload or in the thing of the proposal's item;
    no_claim=the stand-in's answers, and one home with two questions; the
    two requests differ in `purpose`, which names the questionnaire and is
    sent to no model: they are held equal in every other field and in
    every text built from them. The item's `due` holds the day by design
    (W1-21), and is not the thing.
    """
    # Four texts that stand nowhere else in the desk's world.
    texts = ("2031-07-19", "Ines Calloway", "Ines.Calloway@Example.com", "555-0163")
    questions = [RESERVE_CASH, "Is the project in a flood zone?"]
    with_four = desk.take_in(
        questions,
        return_by=texts[0],
        contact_name=texts[1],
        contact_email=texts[2],
        contact_phone=texts[3],
    )
    without = desk.take_in(questions)
    assert stored_four(with_four) == (datetime.date(2031, 7, 19), *texts[1:])
    assert stored_four(without) == (None,) * 4

    model = KeepingStandIn()
    done = draft_questionnaires(desk.company_id, [with_four, without], model)
    assert len(done) == 2 and len(model.requests) == 2
    of_four, of_none = model.requests

    # The request has the seven fields it had, read from the class.
    assert [field.name for field in dataclasses.fields(QuestionnaireRequest)] == [
        "prompt",
        "documents",
        "figures",
        "lender_name",
        "unit_label",
        "questions",
        "purpose",
    ]
    # The two requests are equal, but for the purpose, which names the
    # questionnaire for the spend ledger and is sent to no model.
    assert of_four.purpose == {"questionnaire": str(with_four)}
    assert of_none.purpose == {"questionnaire": str(without)}
    assert dataclasses.replace(of_four, purpose={}) == dataclasses.replace(
        of_none, purpose={}
    )
    assert system_texts(of_four) == system_texts(of_none)
    assert user_text(of_four) == user_text(of_none)

    # None of the four texts stands in what is sent.
    for sent in (*system_texts(of_four), user_text(of_four)):
        assert _holds(sent, texts) == []
    # Nor in a figure of the data sheet for that home.
    figures = data_sheet(desk.association_id, desk.unit_ids[0], desk.period())
    assert len(figures) >= 19
    for figure in figures:
        assert _holds(json.dumps(dataclasses.asdict(figure)), texts) == [], figure
    assert tuple(figures) == of_four.figures
    # Nor in the draft's row, nor in the proposal's payload.
    draft = desk.draft_of(with_four)
    proposal = desk.proposal_of(with_four)
    assert draft is not None and proposal is not None
    assert proposal.status == "pending"
    ((*row,),) = run_sql(
        "SELECT * FROM questionnaire_draft WHERE questionnaire_id = %s", [with_four]
    )
    assert len(row) >= 16
    assert _holds(json.dumps(row, default=str), texts) == []
    assert _holds(json.dumps(proposal.payload), texts) == []
    # Nor in the thing the proposal's item carries on Work.
    queue = desk.world.client("manager").get("/api/work/queue", {"scope": "all"})
    assert queue.status_code == 200, queue.content
    proposals = next(
        kind["items"] for kind in queue.json()["kinds"] if kind["kind"] == "proposal"
    )
    items = [
        item
        for item in proposals
        if item["target"]["questionnaire_id"] == str(with_four)
    ]
    assert len(items) == 1
    thing = items[0]["thing"]
    assert thing is not None and thing["name"] == LENDER
    assert _holds(json.dumps(thing), texts) == []
    # The check sees a text that is there, whatever its case.
    assert _holds("x ines.calloway@example.com y", texts) == [texts[2]]


# --- W1-8: the readings ------------------------------------------------------------------


@pytest.mark.django_db
def test_the_readings_give_the_day_and_the_contact(
    desk: Desk, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=W1-8: the list gives each questionnaire's return-by day,
    and one questionnaire its day and its own contact, as stored, to every
    staff role of its company and to nobody else;
    fails_when=an item lacks `return_by` or holds another questionnaire's,
    a questionnaire's `contact` is not its own row's three values, a
    contact with a name alone reads anything but that name and two nulls,
    a role is refused, a request with no session is answered, a
    questionnaire of another company is found or its day or contact
    stands in an answer of this company, or a reading changes a row;
    no_claim=three questionnaires of one lender for one home, and one of
    the other company.
    """
    world = desk.world
    # Three of one lender for one home: all four, a name alone, and none.
    whole = desk.take_in(["Whole?"], **GIVEN)
    name_alone = desk.take_in(["A name alone?"], contact_name="Ines Calloway")
    bare = desk.take_in(["None?"])
    # Company B takes one in with a day and a contact of its own.
    b = two_companies.b
    set_company(b.id)
    theirs = executed(
        RECEIVE,
        {
            "association_id": str(b.association_ids[1]),
            "unit_id": str(b.unit_ids[1]),
            "lender_name": "Tessway Mortgage",
            "received_date": "2025-02-11",
            "questions": ["Theirs?"],
            "return_by": "2025-04-17",
            "contact_name": "Ines Calloway of Birch",
            "contact_email": "birch.contact@example.com",
            "contact_phone": "555-0199",
        },
        actor_of_staff(b.admin_id),
    )["questionnaire_id"]
    b_texts = ("2025-04-17", "of Birch", "birch.contact@example.com", "555-0199")
    set_company(world.company.id)

    assert api_client.get(LIST).status_code == 401
    assert api_client.get(f"{LIST}/{whole}").status_code == 401
    # Signed in before the rows are read: a sign-in writes its own row.
    clients = {role: world.client(role) for role in ROLES}
    set_company(world.company.id)
    counts, rows = table_counts(), table_rows()
    entries = AuditEntry.objects.count()
    for role, client in clients.items():
        page = listed(client)
        by_id = {item["id"]: item for item in page["items"]}
        assert {
            questionnaire_id: by_id[str(questionnaire_id)]["return_by"]
            for questionnaire_id in (whole, name_alone, bare)
        } == {whole: DAY, name_alone: None, bare: None}, role
        # The fixture's own, taken in with the five alone.
        assert by_id[str(world.company.questionnaire_id)]["return_by"] is None
        assert all("contact" not in item for item in page["items"])
        assert list(page["items"][0])[:3] == ["id", "received_date", "return_by"]

        one = detail(client, whole)
        assert (one["return_by"], one["contact"]) == (
            DAY,
            {"name": NAME, "email": EMAIL, "phone": PHONE},
        ), role
        named = detail(client, name_alone)
        assert (named["return_by"], named["contact"]) == (
            None,
            {"name": "Ines Calloway", "email": None, "phone": None},
        ), role
        for questionnaire_id in (bare, world.company.questionnaire_id):
            none = detail(client, questionnaire_id)
            assert (none["return_by"], none["contact"]) == (
                None,
                {"name": None, "email": None, "phone": None},
            ), role
        # Another company's questionnaire is not found, and nothing of its
        # day or its contact is in an answer of this company.
        assert client.get(f"{LIST}/{theirs}").status_code == 404
        answers = [page, one, named]
        for status in ("waiting", "new", "finalized"):
            answers.append(listed(client, status=status))
        for answer in answers:
            assert str(theirs) not in json.dumps(answer)
            assert _holds(json.dumps(answer), b_texts) == []
    # Neither reading changed a row.
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries

    # Company B reads its own, and nothing of company A.
    client_b = ApiClient()
    assert client_b.login(b.admin_email).status_code == 200
    own = detail(client_b, theirs)
    assert (own["return_by"], own["contact"]) == (
        "2025-04-17",
        {
            "name": "Ines Calloway of Birch",
            "email": "birch.contact@example.com",
            "phone": "555-0199",
        },
    )
    assert client_b.get(f"{LIST}/{whole}").status_code == 404
    assert _holds(json.dumps(listed(client_b)), (NAME, EMAIL, PHONE, DAY)) == []


# --- W1-9: the order of the questionnaires -------------------------------------------


def _ids(page: Any) -> list[str]:
    return [item["id"] for item in page["items"]]


def _paged(client: ApiClient, size: int, **query: Any) -> list[str]:
    """The ids of every page of the list, `size` questionnaires to a page,
    following each cursor."""
    seen: list[str] = []
    cursor = None
    for _ in range(200):
        asked = dict(query, limit=size)
        if cursor is not None:
            asked["cursor"] = cursor
        page = listed(client, **asked)
        assert len(page["items"]) <= size
        seen += _ids(page)
        cursor = page["next_cursor"]
        if cursor is None:
            return seen
    raise AssertionError("the list did not end")


def _in_each_state(desk: Desk, days: dict[str, str | None]) -> dict[str, UUID]:
    """Questionnaires taken in in the order of `days`, each named for its
    state by its first letter: `n` new, `d` drafted with a proposal that
    waits, `p` one whose draft needs a person, `f` finalized. Each holds
    the return-by day its name is given, or none."""
    made: dict[str, UUID] = {}
    for name, day in days.items():
        parts: Json = {} if day is None else {"return_by": day}
        question = RESERVE_CASH if name.startswith("d") else f"{name}?"
        made[name] = desk.take_in([question], **parts)
    draft_questionnaires(
        desk.company_id,
        [made[name] for name in made if name.startswith("d")],
        StandInQuestionnaireModel(),
    )
    draft_questionnaires(
        desk.company_id,
        [made[name] for name in made if name.startswith("p")],
        ScriptedQuestionnaireModel(no_draft("refused")),
    )
    for name, questionnaire_id in made.items():
        if name.startswith("f"):
            assert desk.finalize(questionnaire_id, [not_found(1)]).outcome == "executed"
    return made


@pytest.mark.django_db
def test_what_is_to_return_first_stands_first(desk: Desk) -> None:
    """protects=W1-9 and work rule 6: under `waiting` and under each
    status of a questionnaire that is not finished, the one to return
    first stands first, those with no return-by day after all that have
    one, and every other list stands as it stood;
    fails_when=a questionnaire with no day stands before one with a day,
    a later day before an earlier one, two of one day or two with none in
    another order than the one taken in last first, the list with no
    status or under `finalized` is put by return-by day, a page of one or
    of two gives a questionnaire twice or misses one, a cursor of the one
    order is taken by the other, a page of fifty sends more statements
    than a page of two, or a list none of whose questionnaires holds a day
    stands in another order than it stood;
    no_claim=six questionnaires that are not finished and three finalized
    ones, all taken in in one transaction, so that the time each was taken
    in is one and the ids part them, as they do in the list's other tests;
    then fifty more for the count of statements.
    """
    world = desk.world
    client = world.client("read_only")
    fixture = str(world.company.questionnaire_id)

    # With no questionnaire holding a day every list is in the order it
    # had: the one taken in last first. Tried first, and taken back.
    savepoint = transaction.savepoint_create()
    plain = _in_each_state(
        desk, {"n1": None, "d1": None, "p1": None, "f1": None, "n2": None, "d2": None}
    )
    newest_first = [str(plain[name]) for name in ("d2", "n2", "f1", "p1", "d1", "n1")]
    assert _ids(listed(client)) == [*newest_first, fixture]
    assert _ids(listed(client, status="waiting")) == [
        str(plain[name]) for name in ("d2", "n2", "p1", "d1", "n1")
    ]
    assert _ids(listed(client, status="new")) == [str(plain["n2"]), str(plain["n1"])]
    assert _ids(listed(client, status="drafted")) == [
        str(plain["d2"]),
        str(plain["d1"]),
    ]
    assert _ids(listed(client, status="needs_person")) == [str(plain["p1"])]
    assert _ids(listed(client, status="finalized")) == [str(plain["f1"]), fixture]
    assert _paged(client, 1, status="waiting") == _ids(listed(client, status="waiting"))
    transaction.savepoint_rollback(savepoint)
    assert _ids(listed(client)) == [fixture]

    # Six that are not finished: three with days, two of them with one
    # day, and three with none. Those with a day are taken in first, and
    # the earliest day is neither the first nor the last of them, so that
    # no order by the time taken in or by the id gives the order by day.
    # Two finalized ones hold days as well, the earlier day taken in first.
    made = _in_each_state(
        desk,
        {
            "n_day": "2025-03-25",
            "d_day": "2025-03-20",
            "p_day": "2025-03-25",
            "f_early": "2025-03-01",
            "n_none": None,
            "d_none": None,
            "p_none": None,
            "f_late": "2025-04-01",
        },
    )
    ids = {name: str(questionnaire_id) for name, questionnaire_id in made.items()}
    due_first = ["d_day", "p_day", "n_day", "p_none", "d_none", "n_none"]

    waiting = listed(client, status="waiting")
    assert waiting["next_cursor"] is None
    assert [
        (item["id"], item["return_by"], item["status"]) for item in waiting["items"]
    ] == [
        (ids["d_day"], "2025-03-20", "drafted"),
        # Two of one day: the one taken in last first.
        (ids["p_day"], "2025-03-25", "needs_person"),
        (ids["n_day"], "2025-03-25", "new"),
        # Those with none, the one taken in last first.
        (ids["p_none"], None, "needs_person"),
        (ids["d_none"], None, "drafted"),
        (ids["n_none"], None, "new"),
    ]
    assert _ids(waiting) == [ids[name] for name in due_first]
    # Under each status that is not finished: the one with a day first,
    # though the one with none was taken in after it.
    assert _ids(listed(client, status="new")) == [ids["n_day"], ids["n_none"]]
    assert _ids(listed(client, status="drafted")) == [ids["d_day"], ids["d_none"]]
    assert _ids(listed(client, status="needs_person")) == [ids["p_day"], ids["p_none"]]
    # With no status and under `finalized` the order is the one it was:
    # the one taken in last first, whatever its day.
    everything = [
        ids[name]
        for name in (
            "f_late",
            "p_none",
            "d_none",
            "n_none",
            "f_early",
            "p_day",
            "d_day",
            "n_day",
        )
    ]
    assert _ids(listed(client)) == [*everything, fixture]
    assert _ids(listed(client, status="finalized")) == [
        ids["f_late"],
        ids["f_early"],
        fixture,
    ]

    # Pages of one and of two follow their cursors, with none twice and
    # none missing, across the place where the days end.
    for size in (1, 2):
        assert _paged(client, size, status="waiting") == [
            ids[name] for name in due_first
        ], size
        for status, names in (
            ("new", ("n_day", "n_none")),
            ("drafted", ("d_day", "d_none")),
            ("needs_person", ("p_day", "p_none")),
        ):
            assert _paged(client, size, status=status) == [
                ids[name] for name in names
            ], (size, status)
        assert _paged(client, size) == [*everything, fixture], size
        assert _paged(client, size, status="finalized") == [
            ids["f_late"],
            ids["f_early"],
            fixture,
        ], size
    # A page that ends on a day, on the second of two of one day, and on
    # a questionnaire with none each go on where they ended.
    for size in (1, 2, 3, 4, 5):
        page = listed(client, status="waiting", limit=size)
        assert _ids(page) == [ids[name] for name in due_first[:size]]
        rest = listed(client, status="waiting", cursor=page["next_cursor"])
        assert _ids(rest) == [ids[name] for name in due_first[size:]], size

    # A cursor of the other order answers 422, both ways.
    by_day = listed(client, status="waiting", limit=1)["next_cursor"]
    by_day_none = listed(client, status="waiting", limit=4)["next_cursor"]
    by_time = listed(client, limit=1)["next_cursor"]
    assert by_day is not None and by_day_none is not None and by_time is not None
    for query in (
        {"cursor": by_day},
        {"cursor": by_day_none},
        {"cursor": by_day, "status": "finalized"},
        {"cursor": by_time, "status": "waiting"},
        {"cursor": by_time, "status": "new"},
        {"cursor": by_time, "status": "drafted"},
        {"cursor": by_time, "status": "needs_person"},
        {"cursor": "not-a-cursor", "status": "waiting"},
    ):
        assert client.get(LIST, query).status_code == 422, query
    # Each is taken by its own order.
    assert client.get(LIST, {"cursor": by_time}).status_code == 200
    assert (
        client.get(LIST, {"cursor": by_time, "status": "finalized"}).status_code == 200
    )
    assert client.get(LIST, {"cursor": by_day, "status": "new"}).status_code == 200

    # The list sends as many statements for a page of two as for a page of
    # fifty, with days on some of the questionnaires and on others none.
    for number in range(50):
        parts: Json = (
            {"return_by": f"2025-05-{1 + number % 28:02d}"} if number % 2 else {}
        )
        desk.take_in([f"Question {number}?"], **parts)

    def asked(limit: int) -> list[str]:
        with CaptureQueriesContext(connection) as captured:
            page = listed(client, status="waiting", limit=limit)
        assert len(page["items"]) == limit
        return [entry["sql"] for entry in captured.captured_queries]

    of_two, of_fifty = asked(2), asked(50)
    assert len(of_two) == len(of_fifty)
    # No statement of the list asks the database for the time.
    for sql in (*of_two, *of_fifty):
        lowered = sql.lower()
        assert "current_date" not in lowered and "now(" not in lowered, sql
        assert "clock_timestamp" not in lowered, sql
    # The whole of what waits, a page at a time, is in the order by day:
    # no later day before an earlier one, and none with no day before one
    # with a day.
    every_page: list[Any] = []
    cursor = None
    for _ in range(100):
        of_seven: Json = {"status": "waiting", "limit": 7}
        if cursor is not None:
            of_seven["cursor"] = cursor
        page = listed(client, **of_seven)
        every_page += page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(every_page) == 56
    assert len({item["id"] for item in every_page}) == 56
    days = [item["return_by"] for item in every_page]
    with_day = [day for day in days if day is not None]
    assert len(with_day) == 28
    assert days == [*sorted(with_day), *([None] * 28)]


# --- W1-41: a questionnaire taken in before -----------------------------------------


@pytest.mark.django_db(databases=["default", "owner"])
def test_a_questionnaire_taken_in_before_reads_null() -> None:
    """protects=W1-41 and questionnaire rule 1: the migration that adds
    the four columns writes no row, so a questionnaire taken in before it
    reads null in all four and is otherwise as it was;
    fails_when=the migration gives one of the four a value for a row that
    existed, changes another column of such a row, cannot be applied on a
    table that holds rows, or cannot be taken back;
    no_claim=one row, written through the owner alias in a table the
    migration was first taken back on, inside this test's transaction,
    which is rolled back; that no row of `vendor_bill` changes when the
    ledger's migration is applied, and both migrations on a loaded
    database, are run by the build once and written in its progress file.
    No fixture is asked for: a row the app role had written and not
    committed would hold the lock the migration waits for.
    """
    owner = "owner"
    columns_sql = (
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = 'lender_questionnaire' ORDER BY ordinal_position"
    )
    with_four = [name for (name,) in run_sql(columns_sql, using=owner)]
    assert set(FOUR) <= set(with_four)

    # Taken back: the four columns and their three checks are gone.
    call_command(
        "migrate", "agents", "0006_inbox_next_step", database=owner, verbosity=0
    )
    before_columns = [name for (name,) in run_sql(columns_sql, using=owner)]
    assert before_columns == [name for name in with_four if name not in FOUR]
    assert (
        run_sql(
            "SELECT conname FROM pg_constraint WHERE conname LIKE "
            "'lender\\_questionnaire\\_contact\\_%%'",
            using=owner,
        )
        == []
    )

    # A questionnaire as it was taken in before the piece.
    set_company(OWNER_COMPANY, using=owner)
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Earlier Management')",
        [OWNER_COMPANY],
        owner,
    )
    ((association_id,),) = run_sql(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Earlier Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
        owner,
    )
    ((unit_id,),) = run_sql(
        "INSERT INTO unit (company_id, association_id, label, street, city, "
        "postal_code) VALUES (%s, %s, '1', '1 Owner Way', 'Springfield', '00000') "
        "RETURNING id",
        [OWNER_COMPANY, association_id],
        owner,
    )
    earlier = _insert(_row(OWNER_COMPANY, association_id, unit_id), owner)
    # The references of the new rows are checked now, as a commit would:
    # a table with a check still to run cannot be altered.
    run_sql("SET CONSTRAINTS ALL IMMEDIATE", using=owner)
    before_row = run_sql(
        f"SELECT {', '.join(before_columns)} FROM lender_questionnaire WHERE id = %s",
        [earlier],
        owner,
    )
    assert len(before_row) == 1

    # Applied again, on a table that holds that row.
    call_command(
        "migrate",
        "agents",
        "0007_questionnaire_return_by",
        database=owner,
        verbosity=0,
    )
    assert [name for (name,) in run_sql(columns_sql, using=owner)] == with_four
    assert stored_four(earlier, owner) == (None, None, None, None)
    # Every other column of the row is as it was.
    assert (
        run_sql(
            f"SELECT {', '.join(before_columns)} FROM lender_questionnaire "
            "WHERE id = %s",
            [earlier],
            owner,
        )
        == before_row
    )
    assert sorted(
        name
        for (name,) in run_sql(
            "SELECT conname FROM pg_constraint WHERE conname LIKE "
            "'lender\\_questionnaire\\_contact\\_%%'",
            using=owner,
        )
    ) == [
        "lender_questionnaire_contact_email_check",
        "lender_questionnaire_contact_name_check",
        "lender_questionnaire_contact_phone_check",
    ]
    # The table is still append-only for the owner role.
    with (
        pytest.raises(ProgrammingError, match="lender_questionnaire is append-only"),
        transaction.atomic(using=owner),
    ):
        run_sql(
            "UPDATE lender_questionnaire SET return_by = DATE '2025-04-01' "
            "WHERE id = %s",
            [earlier],
            owner,
        )
