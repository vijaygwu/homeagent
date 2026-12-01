"""Who reads an owner's email (criterion 13 of
docs/specs/m4-2-1-owner-emails.md, and portal rule 2): an owner's session
opens none of the four readings, no session opens none, a staff member of
another company reads none of a company's emails, and every staff role,
the read-only one among them, opens them.

The four are asked over HTTP. Every test is rolled back.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts, table_rows
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies
from correspondence.tests.readings_support import (
    LIST,
    NOT_FOUND,
    UNAUTHORIZED,
    every_page,
    one_of_each,
    owner_session,
    staff_session,
    their_email,
    writes,
)
from correspondence.tests.support import (
    counts,
    figure,
    part,
    receive,
    reply_body,
    section,
)
from tenancy.context import set_company


def _four(
    client: ApiClient, email_id: UUID, unit_id: UUID, body: dict[str, Any]
) -> dict[str, Any]:
    """The four readings, asked of one email: the list, the email, the
    sheet of a home and the letter of a reply."""
    return {
        "list": client.get(LIST),
        "email": client.get(f"{LIST}/{email_id}"),
        "home sheet": client.get(
            f"{LIST}/{email_id}/home-sheet", {"unit_id": str(unit_id)}
        ),
        "letter": client.post(f"{LIST}/{email_id}/letter", body),
    }


@pytest.mark.django_db
def test_an_owners_session_and_no_session_open_none_of_the_four_readings(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 13 and portal rule 2: an owner's session opens
    no staff endpoint, and none of the four readings of owners' emails
    among them, not even for the email the owner sent about the home the
    owner owns; and no session opens none;
    fails_when=one of the four answers anything but 401 with the session
    check's own body to the fixture's owner, signed in to the portal, or
    to a client with no session, as when a reading stands behind no staff
    session; such an answer holds a word of the email; a refused request
    for the letter stores a row; the owner's session is harmed; or the
    same four requests are not answered 200 to a staff session, which
    would say they were refused for their shape;
    no_claim=the fixture's owner, who owns the first home and whose
    record holds the address the email came from.
    """
    company = world.company
    home = company.unit_ids[0]
    email_id = receive(
        world.actors["manager"], company.owner_email, subject="SUBJECT-MARKER-5d1e"
    )
    body = reply_body(
        company,
        [part("Your account is paid ahead.", figure("paid_ahead", "$150.00"))],
        unit_id=home,
    )
    owner = owner_session(company)
    before = counts()

    for who, client in (("an owner", owner), ("nobody", ApiClient())):
        for name, response in _four(client, email_id, home, body).items():
            assert response.status_code == 401, (who, name)
            assert response.json() == UNAUTHORIZED, (who, name)
            assert b"SUBJECT-MARKER-5d1e" not in response.content, (who, name)
            assert b"150.00" not in response.content, (who, name)

    assert counts() == before
    # The owner's session is as it was, and reads what is the owner's.
    assert owner.get("/api/portal/me").status_code == 200
    # The same four, asked by a staff member, are answered.
    for name, response in _four(clients["manager"], email_id, home, body).items():
        assert response.status_code == 200, name


