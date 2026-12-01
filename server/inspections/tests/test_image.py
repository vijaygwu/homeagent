"""The image endpoint, `GET /api/inspection-photographs/{id}/image`
(docs/specs/m4-7-1-inspections.md, "Reading", 4, and criterion 10): the
one answer of the piece that is not JSON.

It answers a photograph's exact bytes, as the type its own bytes gave,
with eight headers: the type, the length, the tag, which is the SHA-256 in
quotes, `Cache-Control: private, no-cache`, so that every showing asks the
server, `Content-Disposition: inline`, a policy that lets the bytes run
nothing, a policy that keeps them from another origin, and `nosniff`. A
request that names the tag is answered 304. A photograph of another
company, a withdrawn one and an unknown id answer 404, and a request with
no staff session 401, an owner's session of the portal among them.

Every photograph here is added by the system actor, which alone can add a
file the company does not hold. Every test is rolled back.
"""

import hashlib
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import ROLES, World, build_world
from conftest import ApiClient, TwoCompanies
from inspections.tests.reading import (
    MISSING,
    NOT_FOUND,
    UNAUTHORIZED,
    owner_client,
    withdraw,
)
from inspections.tests.support import added, png, start_round, system
from tenancy.context import set_company
from world.management.commands.draw_picture_samples import PLAIN
from world.pictures import draw

# A page of HTML with a script, as the bytes after a PNG's last chunk.
HTML = b"<!doctype html><html><body><script>alert('made up')</script></body></html>"


def _url(photograph_id: UUID | str) -> str:
    return f"/api/inspection-photographs/{photograph_id}/image"


def _tag(content: bytes) -> str:
    """A photograph's tag: the SHA-256 of its bytes, in quotes."""
    return f'"{hashlib.sha256(content).hexdigest()}"'


def _eight(content: bytes) -> dict[str, str]:
    """The eight headers of a photograph's answer, written out."""
    return {
        "Content-Type": "image/png",
        "Content-Length": str(len(content)),
        "ETag": _tag(content),
        "Cache-Control": "private, no-cache",
        "Content-Disposition": "inline",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Cross-Origin-Resource-Policy": "same-origin",
        "X-Content-Type-Options": "nosniff",
    }


def _get(client: ApiClient, photograph_id: UUID | str, **headers: str) -> Any:
    """Ask for a photograph's bytes, with the headers given."""
    return client.client.get(_url(photograph_id), headers=headers)


def _photograph(world: World, content: bytes, walked_on: str = "2025-02-12") -> UUID:
    """A photograph of the fixture's home, added by the system actor to a
    round of that day."""
    return added(
        system(world), start_round(world, walked_on), world.company.unit_ids[0], content
    )


