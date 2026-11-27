"""The view that serves the built screens (H1-3), and the API beside it
(H1-4).

A folder made in each test stands for the built screens. The client
enforces the forgery check, as a browser meets it. But for the two tests
that ask the API, no test here is given the database: a view that opened a
connection, or ran in the transaction every other view runs in, would fail
them.
"""

from pathlib import Path
from typing import Any

import pytest
from django.http import Http404
from django.test import Client, RequestFactory
from django.views.defaults import page_not_found
from pytest_django.fixtures import Settings

from homeagent import screens

INDEX = b"<!doctype html><title>homeagent</title><div id=root></div>\n"
APP_JS = b"console.log('homeagent');\n"
APP_CSS = b"body { margin: 0; }\n"
CHUNK_JS = b"export const chunk = 1;\n"
UNKNOWN = b"\x00\x01 a file of no known kind\n"
ICON = b"\x00\x00\x01\x00 not really an icon\n"
HIDDEN = b"hidden\n"
SECRET = b"outside the folder\n"

HTML = "text/html; charset=utf-8"
JAVASCRIPT = "text/javascript; charset=utf-8"
KEPT = "public, max-age=31536000, immutable"
ROBOTS = "noindex, nofollow"
LONG = "a" * 300

# Every body the folder, or the file outside it, could give out.
BODIES = (INDEX, APP_JS, APP_CSS, CHUNK_JS, UNKNOWN, ICON, HIDDEN, SECRET)


@pytest.fixture
def folder(tmp_path: Path, settings: Settings) -> Path:
    """Built screens, made here, with `SCREENS_DIR` set to them: the page,
    an icon, a folder, assets at two depths, a hidden file at each level, a symbolic
    link at each level that stays inside the folder and one that leads out
    of it, and a file outside for those to lead to."""
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_bytes(SECRET)
    dist = tmp_path / "dist"
    assets = dist / "assets"
    (assets / "sub").mkdir(parents=True)
    (dist / "pages").mkdir()
    (dist / "index.html").write_bytes(INDEX)
    (dist / "favicon.ico").write_bytes(ICON)
    (dist / ".hidden").write_bytes(HIDDEN)
    (assets / "app.js").write_bytes(APP_JS)
    (assets / "app.css").write_bytes(APP_CSS)
    (assets / "data.unknownkind").write_bytes(UNKNOWN)
    (assets / ".hidden").write_bytes(HIDDEN)
    (assets / "sub" / "chunk.js").write_bytes(CHUNK_JS)
    (assets / "inside.js").symlink_to(assets / "sub" / "chunk.js")
    (assets / "outside.js").symlink_to(outside / "secret.txt")
    (dist / "inside.txt").symlink_to(assets / "app.css")
    (dist / "outside.txt").symlink_to(outside / "secret.txt")
    settings.SCREENS_DIR = dist
    return dist


@pytest.fixture
def client() -> Client:
    """A client that enforces the forgery check and brings no cookie."""
    return Client(enforce_csrf_checks=True)


def raw_get(client: Client, path_info: str) -> Any:
    """GET with `path_info` handed to the server as it is: the test client
    would read `//etc/passwd` as a host."""
    return client.get("/", PATH_INFO=path_info)


def assert_view_headers(response: Any) -> None:
    """The two headers every answer of the view carries, and no cookie."""
    assert response.headers["X-Robots-Tag"] == ROBOTS
    assert response.headers["X-Frame-Options"] == "DENY"
    assert not response.cookies
    assert "Set-Cookie" not in response.headers


def assert_page(response: Any) -> None:
    """The screens' one page, not to be kept."""
    assert response.status_code == 200
    assert response.content == INDEX
    assert response.headers["Content-Type"] == HTML
    assert response.headers["Cache-Control"] == "no-cache"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert_view_headers(response)


def assert_file(response: Any, content: bytes, content_type: str, cache: str) -> None:
    assert response.status_code == 200
    assert response.content == content
    assert response.headers["Content-Type"] == content_type
    assert response.headers["Cache-Control"] == cache
    assert response.headers["Content-Length"] == str(len(content))
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert_view_headers(response)


def assert_refused(response: Any) -> None:
    """A 404 of the view: never the page, never a file, never kept."""
    assert response.status_code == 404
    assert not any(body in response.content for body in BODIES)
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert_view_headers(response)


