"""`record_document`, in process and over HTTP (D1-9 to D1-12, and the
replay of D1-13): what it stores, what it refuses, what a payload must hold,
who may call it and what an agent may do with it.

Two recordings at the same time are in test_real_commit.py, and the tables
themselves in test_tables.py.
"""

import datetime
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.execute import autonomy_level
from actions.models import Proposal
from actions.registry import ADMIN_MANAGER, registered_commands
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from documents.models import Document, DocumentSection
from documents.tests.support import (
    document_payload,
    new_association,
    record,
    run_sql,
    section,
    state,
    stored_sections,
)
from tenancy.context import set_company

COMMAND = "record_document"
MISSING = "01960000-0000-7000-8000-00000000dead"


def _refused(
    world: World,
    clients: dict[str, ApiClient],
    payload: dict[str, Any],
    code: str,
    status: int = 409,
    role: str = "admin",
) -> None:
    """`record_document`, called by the staff member with `role`, ends
    `rejected_invalid` with `code`, in process and over HTTP with `status`,
    and each time writes one audit entry and nothing else."""
    before = state()
    audits = AuditEntry.objects.count()
    outcome = run_command(COMMAND, payload, world.actors[role])
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert audit_entry_of(outcome).error_code == code
    response = post_command(clients[role], COMMAND, payload)
    assert response.status_code == status, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("rejected_invalid", code)
    set_company(world.company.id)
    assert state() == before
    assert AuditEntry.objects.count() == audits + 2


# --- D1-9: what is stored ------------------------------------------------------

# A body of 20,000 characters, the most one may hold.
LONGEST_BODY = "The longest body. " * 1_111 + "xy"
# What is inside a text is kept byte for byte: a line break, a tab, two
# spaces, a quotation mark and a tag.
INSIDE = 'First line.\nSecond  line,\twith a "quoted" word and a <b>bold</b> tag.'