@pytest.mark.django_db
def test_the_image_is_the_exact_bytes_with_the_eight_headers(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 10: a staff member of any role is shown a
    photograph as it was taken in, and the answer says of itself what
    keeps the bytes from being run, kept unasked or used by another
    origin;
    fails_when=for one of the four roles the answer is not 200 with the
    stored bytes, to the byte; one of the eight headers is missing or
    holds another value than the one written here: the type `image/png`,
    the length of the bytes, the SHA-256 in quotes as the tag,
    `private, no-cache`, `inline`, `default-src 'none'; sandbox`,
    `same-origin` and `nosniff`; or a second photograph is answered with
    the first one's bytes or tag;
    no_claim=two photographs, a drawn picture of 800 by 600 and a file
    written out; that a browser obeys the headers is not shown.
    """
    picture = draw(PLAIN)
    other = png(tail=b"Another made-up file.")
    drawn = _photograph(world, picture)
    written = _photograph(world, other, "2025-03-12")

    for role in ROLES:
        for photograph_id, content in ((drawn, picture), (written, other)):
            response = _get(clients[role], photograph_id)
            assert response.status_code == 200, (role, response.content)
            assert response.content == content, role
            for name, value in _eight(content).items():
                assert response.headers.get(name) == value, (role, name)
    assert _tag(picture) != _tag(other)


@pytest.mark.django_db
def test_a_request_that_names_the_tag_is_answered_304(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 10: every showing asks the server, and a
    picture the browser already holds is not sent again;
    fails_when=a request whose `If-None-Match` is the photograph's tag,
    alone or among others, is answered anything but 304 with no byte, or
    the 304 does not name the tag or says another `Cache-Control` than
    `private, no-cache`; or a request that names no tag, another
    photograph's tag or a tag of sixty-four zeros is answered anything
    but 200 with the bytes;
    no_claim=tags compared as they are written, in quotes; a weak tag and
    `*` are not asked.
    """
    picture = png(tail=b"A made-up file.")
    other = png(tail=b"Another made-up file.")
    photograph_id = _photograph(world, picture)
    _photograph(world, other, "2025-03-12")
    client = clients["read_only"]
    zeros = '"' + "0" * 64 + '"'

    for named in (_tag(picture), f"{zeros}, {_tag(picture)}"):
        response = _get(client, photograph_id, **{"If-None-Match": named})
        assert response.status_code == 304, named
        assert response.content == b"", named
        assert response.headers.get("ETag") == _tag(picture), named
        assert response.headers.get("Cache-Control") == "private, no-cache", named

    for named in (_tag(other), zeros, f"{zeros}, {_tag(other)}"):
        response = _get(client, photograph_id, **{"If-None-Match": named})
        assert response.status_code == 200, named
        assert response.content == picture, named
        assert response.headers.get("ETag") == _tag(picture), named
    assert _get(client, photograph_id).content == picture


@pytest.mark.django_db
def test_a_304_states_no_type_and_keeps_what_the_image_says_of_itself(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=inspection rule 4: no answer of the image endpoint states
    a type the photograph's own bytes did not give. A 304 has no bytes,
    so it states no type at all, and a browser keeps the type the bytes
    were first answered with;
    fails_when=the answer to a request that names the tag is anything but
    304, holds a byte, or holds a `Content-Type` header, `text/html` or
    any other; or it does not hold the tag as `ETag`, `Cache-Control:
    private, no-cache`, `Content-Disposition: inline`,
    `Content-Security-Policy: default-src 'none'; sandbox`,
    `Cross-Origin-Resource-Policy: same-origin` or
    `X-Content-Type-Options: nosniff`, each by its name; or the answer
    to a request with another tag, asked after the 304, is anything but
    200 with the bytes and `Content-Type: image/png`;
    no_claim=one photograph, asked by each of the four roles; that a
    browser keeps the first type is not shown. The 304's
    `Content-Length`, which is Django's to set, is not held.
    """
    picture = png(tail=b"A made-up file.")
    photograph_id = _photograph(world, picture)
    zeros = '"' + "0" * 64 + '"'
    # What the image's answer says of itself beside its type and its
    # length, each by name: a 304 says all six.
    kept = {
        "ETag": _tag(picture),
        "Cache-Control": "private, no-cache",
        "Content-Disposition": "inline",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Cross-Origin-Resource-Policy": "same-origin",
        "X-Content-Type-Options": "nosniff",
    }

    for role in ROLES:
        not_modified = _get(
            clients[role], photograph_id, **{"If-None-Match": _tag(picture)}
        )
        assert not_modified.status_code == 304, role
        assert not_modified.content == b"", role
        assert not_modified.headers.get("Content-Type") is None, role
        assert not not_modified.has_header("Content-Type"), role
        for name, value in kept.items():
            assert not_modified.headers.get(name) == value, (role, name)

        # The 200 that follows, for a request with another tag, still
        # says what the bytes are.
        sent = _get(clients[role], photograph_id, **{"If-None-Match": zeros})
        assert sent.status_code == 200, role
        assert sent.content == picture, role
        assert sent.headers.get("Content-Type") == "image/png", role
        for name, value in kept.items():
            assert sent.headers.get(name) == value, (role, name)


@pytest.mark.django_db
def test_another_companys_a_withdrawn_and_an_unknown_photograph_answer_404(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=criterion 10 and the company's fence: a photograph is
    shown to its own company alone, and a withdrawn one to nobody;
    fails_when=a photograph of another company, a withdrawn one or an id
    no photograph has is answered anything but 404 `not found`, for one
    of the four roles, with or without its tag named, or the answer holds
    a byte of a picture; or the other company's own staff, or this
    company's before the withdrawal, are not answered the bytes, so that
    the 404 would be the id's fault;
    no_claim=one photograph of each kind; the withdrawal is made by the
    admin on a copy that takes in a photograph from a person.
    """
    picture = png(tail=b"A made-up file.")
    kept = _photograph(world, picture)
    gone = _photograph(world, picture, "2025-03-12")
    other = build_world(two_companies.b)
    theirs = _photograph(other, picture)
    their_client = other.client("admin")
    assert _get(their_client, theirs).content == picture
    set_company(world.company.id)
    assert _get(clients["admin"], gone).content == picture
    withdraw(world, gone)

    for role in ROLES:
        for photograph_id in (theirs, gone, MISSING):
            for headers in ({}, {"If-None-Match": _tag(picture)}):
                response = _get(clients[role], photograph_id, **headers)
                assert response.status_code == 404, (role, photograph_id, headers)
                assert response.json() == NOT_FOUND, (role, photograph_id)
                assert response.headers["Content-Type"].startswith("application/json")
        # The one that is neither is still shown.
        assert _get(clients[role], kept).content == picture, role
    # And the other company's staff are answered none of this company's.
    assert _get(their_client, kept).status_code == 404
    assert _get(their_client, theirs).status_code == 200


@pytest.mark.django_db
def test_the_image_needs_a_staff_session(world: World) -> None:
    """protects=criterion 10 and portal rule 2: a photograph of a home is
    shown to the staff, and an owner's session opens no image, the one of
    the owner's own home among them;
    fails_when=a request with no session, or with the session of the
    owner of the very home the photograph is of, is answered anything but
    401 `Unauthorized`, with its tag named or not, or the answer holds a
    byte of the picture;
    no_claim=one owner, the fixture's, signed in to the portal of the
    photograph's own company; a staff member's request, last, shows the
    address was one that answers.
    """
    picture = png(tail=b"A made-up file.")
    photograph_id = _photograph(world, picture)
    owner = owner_client(world)

    for who, client in (("nobody", ApiClient()), ("the home's owner", owner)):
        for headers in ({}, {"If-None-Match": _tag(picture)}):
            response = _get(client, photograph_id, **headers)
            assert response.status_code == 401, (who, headers)
            assert response.json() == UNAUTHORIZED, who
            assert picture not in response.content, who
    assert owner.get("/api/portal/me").status_code == 200
    assert _get(world.client("read_only"), photograph_id).content == picture


@pytest.mark.django_db
def test_a_png_that_holds_html_is_answered_as_a_png(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 10 and inspection rule 4: no file is answered
    with a type its own bytes did not give, so a file that is a PNG at its
    head and a page of HTML after its last chunk is shown as a picture
    and run as nothing;
    fails_when=such a file, added by the system actor, is answered with
    another type than `image/png`, without `nosniff`, without the policy
    `default-src 'none'; sandbox`, as anything but `inline`, or with
    other bytes than were stored, whatever type the request says it
    takes;
    no_claim=one file, whose HTML stands after the end chunk; that a
    browser then runs nothing is the headers' to bring about and is not
    shown here.
    """
    content = png(tail=HTML)
    assert content.endswith(HTML)
    photograph_id = _photograph(world, content)

    for accept in ("*/*", "text/html", "text/html,application/xhtml+xml"):
        response = _get(clients["manager"], photograph_id, Accept=accept)
        assert response.status_code == 200, accept
        assert response.content == content, accept
        for name, value in _eight(content).items():
            assert response.headers.get(name) == value, (accept, name)