def test_screens_are_served(folder: Path, client: Client) -> None:
    """protects=a person who opens or reloads any page gets the screens;
    fails_when=a page address answers 404, or an asset is served without
    its headers;
    no_claim=a folder made in the test stands for the built screens.
    """
    # Any address a person may open or reload is the page.
    for path in ("/", "/associations", "/portal/signin/abc", "/a/b/c", "/index.html"):
        assert_page(client.get(path))
    # So is a path that takes no file name from the folder.
    for path in ("/a/..", "/favicon.ico/", f"/{LONG}", "/pages", "/apiary", "/API/"):
        assert_page(client.get(path))
    assert_page(raw_get(client, "//etc/passwd"))
    # A path that begins with two slashes has an empty first segment: it
    # names no file, not even one that is there under its other segments.
    for path_info in ("//assets/app.js", "//favicon.ico", "//.hidden", "///"):
        assert_page(raw_get(client, path_info))
    # A carriage return is a character like any other.
    for path in ("/a%0Db", "/%0D", "/associations%0D"):
        assert_page(client.get(path))

    # An asset is kept for a year, at any depth, with a type from its name.
    assert_file(client.get("/assets/app.js"), APP_JS, JAVASCRIPT, KEPT)
    assert_file(client.get("/assets/app.css"), APP_CSS, "text/css; charset=utf-8", KEPT)
    assert_file(client.get("/assets/sub/chunk.js"), CHUNK_JS, JAVASCRIPT, KEPT)
    assert_file(
        client.get("/assets/data.unknownkind"),
        UNKNOWN,
        "application/octet-stream",
        KEPT,
    )
    # A file directly in the folder is answered, and asked for again.
    icon = client.get("/favicon.ico")
    assert_file(icon, ICON, icon.headers["Content-Type"], "no-cache")
    assert icon.headers["Content-Type"].startswith("image/")

    # A symbolic link that stays inside the folder is followed.
    assert_file(client.get("/assets/inside.js"), CHUNK_JS, JAVASCRIPT, KEPT)
    assert_file(
        client.get("/inside.txt"), APP_CSS, "text/plain; charset=utf-8", "no-cache"
    )

    # A file is answered whole each time: no answer depends on a header
    # that asks whether it has changed, or for a part of it.
    conditions = (
        {"If-Modified-Since": "Fri, 01 Jan 2100 00:00:00 GMT"},
        {"If-None-Match": "*"},
        {"Range": "bytes=0-0"},
    )
    for headers in conditions:
        assert_file(
            client.get("/assets/app.js", headers=headers), APP_JS, JAVASCRIPT, KEPT
        )
        again = client.get("/favicon.ico", headers=headers)
        assert_file(again, ICON, icon.headers["Content-Type"], "no-cache")
        assert_page(client.get("/", headers=headers))

    # A request that brings a well-formed pair of cookies gets none back.
    client.cookies["csrftoken"] = "a1B2" * 8
    client.cookies["sessionid"] = "c3d4" * 8
    assert_page(client.get("/associations"))
    assert_file(client.get("/assets/app.js"), APP_JS, JAVASCRIPT, KEPT)
    assert_refused(client.get("/assets/nope.js"))


# Each of these answers 404 and never the page.
NOT_FOUND = (
    "/assets",
    "/assets/",
    # A missing asset, at any depth.
    "/assets/nope.js",
    "/assets/sub/nope.js",
    "/assets/x/y/z.js",
    # A folder is not a file.
    "/assets/sub",
    "/assets/sub/",
    # Out of `assets/`, and out of the folder: plain, encoded, and doubly
    # encoded, which is another path and names no asset.
    "/assets/../index.html",
    "/assets/%2e%2e/index.html",
    "/assets/%252e%252e/index.html",
    "/assets/../../outside/secret.txt",
    "/assets//etc/passwd",
    "/assets/%2Fetc/passwd",
    # A segment that is empty or begins with a dot, even when the name
    # stays inside and names a file.
    "/assets/sub/../app.js",
    "/assets/a/../app.js",
    "/assets/./app.js",
    "/assets/app.js/",
    "/assets//app.js",
    "/assets/.hidden",
    # A NUL character, and a name the file system will not look up.
    "/assets/%00",
    "/%00",
    "/a%00b",
    f"/assets/{LONG}",
    # A carriage return is a character like any other: here, of a name no
    # asset has.
    "/assets/app.js%0D",
    # Nothing hidden, whether or not it is there.
    "/.hidden",
    "/.nothing-of-this-name",
    "/.git/config",
    "/.env",
    "/..",
    "/.",
    "/../outside/secret.txt",
    # A symbolic link that leads out of the folder.
    "/assets/outside.js",
    "/outside.txt",
)