@pytest.mark.django_db
def test_record_document_stores_sections(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a document is stored section by section exactly as given;
    fails_when=a text is changed, trimmed, reordered or lost;
    no_claim=one association.
    """
    assert len(LONGEST_BODY) == 20_000
    association_id = new_association(world.admin)
    sections = [
        # Given with a space before and a line break after.
        {
            "number": " 1.1\n",
            "heading": " Definitions: Terms\n",
            "body": f" {INSIDE}\n",
        },
        section("4.3", "Assessments: Late Fees", LONGEST_BODY),
        section("A.2", "Appendix", "One line of text."),
    ]
    payload = document_payload(
        association_id,
        title=" Declaration of Paper Lake\n",
        effective_date="2019-05-06",
        sections=sections,
    )
    outcome = run_command(COMMAND, payload, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"document_id", "section_count"}
    assert outcome.result["section_count"] == 3
    document = Document.objects.get(pk=outcome.result["document_id"])
    assert (
        document.company_id,
        document.association_id,
        document.kind,
        document.title,
        document.effective_date,
        document.amends_id,
        document.recorded_by_type,
        document.recorded_by_id,
    ) == (
        world.company.id,
        association_id,
        "declaration",
        "Declaration of Paper Lake",
        datetime.date(2019, 5, 6),
        None,
        "staff",
        world.staff_ids["admin"],
    )
    assert stored_sections(document.id) == [
        (1, "1.1", "Definitions: Terms", INSIDE),
        (2, "4.3", "Assessments: Late Fees", LONGEST_BODY),
        (3, "A.2", "Appendix", "One line of text."),
    ]
    # The audit entry names the association and holds the payload as it
    # was stored, not as it was sent.
    entry = audit_entry_of(outcome)
    assert (entry.association_id, entry.outcome) == (association_id, "executed")
    assert entry.payload["title"] == "Declaration of Paper Lake"
    assert entry.payload["sections"][0] == {
        "number": "1.1",
        "heading": "Definitions: Terms",
        "body": INSIDE,
    }

    # An amendment that names it stores what it amends. Over HTTP, by the
    # manager, with the sections of the first call again: the same texts
    # are stored, under the caller's name.
    amendment = document_payload(
        association_id,
        kind="amendment",
        title="First Amendment to Declaration of Paper Lake",
        effective_date="2022-03-04",
        amends=document.id,
        sections=sections,
    )
    response = post_command(clients["manager"], COMMAND, amendment)
    assert response.status_code == 200, response.content
    body = response.json()
    assert (body["outcome"], body["result"]["section_count"]) == ("executed", 3)
    set_company(world.company.id)
    amending = Document.objects.get(pk=body["result"]["document_id"])
    assert (
        amending.kind,
        amending.title,
        amending.effective_date,
        amending.amends_id,
        amending.recorded_by_type,
        amending.recorded_by_id,
    ) == (
        "amendment",
        "First Amendment to Declaration of Paper Lake",
        datetime.date(2022, 3, 4),
        document.id,
        "staff",
        world.staff_ids["manager"],
    )
    assert stored_sections(amending.id) == stored_sections(document.id)
    assert Document.objects.filter(association_id=association_id).count() == 2
    assert DocumentSection.objects.filter(association_id=association_id).count() == 6
    # A second amendment of the same document is accepted as well.
    second = record(
        world.actors["manager"], association_id, kind="amendment", amends=document.id
    )
    assert Document.objects.get(pk=second).amends_id == document.id


# --- D1-10: what is refused ----------------------------------------------------


@pytest.mark.django_db
def test_record_document_refusals(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=a title is used once per association and an amendment names
    a document of its own association;
    fails_when=a refused call stores anything;
    no_claim=one association per case.
    """
    company, other_company = world.company, two_companies.b
    first, second = company.association_ids
    declaration, amendment = company.document_id, company.amendment_id
    taken = Document.objects.get(pk=declaration).title
    assert Document.objects.get(pk=amendment).amends_id == declaration

    def amending(association_id: UUID, amends: UUID, **fields: Any) -> dict[str, Any]:
        return document_payload(
            association_id, kind="amendment", amends=amends, **fields
        )

    # An amendment naming a document of another association of the company.
    _refused(world, clients, amending(second, declaration), "wrong_association")
    # An amendment naming an amendment.
    _refused(world, clients, amending(first, amendment), "amends_amendment")
    # A second document with the same title in the association, whatever
    # its kind; the same title in another association is accepted.
    for kind in ("declaration", "rules"):
        _refused(
            world,
            clients,
            document_payload(first, kind=kind, title=taken),
            "title_taken",
        )
    _refused(world, clients, amending(first, declaration, title=taken), "title_taken")
    record(world.admin, second, title=taken)
    assert Document.objects.filter(title=taken).count() == 2

    # The three come in the order of the steps. An amendment that names an
    # amendment of another association under a title already taken ends
    # `wrong_association`; one that names an amendment of its own
    # association under such a title ends `amends_amendment`.
    _refused(
        world, clients, amending(second, amendment, title=taken), "wrong_association"
    )
    _refused(
        world, clients, amending(first, amendment, title=taken), "amends_amendment"
    )

    # An unknown association or amended document, and one of another
    # company, ends `not_found`.
    for payload in (
        document_payload(UUID(MISSING)),
        document_payload(other_company.association_ids[0]),
        amending(first, UUID(MISSING)),
        amending(first, other_company.document_id),
    ):
        _refused(world, clients, payload, "not_found", 404)
    # The other company's documents are as the fixture left them.
    set_company(other_company.id)
    assert Document.objects.count() == 2 and DocumentSection.objects.count() == 3
    set_company(company.id)


# --- D1-11: what a payload must hold --------------------------------------------

Change = Callable[[dict[str, Any]], dict[str, Any]]


def _with_sections(sections: list[dict[str, str]]) -> Change:
    return lambda payload: {**payload, "sections": sections}


PAYLOAD_CASES: dict[str, Change] = {
    "no section": _with_sections([]),
    "201 sections": _with_sections([section(str(number)) for number in range(201)]),
    "a number named twice": _with_sections([section("1"), section("2"), section("1")]),
    "two numbers that differ only by a space after one": _with_sections(
        [section("4.3"), section("4.3 ")]
    ),
    "a number of 21 characters": _with_sections([section("1" * 21)]),
    "a number of 4/3": _with_sections([section("4/3")]),
    "a number of 4 3": _with_sections([section("4 3")]),
    "an empty number": _with_sections([section("")]),
    "an empty heading": _with_sections([section("1", heading="")]),
    "a heading of 201 letters": _with_sections([section("1", heading="h" * 201)]),
    "an empty body": _with_sections([section("1", body="")]),
    "a body of 20,001 letters": _with_sections([section("1", body="b" * 20_001)]),
    "a body of spaces only": _with_sections([section("1", body="   \n ")]),
    "26 bodies of 20,000 letters": _with_sections(
        [section(str(number), body="b" * 20_000) for number in range(26)]
    ),
    "a number with a letter that is not ASCII": _with_sections([section("4.é")]),
    "a number with a digit that is not ASCII": _with_sections([section("４.3")]),
    "a kind of policy": lambda payload: {**payload, "kind": "policy"},
    "an amendment without what it amends": lambda payload: {
        **payload,
        "kind": "amendment",
    },
    "a declaration that amends": lambda payload: {
        **payload,
        "amends_document_id": MISSING,
    },
    "an empty title": lambda payload: {**payload, "title": "  "},
    "a title of 201 letters": lambda payload: {**payload, "title": "t" * 201},
    "a date that is not one": lambda payload: {
        **payload,
        "effective_date": "2020-02-30",
    },
    "a field the command does not have": lambda payload: {**payload, "status": "draft"},
}


@pytest.mark.parametrize("case", list(PAYLOAD_CASES))
@pytest.mark.django_db
def test_record_document_payload_rules(
    world: World, clients: dict[str, ApiClient], case: str
) -> None:
    """A document with no section or 201 of them, with a number named
    twice, too long or written with anything but ASCII letters, digits and
    dots, with a title, a heading or a body outside its length once
    stripped, with bodies of more than 500,000 bytes together, of a kind
    that is not one of the six, or that amends when it may not or does not
    when it must, ends `validation_error`, in process and with 422 over
    HTTP, and stores nothing."""
    association_id = new_association(world.admin)
    sound = document_payload(association_id, sections=[section("1"), section("2.b")])
    payload = PAYLOAD_CASES[case](sound)
    _refused(world, clients, payload, "validation_error", 422)
    assert not Document.objects.filter(association_id=association_id).exists()
    # The same payload with the one fault taken out is recorded. So the
    # refusal above is the fault and nothing else.
    executed(COMMAND, sound, world.admin)
    assert stored_sections(Document.objects.get(association_id=association_id).id) == [
        (1, "1", "A Heading", "A body."),
        (2, "2.b", "A Heading", "A body."),
    ]


@pytest.mark.django_db
def test_the_largest_document_is_recorded(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """25 bodies of 20,000 letters, which is 500,000 bytes, end `executed`,
    in process and over HTTP; so do 200 sections, a number of 20
    characters, and a title and a heading of 200."""
    association_id = new_association(world.admin)
    largest = [section(str(number), body="b" * 20_000) for number in range(25)]
    first = record(world.admin, association_id, sections=largest)
    response = post_command(
        clients["admin"], COMMAND, document_payload(association_id, sections=largest)
    )
    assert response.status_code == 200, response.content
    set_company(world.company.id)
    for document_id in (first, UUID(response.json()["result"]["document_id"])):
        stored = stored_sections(document_id)
        assert len(stored) == 25
        assert all(body == "b" * 20_000 for _, _, _, body in stored)
    # One byte more, in a letter that takes two bytes, is refused: the
    # limit counts bytes as UTF-8, and each body is within its own length.
    over = [*largest[:24], section("24", body="b" * 19_999 + "é")]
    refused = run_command(
        COMMAND, document_payload(association_id, sections=over), world.admin
    )
    assert (refused.outcome, refused.error_code) == (
        "rejected_invalid",
        "validation_error",
    )
    assert refused.detail == "payload.sections: bodies_too_large"

    edges = record(
        world.admin,
        association_id,
        title="t" * 200,
        sections=[
            section("Ab.1" + "9" * 16, heading="h" * 200),
            *(section(str(number)) for number in range(199)),
        ],
    )
    assert Document.objects.get(pk=edges).title == "t" * 200
    stored = stored_sections(edges)
    assert len(stored) == 200
    assert stored[0][:3] == (1, "Ab.1" + "9" * 16, "h" * 200)
    assert [position for position, _, _, _ in stored] == list(range(1, 201))


# --- D1-12: who may record ------------------------------------------------------


@pytest.mark.django_db
def test_record_document_roles(world: World, clients: dict[str, ApiClient]) -> None:
    """`record_document` ends `executed` for an admin and for a manager,
    and `denied_permission` for an accountant and a read-only user, in
    process and with 403 over HTTP. A denied call writes nothing but its
    audit entry."""
    assert registered_commands()[COMMAND].permission_roles == ADMIN_MANAGER
    wrong = []
    for role in ROLES:
        allowed = role in ("admin", "manager")
        association_id = new_association(world.admin)
        before = state()
        outcome = run_command(
            COMMAND, document_payload(association_id), world.actors[role]
        )
        expected: tuple[str, str | None] = (
            ("executed", None) if allowed else ("denied_permission", "forbidden")
        )
        if (outcome.outcome, outcome.error_code) != expected:
            wrong.append((role, outcome.outcome, outcome.error_code))
        response = post_command(
            clients[role], COMMAND, document_payload(association_id)
        )
        set_company(world.company.id)
        if response.status_code != (200 if allowed else 403):
            wrong.append((role, "http", response.status_code))
        recorded = Document.objects.filter(association_id=association_id)
        if allowed:
            assert recorded.count() == 2
            assert set(recorded.values_list("recorded_by_type", "recorded_by_id")) == {
                ("staff", world.staff_ids[role])
            }
        else:
            assert response.json()["outcome"] == "denied_permission"
            assert state() == before
    assert wrong == []


@pytest.mark.django_db
def test_agent_cannot_record_document(world: World) -> None:
    """protects=an agent can propose a document and never record one;
    fails_when=an agent's call is carried out at any level;
    no_claim=one agent; the stored `auto` row is written by raw SQL.
    """
    command = registered_commands()[COMMAND]
    assert command.agent_may_execute is False
    assert command.moves_money is False
    admin, agent = world.admin, world.agent
    association_id = new_association(admin)
    payload = document_payload(
        association_id, title="Rules of Paper Lake", kind="rules"
    )

    # At the default level the agent's call is proposed, and nothing is
    # stored but the proposal.
    assert autonomy_level(association_id, COMMAND) == "suggest"
    before = state()
    proposed = run_command(COMMAND, payload, agent)
    assert proposed.outcome == "proposed", proposed
    after = state()
    assert after[0] == before[0]
    assert after[1] == {
        **before[1],
        "proposal": before[1]["proposal"] + 1,
        "command_result": before[1]["command_result"] + 1,
    }
    assert proposed.result is not None
    proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
    assert (proposal.command_name, proposal.reason, proposal.status) == (
        COMMAND,
        "suggest",
        "pending",
    )

    # `auto` is refused for the command, for the association and for the
    # whole company; `suggest` and `off` are accepted.
    for scope in ({"association_id": str(association_id)}, {}):
        refused = run_command(
            "set_autonomy_level",
            {**scope, "command_name": COMMAND, "level": "auto"},
            admin,
        )
        assert (refused.outcome, refused.error_code, refused.detail) == (
            "rejected_invalid",
            "validation_error",
            "payload: level_not_allowed",
        )
    for level in ("suggest", "off"):
        executed("set_autonomy_level", {"command_name": COMMAND, "level": level}, admin)
        assert autonomy_level(association_id, COMMAND) == level

    # A row written around the command, for the association and for the
    # whole company: at `auto` and at `suggest` the agent's call is still
    # only proposed, and at `off` it is blocked. Nothing is ever recorded.
    endings = {"auto": "proposed", "suggest": "proposed", "off": "blocked_off"}
    for scope_id in (association_id, None):
        for level, ending in endings.items():
            run_sql("DELETE FROM autonomy_setting WHERE command_name = %s", [COMMAND])
            run_sql(
                "INSERT INTO autonomy_setting (company_id, association_id, "
                "command_name, level) VALUES (%s, %s, %s, %s)",
                [world.company.id, scope_id, COMMAND, level],
            )
            assert autonomy_level(association_id, COMMAND) == level
            stored = state()
            outcome = run_command(COMMAND, payload, agent)
            assert outcome.outcome == ending, (level, outcome)
            assert state()[0] == stored[0], level
    assert not Document.objects.filter(association_id=association_id).exists()

    # An accountant may not approve what an accountant may not do. When a
    # manager approves the proposal, the document is stored with that
    # manager as the one who recorded it.
    denied = run_command(
        "approve_proposal",
        {"proposal_id": str(proposal.id)},
        world.actors["accountant"],
    )
    assert denied.outcome == "denied_permission", denied
    assert not Document.objects.filter(association_id=association_id).exists()
    approved = executed(
        "approve_proposal", {"proposal_id": str(proposal.id)}, world.actors["manager"]
    )
    document = Document.objects.get(association_id=association_id)
    assert str(document.id) == approved["result"]["document_id"]
    assert (
        document.kind,
        document.title,
        document.recorded_by_type,
        document.recorded_by_id,
    ) == ("rules", "Rules of Paper Lake", "staff", world.staff_ids["manager"])
    assert stored_sections(document.id) == [(1, "1", "A Heading", "A body.")]


# --- D1-13: a replayed call -----------------------------------------------------


@pytest.mark.django_db
def test_a_replayed_recording_inserts_nothing(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """The same `record_document` call under the same key returns the
    stored result and inserts nothing, in process and over HTTP; a
    different payload under that key is refused."""
    association_id = new_association(world.admin)
    payload = document_payload(association_id, sections=[section("1"), section("2")])
    key = uuid4().hex
    first = run_command(COMMAND, payload, world.admin, key)
    assert (first.outcome, first.replayed) == ("executed", False), first
    stored = state()
    audits = AuditEntry.objects.count()
    again = run_command(COMMAND, payload, world.admin, key)
    assert (again.outcome, again.replayed, again.result, again.audit_id) == (
        "executed",
        True,
        first.result,
        first.audit_id,
    )
    assert state() == stored
    assert AuditEntry.objects.count() == audits
    # Another payload under the same key is another call.
    other = run_command(COMMAND, document_payload(association_id), world.admin, key)
    assert (other.outcome, other.error_code) == (
        "rejected_invalid",
        "key_reuse_mismatch",
    )
    assert state() == stored

    # Over HTTP: the second answer is the first, and one document is stored.
    http_key = uuid4().hex
    second = document_payload(association_id)
    answers = [
        post_command(clients["admin"], COMMAND, second, http_key) for _ in range(2)
    ]
    assert [answer.status_code for answer in answers] == [200, 200]
    assert answers[0].json() == answers[1].json()
    set_company(world.company.id)
    assert Document.objects.filter(association_id=association_id).count() == 2
    counts = table_counts()
    assert counts["document"] == 2 + 2 and counts["document_section"] == 3 + 3
