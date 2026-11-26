"""One email as a login at two companies (P1-2, P1-8, P1-10, P1-11): a
login's email is unique within a company and not across companies, each
company has a sign-in address of its own, and the lockout counts for each
company apart, so that nothing a company does can be blocked by, tell of,
lock or unlock a login somewhere else.
"""

from typing import Any
from uuid import UUID

import pytest
from axes.models import AccessAttempt

from actions.tests.world import World, build_world, post_command, table_rows
from conftest import PASSWORD, ApiClient, CompanyData, TwoCompanies, executed
from portal.tests.support import (
    OTHER_PASSWORD,
    OWNER_PASSWORD,
    WRONG,
    Owner,
    activate,
    invite,
    login_row,
    new_owner,
    portal_login,
    portal_rows,
    set_access,
    token_of,
)
from tenancy.context import set_company
from tenancy.models import Person

LINK_PREFIX = "/portal/activate#token="
INVALID = {"error": "invalid_credentials"}
LOCKED = {"error": "locked"}


def _me(client: ApiClient) -> dict[str, Any]:
    response = client.get("/api/portal/me")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


def _signs_in(company_id: UUID, email: str, password: str, person_id: UUID) -> None:
    """At that company's address the email and the password open a session
    of that company's login, for that person."""
    client = ApiClient()
    response = portal_login(client, company_id, email, password)
    assert response.status_code == 200, response.content
    for body in (response.json(), _me(client)):
        assert body["email"] == email
        assert body["company"]["id"] == str(company_id)
        assert body["person"]["id"] == str(person_id)


def _refused(company_id: UUID, email: str, password: str) -> None:
    refused = portal_login(ApiClient(), company_id, email, password)
    assert refused.status_code == 401, (company_id, password)
    assert refused.json() == INVALID