@pytest.mark.parametrize("path", NOT_FOUND)
def test_screens_serve_nothing_else(folder: Path, client: Client, path: str) -> None:
    """protects=no file outside the built screens is given out, and nothing
    under `assets/` is answered with the page;
    fails_when=a path leads out of the folder, or a missing asset answers
    200;
    no_claim=one folder.
    """
    assert_refused(client.get(path))
    head = client.head(path)
    assert head.status_code == 404
    assert head.headers["Cache-Control"] == "no-store"
    assert_view_headers(head)


@pytest.mark.parametrize("path", ("/a%0Ab", "/assets/app.js%0A", "/%0A", "/a%0A"))
def test_a_path_with_a_line_feed_is_never_answered_with_a_file(
    folder: Path, client: Client, path: str
) -> None:
    """A path that holds a line feed answers 404: from the view, with its
    headers, or from Django, whose routes stop at one, without them."""
    response = client.get(path)
    assert response.status_code == 404
    assert not any(body in response.content for body in BODIES)
    if "X-Robots-Tag" in response.headers:
        assert_refused(response)
    else:
        assert "X-Frame-Options" not in response.headers


def test_a_line_feed_that_reaches_the_view_is_refused(folder: Path) -> None:
    """The view itself refuses a path that holds a line feed, whatever the
    routes let through to it."""
    for path in ("/assets/app.js\n", "/a\nb", "/\n", "/favicon.ico\n"):
        request = RequestFactory().get("/")
        request.path_info = path
        # The view is called with no middleware around it, so only what it
        # sets itself is here.
        response = screens.serve(request)
        assert response.status_code == 404
        assert not any(body in response.content for body in BODIES)
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Robots-Tag"] == ROBOTS
        assert response.headers["X-Frame-Options"] == "DENY"


@pytest.mark.parametrize("path", ("/", "/assets/app.js", "/assets/nope.js", "/.env"))
def test_only_get_and_head_are_answered(
    folder: Path, client: Client, path: str
) -> None:
    """POST, PUT and DELETE answer 405 with `Allow: GET, HEAD`, and not the
    403 of a failed forgery check, whatever the path."""
    for method in (client.post, client.put, client.delete, client.patch):
        response = method(path)
        assert response.status_code == 405
        assert response.headers["Allow"] == "GET, HEAD"
        assert response.headers["Cache-Control"] == "no-store"
        assert not any(body in response.content for body in BODIES)
        assert_view_headers(response)


@pytest.mark.parametrize(
    "path",
    (
        "/",
        "/associations",
        "/assets/app.js",
        "/favicon.ico",
        "/assets/nope.js",
        "/.env",
    ),
)
def test_head_answers_as_get(folder: Path, client: Client, path: str) -> None:
    """HEAD answers with GET's status, content type, cache header and the
    view's two headers."""
    got, head = client.get(path), client.head(path)
    assert head.status_code == got.status_code
    for name in ("Content-Type", "Cache-Control", "X-Robots-Tag", "X-Frame-Options"):
        assert head.headers[name] == got.headers[name]
    assert head.content == b""
    assert_view_headers(head)


def test_head_has_no_body_from_the_view_itself(folder: Path) -> None:
    """The view sends no body for HEAD: shown without the test client, which
    would take a body away. The length is the one GET's body has."""
    for path in ("/", "/assets/app.js", "/assets/nope.js"):
        head = screens.serve(RequestFactory().head(path))
        got = screens.serve(RequestFactory().get(path))
        assert head.status_code == got.status_code
        assert head.content == b""
        assert got.content != b""
        assert head.headers["Content-Length"] == str(len(got.content))
        assert head.headers["Content-Type"] == got.headers["Content-Type"]