@pytest.mark.django_db
def test_a_staff_member_of_another_company_reads_none_of_a_companys_emails(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=criterion 13 and work rule 7: every query of the four
    readings runs inside the company's fence, so a staff member of
    another company reads none of a company's emails;
    fails_when=the list a staff member of company B reads, with no status
    or under any of the four, holds an email of company A; one email of
    company A, the sheet of its sender's home or the letter of a reply to
    it answers company B's staff member anything but 404 with the one
    body, also when the request names company B's own association or
    home; or either company does not read its own;
    no_claim=company A with an email of each status and company B with
    one email; both admins.
    """
    a, b = two_companies.a, two_companies.b
    emails = one_of_each(world, clients["manager"])
    theirs = their_email(two_companies, subject="Theirs")
    as_b = staff_session(b)
    as_a = clients["admin"]

    # Each company's list holds its own and none of the other's.
    mine = {str(email_id) for email_id in emails.values()}
    assert [row["id"] for row in every_page(as_b, 2)] == [str(theirs)]
    assert {row["id"] for row in every_page(as_a, 2)} == mine
    for name in ("waiting", "new", "replied", "set_aside"):
        listed = {row["id"] for row in every_page(as_b, 2, status=name)}
        assert not listed & mine, name
        assert listed == ({str(theirs)} if name in ("waiting", "new") else set())

    ours = reply_body(a, [part("Thank you for writing.")])
    of_b = reply_body(b, [part("Thank you for writing.")], unit_id=b.unit_ids[0])
    for email_id in emails.values():
        answers = [
            as_b.get(f"{LIST}/{email_id}"),
            as_b.get(f"{LIST}/{email_id}/home-sheet", {"unit_id": str(a.unit_ids[0])}),
            as_b.get(f"{LIST}/{email_id}/home-sheet", {"unit_id": str(b.unit_ids[0])}),
            as_b.post(f"{LIST}/{email_id}/letter", ours),
            as_b.post(f"{LIST}/{email_id}/letter", of_b),
        ]
        for answer in answers:
            assert (answer.status_code, answer.json()) == (404, NOT_FOUND), email_id
    # And the other way: company A reads nothing of company B's one.
    assert as_a.get(f"{LIST}/{theirs}").status_code == 404
    assert as_a.post(f"{LIST}/{theirs}/letter", ours).status_code == 404
    # Each reads its own.
    assert as_b.get(f"{LIST}/{theirs}").json()["subject"] == "Theirs"
    assert as_b.post(f"{LIST}/{theirs}/letter", of_b).status_code == 200
    assert as_a.get(f"{LIST}/{emails['new']}").status_code == 200


@pytest.mark.django_db
def test_every_staff_role_opens_the_three_readings_and_they_write_nothing(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 13's other half and work rule 1: every staff
    role, the read-only one among them, reads the list, an email and the
    sheet of its sender's home, and the three read: none writes a row or
    an audit entry or takes a lock;
    fails_when=one of the three answers one of the four roles anything
    but 200, or another answer than it gives the admin; a request sends
    a statement that changes a row other than the session's or takes a
    lock; or a fenced table holds another row afterwards, or the log
    another entry;
    no_claim=one company with an email of each status; the home is the
    fixture's first, asked for the replied email, whose sender owns it.
    """
    company = world.company
    emails = one_of_each(world, clients["manager"])
    home = company.unit_ids[0]
    set_company(company.id)
    held = (table_counts(), table_rows(), AuditEntry.objects.count())

    sent: list[str] = []
    answers: dict[str, list[Any]] = {}
    for role in ROLES:
        client = clients[role]
        with CaptureQueriesContext(connection) as captured:
            asked = [
                client.get(LIST),
                client.get(LIST, {"status": "waiting"}),
                *(client.get(f"{LIST}/{email_id}") for email_id in emails.values()),
                client.get(
                    f"{LIST}/{emails['replied']}/home-sheet", {"unit_id": str(home)}
                ),
            ]
        sent += [entry["sql"] for entry in captured.captured_queries]
        for response in asked:
            assert response.status_code == 200, (role, response.content)
        answers[role] = [response.json() for response in asked]

    assert len(answers["read_only"][0]["items"]) == 3
    for role in ROLES:
        assert answers[role] == answers["admin"], role
    assert writes(sent) == []
    set_company(company.id)
    assert (table_counts(), table_rows(), AuditEntry.objects.count()) == held


@pytest.mark.django_db
def test_the_letters_reading_answers_every_staff_role_the_read_only_one_too(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=what the code does today for the fourth reading: it
    stands behind a staff session and nothing more, so every staff role,
    the read-only one among them, is answered the letter a reply would
    make, and its refusals; it is a reading and finishes nothing;
    fails_when=the letter's reading answers one of the four roles
    anything but 200 with the letter the manager is answered, or anything
    but the manager's 409 for a reply that would be refused; or a
    read-only staff member's reading stores a row or finishes the email;
    no_claim=the spec says the read-only role sees the list and an email
    and is offered no button, and says nothing of this reading: this test
    holds what is built, not a decision. Whether a read-only staff member
    may finalize is the command's own test, and is not shown here.
    """
    company = world.company
    email_id = receive(world.actors["manager"], company.owner_email)
    good = reply_body(
        company,
        [
            part("The name is set.", section(company.document_id, "1")),
            part("Your account is paid ahead.", figure("paid_ahead", "$150.00")),
        ],
        unit_id=company.unit_ids[0],
    )
    replaced = reply_body(
        company, [part("A home may keep a pet.", section(company.document_id, "2"))]
    )
    path = f"{LIST}/{email_id}/letter"
    before = counts()

    letters = {role: clients[role].post(path, good) for role in ROLES}
    refusals = {role: clients[role].post(path, replaced) for role in ROLES}

    for role in ROLES:
        assert letters[role].status_code == 200, role
        assert letters[role].json() == letters["manager"].json(), role
        assert refusals[role].status_code == 409, role
        assert refusals[role].json() == {
            "error_code": "replaced_source",
            "detail": "part 1, source 1",
        }, role
    assert letters["read_only"].json()["letter"].startswith("The name is set.\n")
    assert counts() == before
    shown = clients["read_only"].get(f"{LIST}/{email_id}").json()
    assert (shown["status"], shown["reply"], shown["handling"]) == ("new", None, None)