def _rows_of(company: CompanyData) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of a company, but for the time its owners last signed in,
    which a test moves by signing in as them. Leaves that company set."""
    set_company(company.id)
    rows = table_rows()
    rows["portal_user"] = portal_rows()["portal_user"]
    return rows


def _failures(company_id: UUID, email: str) -> int:
    """What the lockout has counted for one email at one company."""
    counted = AccessAttempt.objects.filter(
        username=f"portal:{company_id}:{email}"
    ).values_list("failures_since_start", flat=True)
    return sum(counted)


@pytest.mark.django_db
def test_same_email_at_two_companies(world: World, two_companies: TwoCompanies) -> None:
    """protects=nothing one company does shows, changes, locks or unlocks a
    login of another company with the same email;
    fails_when=an invite, a password, a sign-in or a lockout count at one
    company is refused, answered or altered because of the other company's
    login;
    no_claim=two companies; the two passwords differ.
    """
    ours, theirs = world.company, two_companies.b
    admin = world.admin
    # The other company's owner has a login under this email, with the
    # fixture's password. This company gets a person with the same email.
    email = theirs.owner_email
    their_person = theirs.person_ids[0]
    their_rows = _rows_of(theirs)
    their_login = login_row(their_person)
    assert their_login is not None and their_login.email == email
    set_company(ours.id)
    owner = new_owner(world, email=email)
    # A person of this company with an email nobody else has, to compare
    # every answer with.
    plain = new_owner(world)

    def theirs_is_untouched() -> None:
        assert _rows_of(theirs) == their_rows
        set_company(ours.id)

    # The invite: made, and answered as for any new owner.
    manager = world.client("manager")
    answers = {}
    for name, person in (("shared", owner), ("plain", plain)):
        response = post_command(
            manager, "invite_owner", {"person_id": str(person.person_id)}
        )
        assert response.status_code == 200, name
        result = response.json()["result"]
        assert set(result) == {"invite_id", "expires_at", "kind"}
        answers[name] = result
    assert answers["shared"]["kind"] == answers["plain"]["kind"] == "new"
    theirs_is_untouched()

    # The owners list and the link: this company's person, and nothing of
    # the other company's login.
    listed = manager.get(f"/api/associations/{world.association_id}/owners").json()
    by_person = {item["person"]["id"]: item for item in listed["items"]}
    for person in (owner, plain):
        item = by_person[str(person.person_id)]
        assert (item["portal"], item["invite"]["kind"]) == ("invited", "new")
        assert item["access_changed_at"] is None
    taken = manager.post(f"/api/portal-invites/{answers['shared']['invite_id']}/link")
    assert taken.status_code == 200
    token = taken.json()["path"].removeprefix(LINK_PREFIX)
    set_company(ours.id)
    shown = ApiClient().post("/api/portal/invite", {"token": token})
    assert shown.status_code == 200
    assert shown.json() == {
        "full_name": Person.objects.get(pk=owner.person_id).full_name,
        "email": email,
    }

    # The password: set as if the other login did not exist, and it signs
    # this company's person in.
    client = ApiClient()
    signed = activate(client, token, OWNER_PASSWORD)
    assert signed.status_code == 200, signed.content
    assert signed.json()["company"]["id"] == str(ours.id)
    assert signed.json()["person"]["id"] == str(owner.person_id)
    assert _me(client)["company"]["id"] == str(ours.id)
    theirs_is_untouched()

    # Sign-in: each company's address takes its own password, in any
    # capitals of the email, and refuses the other company's.
    for typed in (email, f"  {email.upper()} "):
        normal = typed.strip().lower()
        assert normal == email
        _signs_in(ours.id, normal, OWNER_PASSWORD, owner.person_id)
        _signs_in(theirs.id, normal, PASSWORD, their_person)
    _refused(ours.id, email, PASSWORD)
    _refused(theirs.id, email, OWNER_PASSWORD)
    for company_id in (ours.id, theirs.id):
        _refused(company_id, email, WRONG)
    # A success at one company cleared that company's count and left the
    # other's as it was: each stands at the two failures it was just given.
    assert (_failures(ours.id, email), _failures(theirs.id, email)) == (2, 2)
    _signs_in(theirs.id, email, PASSWORD, their_person)
    assert (_failures(ours.id, email), _failures(theirs.id, email)) == (2, 0)
    _signs_in(ours.id, email, OWNER_PASSWORD, owner.person_id)
    assert (_failures(ours.id, email), _failures(theirs.id, email)) == (0, 0)

    # Each sees their own home and not the other's.
    their_session, our_session = ApiClient(), ApiClient()
    assert portal_login(their_session, theirs.id, email, PASSWORD).status_code == 200
    assert portal_login(our_session, ours.id, email, OWNER_PASSWORD).status_code == 200
    their_units = their_session.get("/api/portal/units").json()["items"]
    our_units = our_session.get("/api/portal/units").json()["items"]
    assert [item["unit"]["id"] for item in their_units] == [str(theirs.unit_ids[0])]
    assert [item["unit"]["id"] for item in our_units] == [str(owner.unit_id)]
    for session, unit_id in (
        (our_session, theirs.unit_ids[0]),
        (their_session, owner.unit_id),
    ):
        assert session.get(f"/api/portal/units/{unit_id}/activity").status_code == 404

    # A reset at this company replaces this company's password only.
    set_company(ours.id)
    reset = executed("invite_owner", {"person_id": str(owner.person_id)}, admin)
    assert reset["kind"] == "reset"
    reset_token = token_of(UUID(reset["invite_id"]))
    assert activate(ApiClient(), reset_token, OTHER_PASSWORD).status_code == 200
    theirs_is_untouched()
    _signs_in(theirs.id, email, PASSWORD, their_person)
    _signs_in(ours.id, email, OTHER_PASSWORD, owner.person_id)
    _refused(ours.id, email, OWNER_PASSWORD)
    # The session the other company's owner had is still theirs.
    assert _me(their_session)["company"]["id"] == str(theirs.id)
    assert our_session.get("/api/portal/me").status_code == 401

    # The lockout. Five failures at this company lock the email here and
    # leave it unlocked there.
    _signs_in(ours.id, email, OTHER_PASSWORD, owner.person_id)
    for attempt in range(1, 6):
        response = portal_login(ApiClient(), ours.id, email, WRONG)
        assert response.status_code == (401 if attempt < 5 else 403), attempt
    locked = portal_login(ApiClient(), ours.id, email, OTHER_PASSWORD)
    assert (locked.status_code, locked.json()) == (403, LOCKED)
    _signs_in(theirs.id, email, PASSWORD, their_person)
    # That success there unlocked nothing here.
    still = portal_login(ApiClient(), ours.id, email, OTHER_PASSWORD)
    assert (still.status_code, still.json()) == (403, LOCKED)
    theirs_is_untouched()

    # Shutting this company's login shuts this company's login only.
    set_access(admin, owner.person_id, False)
    theirs_is_untouched()
    _signs_in(theirs.id, email, PASSWORD, their_person)
    assert _me(their_session)["company"]["id"] == str(theirs.id)


@pytest.mark.django_db
def test_a_success_at_one_company_does_not_reset_the_count_at_another(
    world: World, two_companies: TwoCompanies
) -> None:
    """With one email as a login at two companies: after four failures at
    the first, a success at the second, and one more failure at the first,
    the first answers 403 `locked`. And the other way round, with the
    companies' logins made in the other order."""
    ours, theirs = world.company, two_companies.b
    # This company's login is the older this time; the other company then
    # invites a person of its own with that email.
    older = new_owner(world)
    first_token = token_of(invite(world.admin, older.person_id))
    assert activate(ApiClient(), first_token, OWNER_PASSWORD).status_code == 200
    our_rows = _rows_of(ours)
    their_world = build_world(theirs)
    newer: Owner = new_owner(their_world, email=older.email)
    assert newer.company_id == theirs.id
    result = executed(
        "invite_owner", {"person_id": str(newer.person_id)}, their_world.admin
    )
    assert result["kind"] == "new"
    second_token = token_of(UUID(result["invite_id"]))
    assert activate(ApiClient(), second_token, OTHER_PASSWORD).status_code == 200
    assert _rows_of(ours) == our_rows
    email = older.email

    for first, first_password, second, second_password in (
        (ours.id, OWNER_PASSWORD, theirs.id, OTHER_PASSWORD),
        (theirs.id, OTHER_PASSWORD, ours.id, OWNER_PASSWORD),
    ):
        # Start from nothing counted at either.
        assert (
            portal_login(ApiClient(), first, email, first_password).status_code == 200
        )
        assert (
            portal_login(ApiClient(), second, email, second_password).status_code == 200
        )
        for _ in range(4):
            assert portal_login(ApiClient(), first, email, WRONG).status_code == 401
        # The right password of the first, at the second's address, is a
        # failure there and nothing here.
        assert (
            portal_login(ApiClient(), second, email, first_password).status_code == 401
        )
        assert (_failures(first, email), _failures(second, email)) == (4, 1)
        # A success at the second clears the second's count only.
        assert (
            portal_login(ApiClient(), second, email, second_password).status_code == 200
        )
        assert (_failures(first, email), _failures(second, email)) == (4, 0)
        # One more failure at the first is its fifth.
        fifth = portal_login(ApiClient(), first, email, WRONG)
        assert (fifth.status_code, fifth.json()) == (403, LOCKED)
        locked = portal_login(ApiClient(), first, email, first_password)
        assert (locked.status_code, locked.json()) == (403, LOCKED)
        # And the second is still open.
        assert (
            portal_login(ApiClient(), second, email, second_password).status_code == 200
        )
        # Cleared for the next round, as the 15 minutes would.
        AccessAttempt.objects.filter(username=f"portal:{first}:{email}").delete()