def test_a_hidden_name_is_refused_whether_or_not_it_is_there(
    folder: Path, client: Client
) -> None:
    """`/.hidden` answers 404 with a file of that name in the folder and
    without one, and so does `/assets/.hidden`: what a path with a hidden
    segment gets does not say whether the file exists."""
    there = [client.get(path) for path in ("/.hidden", "/assets/.hidden")]
    (folder / ".hidden").unlink()
    (folder / "assets" / ".hidden").unlink()
    gone = [client.get(path) for path in ("/.hidden", "/assets/.hidden")]
    for with_file, without in zip(there, gone, strict=True):
        assert_refused(with_file)
        assert_refused(without)
        assert with_file.content == without.content
        assert dict(with_file.headers) == dict(without.headers)


def test_no_page_without_an_index(folder: Path, client: Client) -> None:
    """With a folder that holds no `index.html`, `/` answers 404, and so
    does every address that would have got the page. With one that is a
    symbolic link out of the folder, the same."""
    (folder / "index.html").unlink()
    for path in ("/", "/associations", "/index.html", "/a/b/c"):
        assert_refused(client.get(path))
    # The assets are still answered.
    assert client.get("/assets/app.js").status_code == 200

    (folder / "index.html").symlink_to(folder.parent / "outside" / "secret.txt")
    for path in ("/", "/associations", "/index.html"):
        assert_refused(client.get(path))


API_PATHS = ("/api", "/api/", "/api/nope", "/api/auth/csrf")


def api_answers(client: Client) -> list[tuple[str, str, int, bytes, str | None]]:
    """What each of the four paths answers to GET and to POST, with no
    forgery token sent."""
    answers = []
    for method in ("GET", "POST"):
        for path in API_PATHS:
            response = client.generic(method, path)
            answers.append(
                (
                    method,
                    path,
                    response.status_code,
                    response.content,
                    response.headers.get("Location"),
                )
            )
    return answers


@pytest.mark.django_db
def test_api_answers_as_before(settings: Settings, folder: Path) -> None:
    """protects=serving the screens changes no answer of the API;
    fails_when=a path under `api` answers differently with the folder set;
    no_claim=four paths, two methods.
    """
    with_folder = api_answers(Client(enforce_csrf_checks=True))
    settings.SCREENS_DIR = None
    without_folder = api_answers(Client(enforce_csrf_checks=True))
    assert with_folder == without_folder

    # And they are what `main` answers, written out here.
    found = [(method, path, status) for method, path, status, _, _ in with_folder]
    assert found == [
        ("GET", "/api", 301),
        ("GET", "/api/", 404),
        ("GET", "/api/nope", 404),
        ("GET", "/api/auth/csrf", 204),
        ("POST", "/api", 301),
        ("POST", "/api/", 403),
        ("POST", "/api/nope", 404),
        ("POST", "/api/auth/csrf", 405),
    ]
    by_call = {
        (method, path): (content, location)
        for method, path, _, content, location in with_folder
    }
    assert by_call[("GET", "/api")][1] == "/api/"
    assert by_call[("POST", "/api")][1] == "/api/"
    assert by_call[("POST", "/api/")][0] == b'{"error": "csrf_failed"}'
    # No answer of the API is the view's: none is the page, and none has
    # its headers.
    client = Client(enforce_csrf_checks=True)
    settings.SCREENS_DIR = folder
    for method in ("GET", "POST"):
        for path in API_PATHS:
            response = client.generic(method, path)
            assert response.content != INDEX
            assert "X-Robots-Tag" not in response.headers


@pytest.mark.parametrize("path", ("/", "/assets/app.js", "/a/b", "/favicon.ico"))
def test_no_screens_without_a_folder(
    settings: Settings, client: Client, path: str
) -> None:
    """With no folder set, every path answers what an unknown path gets on
    `main`, to GET and to POST: the status 404 and the body of Django's own
    not-found page, with neither of the view's two headers."""
    settings.SCREENS_DIR = None
    for method in ("GET", "POST", "HEAD", "PUT", "DELETE"):
        response = client.generic(method, path)
        assert response.status_code == 404
        request = RequestFactory().generic(method, path)
        expected = page_not_found(request, Http404())
        if method != "HEAD":
            assert response.content == expected.content
            assert b"Not Found" in response.content
        assert response.headers["Content-Type"] == expected.headers["Content-Type"]
        assert "X-Robots-Tag" not in response.headers
        assert "X-Frame-Options" not in response.headers
        assert "Allow" not in response.headers
        assert not response.cookies
