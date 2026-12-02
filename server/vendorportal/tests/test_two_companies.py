"""One email as a vendor's login at two companies (acceptance criterion 5
of docs/specs/m3-5-a-vendors-own-view.md, and vendor portal rules 1 and 2):
a login's email is unique within a company and not across companies, each
company has a sign-in address of its own, and the lockout counts for each
company apart, so that nothing a company does can be blocked by, tell of,
lock or unlock a login somewhere else, and a vendor signed in at one reads
nothing of the other. The sibling of `portal/tests/test_two_companies.py`.

No password and no token stands in an assertion here, or is handed to a
function that asserts: an answer is taken first and the assertion is on
what it holds, so that a failure shows neither.
"""

from typing import Any
from uuid import UUID

import pytest
from axes.models import AccessAttempt

from actions.tests.world import World, build_world, post_command, table_rows
from conftest import ApiClient, CompanyData, TwoCompanies, executed
from tenancy.context import set_company
from tenancy.models import Association, Vendor
from vendorportal.tests.support import (
    OTHER_PASSWORD,
    VENDOR_PASSWORD,
    WRONG,
    activate,
    change_vendor,
    invite,
    login_row,
    new_email,
    new_vendor,
    set_access,
    token_of,
    vendor_login,
    vendor_portal_rows,
)

LINK_PREFIX = "/vendor-portal/activate#token="
INVALID = {"error": "invalid_credentials"}
LOCKED = {"error": "locked"}
ME = "/api/vendor-portal/me"
INVOICES = "/api/vendor-portal/invoices"

# Made up here, for the password a reset sets: long enough and unusual
# enough to pass the password validators, and none of the others.
RESET_PASSWORD = "a-third-vendor-pass-2028"

# Whose a session is, as an answer says it: the email, the company's id and
# the vendor's name.
Whose = tuple[str, str, str]


def _whose(body: dict[str, Any]) -> Whose:
    return body["email"], body["company"]["id"], body["vendor"]["name"]


def _sign_in(
    company_id: UUID, email: str, password: str
) -> tuple[int, dict[str, Any], ApiClient]:
    """A sign-in at one company's address in a new browser: its status, its
    body and the browser. It asserts nothing, so that no failure shows a
    password."""
    client = ApiClient()
    response = vendor_login(client, company_id, email, password)
    body: dict[str, Any] = response.json()
    return response.status_code, body, client


def _opens(company_id: UUID, email: str, password: str) -> tuple[int, Whose, Whose]:
    """A sign-in that must open a session: its status, whose the answer
    says the session is, and whose GET /api/vendor-portal/me then says it
    is. It asserts nothing."""
    status, body, client = _sign_in(company_id, email, password)
    nobody = ("", "", "")
    if status != 200:
        return status, nobody, nobody
    me = client.get(ME)
    return status, _whose(body), _whose(me.json()) if me.status_code == 200 else nobody


