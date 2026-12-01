"""The letter's reading, `POST /api/owner-emails/{email_id}/letter` (the
fourth reading of docs/specs/m4-2-1-owner-emails.md, the last sentence of
its criterion 4 and its criterion 7): it answers 409 with the code and the
detail `finalize_owner_reply` would refuse with, for each of the first
nine refusals; 404 for what is not the company's; 422 for a body the
payload would not take; and it writes nothing and stores no key.

Each refusal is built here, once, and asked of the reading and then of
the command, which is sent a digest that is well formed and no letter's.
The command's own tests of its refusals are another file's, and nothing
is taken from it. Every test is rolled back.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World, table_counts, table_rows
from conftest import ApiClient, TwoCompanies, executed, run_command
from correspondence import rules
from correspondence.models import MAX_LETTER_LENGTH
from correspondence.tests.readings_support import (
    LIST,
    MISSING,
    NOT_FOUND,
    a_home,
    a_person,
    an_association,
    their_email,
    writes,
)
from correspondence.tests.support import (
    correspondence_rows,
    counts,
    figure,
    finalize_payload,
    part,
    read_letter,
    receive,
    reply_body,
    section,
    set_aside,
)
from tenancy.context import set_company

# A digest that is well formed and is no letter's.
ANY_DIGEST = "0" * 64

# The first nine refusals of `finalize_owner_reply`, in the order of the
# spec's table, written out here and not imported.
NINE = (
    "already_finished",
    "wrong_association",
    "not_the_senders_home",
    "figure_without_home",
    "no_books",
    "unknown_source",
    "replaced_source",
    "figure_changed",
    "letter_too_long",
)


@dataclass(frozen=True)
class Ground:
    """What a broken reply is built on: company A, its manager's session,
    and one email of the fixture's owner that nobody has finished."""

    world: World
    client: ApiClient
    email_id: UUID


def _ground(world: World, clients: dict[str, ApiClient]) -> Ground:
    email_id = receive(world.actors["manager"], world.company.owner_email)
    return Ground(world=world, client=clients["manager"], email_id=email_id)


def _refused_alike(
    ground: Ground, body: dict[str, Any], code: str, detail: str
) -> None:
    """The reading answers 409 with the code and the detail written out,
    and the command, sent the same reply with a digest that is no
    letter's, ends refused with the same two."""
    read = read_letter(ground.client, ground.email_id, body)
    assert read.status_code == 409, read.content
    assert read.json() == {"error_code": code, "detail": detail}
    outcome = run_command(
        "finalize_owner_reply",
        finalize_payload(ground.email_id, body, ANY_DIGEST),
        ground.world.actors["manager"],
    )
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        code,
        detail,
    )
    # The two, held to each other.
    assert read.json() == {"error_code": outcome.error_code, "detail": outcome.detail}


def _long_document(world: World) -> tuple[UUID, list[str]]:
    """A document of the first association whose title and five headings
    are 200 characters each, the most a document allows, and the numbers
    of its sections."""
    numbers = ["1", "2", "3", "4", "5"]
    document_id = executed(
        "record_document",
        {
            "association_id": str(world.association_id),
            "kind": "rules",
            "title": "A made-up title, at length. ".ljust(200, "t"),
            "effective_date": "2021-01-01",
            "sections": [
                {
                    "number": number,
                    "heading": f"A made-up heading {number}, at length. ".ljust(
                        200, "h"
                    ),
                    "body": "A made-up rule.",
                }
                for number in numbers
            ],
        },
        world.admin,
    )["document_id"]
    return UUID(document_id), numbers


# --- Each of the nine, broken once ---------------------------------------------------
#
# Each gives the body of a reply that is refused for one thing alone, and
# the detail the refusal carries: a bare code's detail is the code's own
# text, and the sixth and the seventh name the first part and source at
# fault, counted from 1.


def _already_finished(ground: Ground) -> tuple[dict[str, Any], str]:
    aside = set_aside(ground.world.actors["accountant"], ground.email_id)
    assert aside.outcome == "executed", aside
    body = reply_body(ground.world.company, [part("Thank you for writing.")])
    return body, "already_finished"


def _wrong_association(ground: Ground) -> tuple[dict[str, Any], str]:
    # The fixture's second home is a home of its second association.
    company = ground.world.company
    body = reply_body(
        company, [part("Thank you for writing.")], unit_id=company.unit_ids[1]
    )
    return body, "wrong_association"


def _not_the_senders_home(ground: Ground) -> tuple[dict[str, Any], str]:
    world = ground.world
    neighbour = a_person(world, "A Made-up Neighbour", "neighbour@example.com")
    body = reply_body(
        world.company,
        [part("Thank you for writing.")],
        unit_id=a_home(world, "102", [neighbour]),
    )
    return body, "not_the_senders_home"


def _figure_without_home(ground: Ground) -> tuple[dict[str, Any], str]:
    body = reply_body(
        ground.world.company,
        [part("Your account is paid ahead.", figure("paid_ahead", "$150.00"))],
    )
    return body, "figure_without_home"


def _no_books(ground: Ground) -> tuple[dict[str, Any], str]:
    # A home the sender owns today, of an association with no ledger.
    world = ground.world
    without = an_association(world, "A Made-up Association Without Books")
    bare = a_home(world, "7", [world.company.person_ids[0]], without)
    body = reply_body(
        world.company,
        [part("Nothing is owed.", figure("owed", "$0.00"))],
        association_id=without,
        unit_id=bare,
    )
    return body, "no_books"


def _unknown_source(ground: Ground) -> tuple[dict[str, Any], str]:
    # The declaration holds the sections 1 and 2, and no section 9.
    company = ground.world.company
    in_force = section(company.document_id, "1")
    body = reply_body(
        company,
        [
            part("The name is set in the declaration.", in_force),
            part("And so is this.", in_force, section(company.document_id, "9")),
        ],
    )
    return body, "part 2, source 2"


def _replaced_source(ground: Ground) -> tuple[dict[str, Any], str]:
    # The amendment's one section stands in the place of section 2.
    company = ground.world.company
    body = reply_body(
        company,
        [
            part("Thank you for writing."),
            part("The name is set.", section(company.document_id, "1")),
            part("A home may keep a pet.", section(company.document_id, "2")),
        ],
    )
    return body, "part 3, source 1"


def _figure_changed(ground: Ground) -> tuple[dict[str, Any], str]:
    # The sheet gives $150.00.
    company = ground.world.company
    body = reply_body(
        company,
        [part("Your account is paid ahead.", figure("paid_ahead", "$150.01"))],
        unit_id=company.unit_ids[0],
    )
    return body, "figure_changed"


def _letter_too_long(ground: Ground) -> tuple[dict[str, Any], str]:
    # Twelve answers of 4,000 characters, each citing the five sections
    # of a document with the longest title and headings there can be.
    document_id, numbers = _long_document(ground.world)
    sources = [section(document_id, number) for number in numbers]
    body = reply_body(
        ground.world.company,
        [part(f"{number:02d} ".ljust(4_000, "a"), *sources) for number in range(12)],
    )
    # Each of its sixty source lines alone is past 400 characters.
    assert 12 * 4_000 + 60 * 400 > MAX_LETTER_LENGTH
    return body, "letter_too_long"


BROKEN: dict[str, Callable[[Ground], tuple[dict[str, Any], str]]] = {
    "already_finished": _already_finished,
    "wrong_association": _wrong_association,
    "not_the_senders_home": _not_the_senders_home,
    "figure_without_home": _figure_without_home,
    "no_books": _no_books,
    "unknown_source": _unknown_source,
    "replaced_source": _replaced_source,
    "figure_changed": _figure_changed,
    "letter_too_long": _letter_too_long,
}


def test_every_one_of_the_nine_refusals_is_built_here() -> None:
    """protects=criterion 4's last sentence: the reading is held to the
    command for each of the first nine refusals, so a refusal that
    `reply_draft` gains is given its case here;
    fails_when=`rules.REFUSALS` is not the nine codes of the spec's table
    in its order, or a code has no broken reply in this file;
    no_claim=the names alone; what each refuses is the test below.
    """
    assert rules.REFUSALS == NINE
    assert tuple(BROKEN) == NINE