def _rows_of(company: CompanyData) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of a company, but for the time its vendors last signed in,
    which a test moves by signing in as them. Leaves that company set."""
    set_company(company.id)
    rows = table_rows()
    rows["vendor_portal_user"] = vendor_portal_rows()["vendor_portal_user"]
    return rows


def _changed(
    before: dict[str, list[tuple[Any, ...]]], after: dict[str, list[tuple[Any, ...]]]
) -> list[str]:
    """The tables whose rows are not what they were: their names alone,
    since a row of a login holds the hash of a password."""
    return sorted(
        table
        for table in before.keys() | after.keys()
        if before.get(table) != after.get(table)
    )


def _failures(company_id: UUID, email: str) -> int:
    """What the lockout has counted for one email at one company."""
    counted = AccessAttempt.objects.filter(
        username=f"vendor:{company_id}:{email}"
    ).values_list("failures_since_start", flat=True)
    return sum(counted)


def _lines(client: ApiClient, query: dict[str, Any] | None = None) -> list[Any]:
    """What a session reads of its invoices: the association and the number
    of each, and then the three sums."""
    page = client.get(INVOICES, query)
    assert page.status_code == 200
    body = page.json()
    return [
        *((item["association_name"], item["invoice_number"]) for item in body["items"]),
        body["summary"],
    ]


@pytest.mark.django_db
def test_same_email_at_two_companies(world: World, two_companies: TwoCompanies) -> None:
    """protects=nothing one company does shows, changes, locks or unlocks a
    vendor's login of another company with the same email, and a vendor
    signed in at one company reads nothing of the other;
    fails_when=an invite, a password, a sign-in or a lockout count at one
    company is refused, answered or altered because of the other company's
    login, or an answer to one company's vendor holds a row of the other's;
    no_claim=two companies; the two passwords differ.
    """
    ours, theirs = world.company, two_companies.b
    admin = world.admin
    # The other company's vendor has a login under this email: the vendor
    # the fixture gave it, which has one bill, is given the email and uses
    # a link. This company's own vendor of the fixture gets the same email.
    email = new_email("shared")
    their_world = build_world(theirs)
    change_vendor(their_world.admin, theirs.vendor_id, email=email)
    their_name = Vendor.objects.values_list("name", flat=True).get(pk=theirs.vendor_id)
    their_association = Association.objects.get(pk=theirs.association_ids[0]).name
    their_first = activate(
        ApiClient(),
        token_of(invite(their_world.admin, theirs.vendor_id)),
        OTHER_PASSWORD,
    )
    assert their_first.status_code == 200
    their_rows = _rows_of(theirs)
    their_login = login_row(theirs.vendor_id)
    assert their_login is not None and their_login.email == email
    set_company(ours.id)
    change_vendor(admin, ours.vendor_id, email=email)
    our_name = Vendor.objects.values_list("name", flat=True).get(pk=ours.vendor_id)
    our_association = Association.objects.get(pk=ours.association_ids[0]).name
    assert our_name != their_name and our_association != their_association
    # A vendor of this company with an email nobody else has, to compare
    # every answer with.
    plain = new_vendor(world)
    ours_is: Whose = (email, str(ours.id), our_name)
    theirs_is: Whose = (email, str(theirs.id), their_name)

    def theirs_is_untouched() -> None:
        changed = _changed(their_rows, _rows_of(theirs))
        assert changed == []
        set_company(ours.id)

    theirs_is_untouched()

    # The invite: made, and answered as for any vendor never invited. The
    # other company's login with this email is no obstacle.
    manager = world.client("manager")
    answers = {}
    for name, vendor_id in (("shared", ours.vendor_id), ("plain", plain.vendor_id)):
        response = post_command(manager, "invite_vendor", {"vendor_id": str(vendor_id)})
        assert response.status_code == 200, name
        result = response.json()["result"]
        assert set(result) == {"invite_id", "expires_at", "kind"}, name
        answers[name] = result
    assert answers["shared"]["kind"] == answers["plain"]["kind"] == "new"
    theirs_is_untouched()

    # The staff's reading and the link: this company's vendor, and nothing
    # of the other company's login.
    readings = {}
    for name, vendor_id in (("shared", ours.vendor_id), ("plain", plain.vendor_id)):
        response = manager.get(f"/api/vendors/{vendor_id}/portal")
        assert response.status_code == 200, name
        reading = response.json()
        readings[name] = (
            reading["portal"],
            reading["invite"]["kind"],
            reading["access_changed_at"],
            reading["login_email"],
        )
    assert readings["shared"] == readings["plain"] == ("invited", "new", None, None)
    taken = manager.post(f"/api/vendor-invites/{answers['shared']['invite_id']}/link")
    assert taken.status_code == 200
    path: str = taken.json()["path"]
    is_a_link = path.startswith(LINK_PREFIX)
    assert is_a_link
    token = path.removeprefix(LINK_PREFIX)
    shown = ApiClient().post("/api/vendor-portal/invite", {"token": token})
    assert shown.status_code == 200
    assert shown.json() == {"name": our_name, "email": email}

    # The password: set as if the other login did not exist, and it signs
    # this company's vendor in.
    client = ApiClient()
    signed = activate(client, token, VENDOR_PASSWORD)
    assert signed.status_code == 200
    assert _whose(signed.json()) == ours_is
    assert _whose(client.get(ME).json()) == ours_is
    theirs_is_untouched()

    # Sign-in: each company's address takes its own password, in any
    # capitals of the email, and refuses the other company's.
    for typed in (email, f"  {email.upper()} "):
        assert typed.strip().lower() == email
        opened = _opens(ours.id, typed, VENDOR_PASSWORD)
        assert opened == (200, ours_is, ours_is), typed
        opened = _opens(theirs.id, typed, OTHER_PASSWORD)
        assert opened == (200, theirs_is, theirs_is), typed
    refused = [
        _sign_in(ours.id, email, OTHER_PASSWORD)[:2],
        _sign_in(theirs.id, email, VENDOR_PASSWORD)[:2],
        _sign_in(ours.id, email, WRONG)[:2],
        _sign_in(theirs.id, email, WRONG)[:2],
    ]
    assert refused == [(401, INVALID)] * 4
    # A success at one company cleared that company's count and left the
    # other's as it was: each stands at the two failures it was just given.
    assert (_failures(ours.id, email), _failures(theirs.id, email)) == (2, 2)
    opened = _opens(theirs.id, email, OTHER_PASSWORD)
    assert opened == (200, theirs_is, theirs_is)
    assert (_failures(ours.id, email), _failures(theirs.id, email)) == (2, 0)
    opened = _opens(ours.id, email, VENDOR_PASSWORD)
    assert opened == (200, ours_is, ours_is)
    assert (_failures(ours.id, email), _failures(theirs.id, email)) == (0, 0)

    # Each reads its own invoices and nothing of the other's: the fixture
    # gave each company's vendor one bill, of that company's own
    # association, and nothing a request says changes whose are read.
    their_status, _, their_session = _sign_in(theirs.id, email, OTHER_PASSWORD)
    our_status, _, our_session = _sign_in(ours.id, email, VENDOR_PASSWORD)
    assert (their_status, our_status) == (200, 200)
    paid = {"count": 1, "cents": 12_500}
    nothing = {"count": 0, "cents": 0}
    sums = {"received": nothing, "approved": nothing, "paid": paid, "days_to_pay": 16}
    ours_reads = [(our_association, "Alder-0001"), sums]
    theirs_reads = [(their_association, "Birch-0001"), sums]
    assert _lines(our_session) == ours_reads
    assert _lines(their_session) == theirs_reads
    other_ids = {
        "vendor_id": str(theirs.vendor_id),
        "company_id": str(theirs.id),
        "association_id": str(theirs.association_ids[0]),
    }
    assert _lines(our_session, other_ids) == ours_reads
    for session, others_word in ((our_session, "Birch"), (their_session, "Alder")):
        for reading_path in (ME, INVOICES):
            text = session.get(reading_path).content.decode()
            assert others_word not in text, reading_path

    # A reset at this company replaces this company's password only.
    set_company(ours.id)
    reset = executed("invite_vendor", {"vendor_id": str(ours.vendor_id)}, admin)
    assert reset["kind"] == "reset"
    used = activate(ApiClient(), token_of(UUID(reset["invite_id"])), RESET_PASSWORD)
    assert used.status_code == 200
    theirs_is_untouched()
    opened = _opens(theirs.id, email, OTHER_PASSWORD)
    assert opened == (200, theirs_is, theirs_is)
    opened = _opens(ours.id, email, RESET_PASSWORD)
    assert opened == (200, ours_is, ours_is)
    old = _sign_in(ours.id, email, VENDOR_PASSWORD)[:2]
    assert old == (401, INVALID)
    # The session the other company's vendor had is still theirs.
    assert _whose(their_session.get(ME).json()) == theirs_is
    assert our_session.get(ME).status_code == 401

    # The lockout. Five failures at this company lock the email here and
    # leave it unlocked there.
    opened = _opens(ours.id, email, RESET_PASSWORD)
    assert opened == (200, ours_is, ours_is)
    statuses = [_sign_in(ours.id, email, WRONG)[0] for _ in range(5)]
    assert statuses == [401, 401, 401, 401, 403]
    locked = _sign_in(ours.id, email, RESET_PASSWORD)[:2]
    assert locked == (403, LOCKED)
    opened = _opens(theirs.id, email, OTHER_PASSWORD)
    assert opened == (200, theirs_is, theirs_is)
    # That success there unlocked nothing here.
    still = _sign_in(ours.id, email, RESET_PASSWORD)[:2]
    assert still == (403, LOCKED)
    theirs_is_untouched()

    # Shutting this company's login shuts this company's login only.
    set_access(admin, ours.vendor_id, False)
    theirs_is_untouched()
    opened = _opens(theirs.id, email, OTHER_PASSWORD)
    assert opened == (200, theirs_is, theirs_is)
    assert _whose(their_session.get(ME).json()) == theirs_is
    assert _lines(their_session) == theirs_reads


@pytest.mark.django_db
def test_a_success_at_one_company_does_not_reset_the_count_at_another(
    world: World, two_companies: TwoCompanies
) -> None:
    """With one email as a vendor's login at two companies: after four
    failures at the first, a success at the second, and one more failure at
    the first, the first answers 403 `locked`. And the other way round,
    with the companies' logins made in the other order."""
    ours, theirs = world.company, two_companies.b
    # This company's login is the older this time; the other company then
    # invites a vendor of its own with that email.
    older = new_vendor(world)
    first_use = activate(
        ApiClient(), token_of(invite(world.admin, older.vendor_id)), VENDOR_PASSWORD
    )
    assert first_use.status_code == 200
    our_rows = _rows_of(ours)
    their_world = build_world(theirs)
    newer = new_vendor(their_world, email=older.email)
    assert newer.company_id == theirs.id
    result = executed(
        "invite_vendor", {"vendor_id": str(newer.vendor_id)}, their_world.admin
    )
    assert result["kind"] == "new"
    second_use = activate(
        ApiClient(), token_of(UUID(result["invite_id"])), OTHER_PASSWORD
    )
    assert second_use.status_code == 200
    changed = _changed(our_rows, _rows_of(ours))
    assert changed == []
    email = older.email

    for first, first_password, second, second_password in (
        (ours.id, VENDOR_PASSWORD, theirs.id, OTHER_PASSWORD),
        (theirs.id, OTHER_PASSWORD, ours.id, VENDOR_PASSWORD),
    ):
        # Start from nothing counted at either.
        started = [
            _sign_in(first, email, first_password)[0],
            _sign_in(second, email, second_password)[0],
        ]
        assert started == [200, 200]
        wrong = [_sign_in(first, email, WRONG)[0] for _ in range(4)]
        assert wrong == [401] * 4
        # The right password of the first, at the second's address, is a
        # failure there and nothing here.
        crossed = _sign_in(second, email, first_password)[0]
        assert crossed == 401
        assert (_failures(first, email), _failures(second, email)) == (4, 1)
        # A success at the second clears the second's count only.
        cleared = _sign_in(second, email, second_password)[0]
        assert cleared == 200
        assert (_failures(first, email), _failures(second, email)) == (4, 0)
        # One more failure at the first is its fifth.
        fifth = _sign_in(first, email, WRONG)[:2]
        assert fifth == (403, LOCKED)
        locked = _sign_in(first, email, first_password)[:2]
        assert locked == (403, LOCKED)
        # And the second is still open.
        still_open = _sign_in(second, email, second_password)[0]
        assert still_open == 200
        # Cleared for the next round, as the 15 minutes would.
        AccessAttempt.objects.filter(username=f"vendor:{first}:{email}").delete()