@pytest.mark.django_db
@pytest.mark.parametrize("code", NINE)
def test_the_reading_refuses_with_the_code_and_the_detail_of_the_command(
    code: str, world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 4's last sentence and owner email rule 8: for
    each of the first nine refusals the letter's reading answers 409 with
    the code and the detail `finalize_owner_reply` would refuse with, so a
    person is told before they finalize what the command will say;
    fails_when=for a reply broken in one thing the reading answers
    anything but 409, holds another code or another detail than the one
    written out here, as a 409 with its detail left out or a detail that
    is the code where the refusal names a part and a source; the command
    sent the same reply ends otherwise than `rejected_invalid` with that
    code and that detail; or the reading or the refused command stores a
    reply;
    no_claim=one reply for each code, broken in that one thing; the order
    of two things broken together, the tenth refusal and what each
    refused call stores are the tests of the command's own. The command
    is sent a digest of sixty-four zeros.
    """
    ground = _ground(world, clients)
    body, detail = BROKEN[code](ground)
    before = correspondence_rows()

    _refused_alike(ground, body, code, detail)

    # A bare code's detail is the code's own text.
    if code not in ("unknown_source", "replaced_source"):
        assert detail == code
    assert correspondence_rows() == before


@pytest.mark.django_db
def test_a_source_at_fault_is_named_alike_however_it_is_unknown(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 4's last sentence: the detail of the sixth and
    the seventh refusal names the first part and source at fault, counted
    from 1, and nothing of the payload, and the reading's is the
    command's;
    fails_when=for a section of a document of another association of the
    company, a section of a document that exists nowhere, a figure whose
    name is none of the sheet's, or a replaced section that stands first,
    the reading and the command name another part or source than the one
    written out here, or differ; or a detail holds a document's id, a
    section's number or a figure's name;
    no_claim=four replies; the fixture's second association is given a
    document here.
    """
    company = world.company
    ground = _ground(world, clients)
    home = company.unit_ids[0]
    in_force = section(company.document_id, "1")
    elsewhere = executed(
        "record_document",
        {
            "association_id": str(company.association_ids[1]),
            "kind": "rules",
            "title": "Rules of a Made-up Second Association",
            "effective_date": "2021-01-01",
            "sections": [{"number": "1", "heading": "Quiet", "body": "Be quiet."}],
        },
        world.admin,
    )["document_id"]
    cases: list[tuple[dict[str, Any], str, str]] = [
        # A document of another association of the company.
        (
            reply_body(company, [part("One.", in_force, section(elsewhere, "1"))]),
            "unknown_source",
            "part 1, source 2",
        ),
        # A document that exists nowhere.
        (
            reply_body(
                company,
                [
                    part("One."),
                    part("Two.", in_force),
                    part("3.", section(MISSING, "1")),
                ],
            ),
            "unknown_source",
            "part 3, source 1",
        ),
        # A figure whose name is none of the sheet's.
        (
            reply_body(
                company,
                [
                    part(
                        "One.",
                        figure("paid_ahead", "$150.00"),
                        in_force,
                        figure("balance_cents", "15000"),
                    )
                ],
                unit_id=home,
            ),
            "unknown_source",
            "part 1, source 3",
        ),
        # A replaced section that stands first, before one in force.
        (
            reply_body(
                company, [part("One.", section(company.document_id, "2"), in_force)]
            ),
            "replaced_source",
            "part 1, source 1",
        ),
    ]
    for body, code, detail in cases:
        _refused_alike(ground, body, code, detail)
        for held in (
            elsewhere,
            str(MISSING),
            "balance_cents",
            str(company.document_id),
        ):
            assert held not in detail


# --- 404 and 422 ----------------------------------------------------------------------


@pytest.mark.django_db
def test_what_is_not_the_companys_answers_404(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=the fourth reading and work rule 7: an email, an
    association or a home that is not the company's answers 404, with one
    body, before anything is drafted;
    fails_when=the reading answers anything but 404 with the one body for
    another company's email, association or home, or for one that exists
    nowhere; a 404 tells the two apart; another company's home answers
    409, which would say that it exists; or the same body is not answered
    200 once all three are the company's;
    no_claim=company B's fixture association and home and one email of
    company B.
    """
    company = world.company
    b = two_companies.b
    ground = _ground(world, clients)
    theirs = their_email(two_companies)
    parts = [part("Thank you for writing.")]
    ours = reply_body(company, parts)

    cases = [
        (theirs, ours),
        (MISSING, ours),
        (uuid4(), ours),
        (
            ground.email_id,
            reply_body(company, parts, association_id=b.association_ids[0]),
        ),
        (ground.email_id, reply_body(company, parts, association_id=MISSING)),
        (ground.email_id, reply_body(company, parts, unit_id=b.unit_ids[0])),
        (ground.email_id, reply_body(company, parts, unit_id=MISSING)),
    ]
    answers = [read_letter(ground.client, email_id, body) for email_id, body in cases]
    for answer in answers:
        assert (answer.status_code, answer.json()) == (404, NOT_FOUND)
    assert len({answer.content for answer in answers}) == 1
    assert read_letter(ground.client, ground.email_id, ours).status_code == 200
    assert read_letter(ground.client, "not-an-id", ours).status_code == 422


@pytest.mark.django_db
def test_a_body_the_payload_would_not_take_answers_422(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the fourth reading: the body is `finalize_owner_reply`'s
    payload without the email and the digest, read by the payload's own
    classes for a part and a source, so what the command would refuse as
    not valid the reading answers 422;
    fails_when=the reading answers anything but 422 for no part, thirteen
    parts, six sources, an answer that is empty or past 4,000 characters,
    a point that is empty or past 200, a source of a kind that is neither
    of the two, a figure source that brings its own text, a field the
    payload has not, `email_id`, `letter_sha256`, `as_of` and a key among
    them, or no association; or the most the payload takes, twelve parts
    of five sources, is not answered 200;
    no_claim=the bodies written out here; the command's own refusals of a
    payload are the tests of the command's.
    """
    company = world.company
    ground = _ground(world, clients)
    in_force = section(company.document_id, "1")
    good = reply_body(company, [part("Thank you for writing.", in_force)])
    assert read_letter(ground.client, ground.email_id, good).status_code == 200

    def with_part(**fields: Any) -> dict[str, Any]:
        return reply_body(company, [{**part("Thank you."), **fields}])

    without_association = {name: good[name] for name in ("unit_id", "parts")}
    not_taken: dict[str, Any] = {
        "no part": reply_body(company, []),
        "thirteen parts": reply_body(company, [part("One.")] * 13),
        "six sources": reply_body(company, [part("One.", *[in_force] * 6)]),
        "an empty answer": with_part(answer=""),
        "an answer of white space": with_part(answer=" \n\t "),
        "an answer past 4,000": with_part(answer="a" * 4_001),
        "an empty point": with_part(point=""),
        "a point past 200": with_part(point="p" * 201),
        "no sources": {**good, "parts": [{"point": None, "answer": "One."}]},
        "a source of an unknown kind": with_part(
            sources=[{"kind": "letter", "document_id": in_force["document_id"]}]
        ),
        "a source of no kind": with_part(
            sources=[{"document_id": in_force["document_id"], "section": "1"}]
        ),
        "a figure that brings its text": with_part(
            sources=[{**figure("paid_ahead", "$150.00"), "text": "Amount paid ahead"}]
        ),
        "a section that brings its title": with_part(
            sources=[{**in_force, "title": "A made-up title"}]
        ),
        "a part with another field": with_part(letter="A made-up letter"),
        "email_id": {**good, "email_id": str(ground.email_id)},
        "letter_sha256": {**good, "letter_sha256": ANY_DIGEST},
        "as_of": {**good, "as_of": "2025-01-05"},
        "a key": {**good, "idempotency_key": "a-made-up-key"},
        "no association": without_association,
        "an association that is no id": {**good, "association_id": "not-an-id"},
        "a list": [good],
    }
    for name, body in not_taken.items():
        response = read_letter(ground.client, ground.email_id, body)
        assert response.status_code == 422, (name, response.content)

    # The most the payload takes.
    most = reply_body(company, [part("One.", *[in_force] * 5)] * 12)
    assert read_letter(ground.client, ground.email_id, most).status_code == 200


# --- Criterion 7 ----------------------------------------------------------------------


def _held(two_companies: TwoCompanies) -> list[Any]:
    """What a reading must leave as it was, for each of the two
    companies: the counts of the app's three tables, of `audit_entry` and
    of `command_result`, the rows of the three tables, and the counts and
    the rows of every fenced table. The company is left set to A."""
    held: list[Any] = []
    for company in (two_companies.b, two_companies.a):
        set_company(company.id)
        held += [counts(), correspondence_rows(), table_counts(), table_rows()]
    return held


@pytest.mark.django_db
def test_the_letters_reading_writes_nothing_and_stores_no_key(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=criterion 7 and work rule 1: the letter's reading is a
    reading that is sent as a POST: it writes no row and no audit entry
    and stores no key, whatever it answers;
    fails_when=after a 200, a 409, a 404 or a 422 the count of one of the
    app's three tables, of `audit_entry` or of `command_result` is
    another, a row of the three tables or of any fenced table is another,
    for either company; a request sends a statement that changes a row
    other than the session's, or takes a lock; the same body sent twice
    is answered otherwise the second time, or a second sending is refused
    as a repeat; or the email is finished afterwards;
    no_claim=one email of company A and one of company B; the four
    answers are each asked twice, by a manager and by the read-only
    staff member.
    """
    company = world.company
    email_id = receive(world.actors["manager"], company.owner_email)
    theirs = their_email(two_companies)
    home = company.unit_ids[0]
    good = reply_body(
        company,
        [
            part("The name is set.", section(company.document_id, "1")),
            part("Your account is paid ahead.", figure("paid_ahead", "$150.00")),
        ],
        unit_id=home,
    )
    changed = reply_body(
        company, [part("You owe.", figure("owed", "$1.00"))], unit_id=home
    )
    asked = {
        200: (email_id, good),
        409: (email_id, changed),
        404: (theirs, good),
        422: (email_id, reply_body(company, [])),
    }
    before = _held(two_companies)

    sent: list[str] = []
    for role in ("manager", "read_only"):
        client = clients[role]
        for status, (asked_of, body) in asked.items():
            with CaptureQueriesContext(connection) as captured:
                first = read_letter(client, asked_of, body)
                second = read_letter(client, asked_of, body)
            sent += [entry["sql"] for entry in captured.captured_queries]
            assert first.status_code == second.status_code == status, (role, status)
            # The same body twice: the same answer, and no key that would
            # make the second a repeat.
            assert first.content == second.content, (role, status)
        assert set(read_letter(client, email_id, good).json()) == {
            "letter",
            "letter_sha256",
            "as_of",
        }

    assert writes(sent) == []
    assert _held(two_companies) == before
    # The email is as it was: not finished, and still to be answered.
    shown = clients["manager"].get(f"{LIST}/{email_id}").json()
    assert (shown["status"], shown["reply"], shown["handling"]) == ("new", None, None)


@pytest.mark.django_db
def test_the_letters_reading_needs_the_csrf_token_of_a_staff_session(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the fourth reading: it is sent as a POST, and a POST of a
    staff session needs the CSRF token, as every command's does;
    fails_when=a signed-in manager's request without the token is
    answered anything but 403 with the CSRF check's own body, or is
    answered a letter; or the same request with the token is not
    answered 200;
    no_claim=one body; a request with no session at all is the test of
    who reads.
    """
    company = world.company
    email_id = receive(world.actors["manager"], company.owner_email)
    body = reply_body(company, [part("Thank you for writing.")])
    path = f"{LIST}/{email_id}/letter"
    before = counts()

    unsigned = clients["manager"].post(path, body, csrf=False)

    assert unsigned.status_code == 403
    assert unsigned.json() == {"detail": "CSRF check Failed"}
    assert "letter" not in unsigned.json()
    assert counts() == before
    signed = clients["manager"].post(path, body)
    assert signed.status_code == 200
    assert signed.json()["letter"] == "Thank you for writing."
    assert clients["manager"].get(path).status_code == 405
