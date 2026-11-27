"""Serves the built screens: the files of `settings.SCREENS_DIR`, and the
screens' one page for every address a person may open or reload.

One view, for the two routes of homeagent/urls.py. It changes nothing, so
it is exempt from the forgery check, and it reads no database and is kept
out of the transaction every other view runs in: a page, an asset and a
stranger's probe open no connection, and the sign-in page is answered while
the database is down.

While `settings.SCREENS_DIR` is None the view raises the not-found error,
which is what an unknown path gets with no screens at all. With a folder
set, for the path of a request, in this order
(docs/specs/h1-demo-hosting.md, "Serving the screens"):

1. A method other than GET and HEAD answers 405. A path that holds a NUL
   character or a line feed answers 404.
2. `assets` and what is under it: a regular file there, at any depth, is
   answered to be kept for a year, since its name holds a hash of its
   content. Anything else answers 404, never the page.
3. A first segment that begins with a dot answers 404. A path of one
   segment that names a regular file directly in the folder is answered
   with that file, not to be kept.
4. Every other path is answered with `index.html`, not to be kept.

Nothing is taken from outside the folder: a name that leads out of it, by
`..`, by a slash at its start or by a symbolic link, answers 404. A file is
answered whole each time, and HEAD is answered as GET with no body.
"""

import mimetypes
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt

ASSETS = "assets"
INDEX = "index.html"
INDEX_TYPE = "text/html; charset=utf-8"
UNKNOWN_TYPE = "application/octet-stream"
# A refusal's own few words.
PLAIN_TYPE = "text/plain; charset=utf-8"
# A built asset's name holds a hash of its content, so it never changes.
KEEP = "public, max-age=31536000, immutable"
# Asked for again each time: the page names the assets of the current build.
ASK_AGAIN = "no-cache"
# A refusal is never kept, a missing asset's among them.
NEVER_KEEP = "no-store"
# On every answer of the view. Django's SecurityMiddleware adds
# `X-Content-Type-Options: nosniff` to them as to every other answer.
HEADERS = {"X-Robots-Tag": "noindex, nofollow", "X-Frame-Options": "DENY"}
METHODS = ("GET", "HEAD")
# A path that holds either is never answered with a file or with the page.
REFUSED_CHARACTERS = ("\x00", "\n")


@csrf_exempt
@transaction.non_atomic_requests
def serve(request: HttpRequest) -> HttpResponse:
    """Answer a path with a built file, with the screens' one page, or with
    a refusal. The path is the request's own, whatever the route matched."""
    folder: Path | None = settings.SCREENS_DIR
    if folder is None:
        raise Http404
    head = request.method == "HEAD"
    # 1. The method, then the two characters no path may hold.
    if request.method not in METHODS:
        refusal = _answer(b"Method not allowed\n", PLAIN_TYPE, NEVER_KEEP, 405, False)
        refusal.headers["Allow"] = ", ".join(METHODS)
        return refusal
    path = request.path_info.removeprefix("/")
    if any(character in path for character in REFUSED_CHARACTERS):
        return _not_found(head)
    first, slash, rest = path.partition("/")
    # 2. `assets` and what is under it: a file, or 404.
    if first == ASSETS:
        segments = rest.split("/")
        if not slash or any(_hidden_or_empty(segment) for segment in segments):
            return _not_found(head)
        file = _file_inside(folder, folder.joinpath(ASSETS, *segments))
        if file is None:
            return _not_found(head)
        return _file(file, _content_type(segments[-1]), KEEP, head)
    # 3. Nothing hidden is answered; a file directly in the folder is.
    if first.startswith("."):
        return _not_found(head)
    if not slash and first and first != INDEX:
        candidate = folder / first
        file = _file_inside(folder, candidate)
        if file is not None:
            return _file(file, _content_type(first), ASK_AGAIN, head)
        if _leads_out(folder, candidate):
            return _not_found(head)
    # 4. Every other path gets the page. No file name is taken from the path.
    index = _file_inside(folder, folder / INDEX)
    if index is None:
        return _not_found(head)
    return _file(index, INDEX_TYPE, ASK_AGAIN, head)


def _hidden_or_empty(segment: str) -> bool:
    """A segment no asset's name holds: an empty one, as a doubled or a last
    slash leaves, and one that begins with a dot, `..` among them."""
    return segment == "" or segment.startswith(".")


def _file_inside(folder: Path, candidate: Path) -> Path | None:
    """`candidate` with every symbolic link followed, when that is a regular
    file inside `folder`; otherwise None. A name the file system will not
    look up, such as one of 300 characters, names no file."""
    try:
        resolved = candidate.resolve()
        if resolved.is_relative_to(folder.resolve()) and resolved.is_file():
            return resolved
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def _leads_out(folder: Path, candidate: Path) -> bool:
    """Whether `candidate` is a symbolic link that leads out of `folder`."""
    try:
        return candidate.is_symlink() and not candidate.resolve().is_relative_to(
            folder.resolve()
        )
    except (OSError, RuntimeError, ValueError):
        return False


def _content_type(name: str) -> str:
    """A file's content type, worked out from its name. A text is sent as
    UTF-8, which is what the build writes."""
    guessed, encoding = mimetypes.guess_type(name)
    if guessed is None or encoding is not None:
        return UNKNOWN_TYPE
    if guessed.startswith("text/"):
        return f"{guessed}; charset=utf-8"
    return guessed


def _file(file: Path, content_type: str, cache: str, head: bool) -> HttpResponse:
    """The whole file, or 404 when it has gone since it was looked up."""
    try:
        content = file.read_bytes()
    except OSError:
        return _not_found(head)
    return _answer(content, content_type, cache, 200, head)


def _not_found(head: bool) -> HttpResponse:
    return _answer(b"Not found\n", PLAIN_TYPE, NEVER_KEEP, 404, head)


def _answer(
    content: bytes, content_type: str, cache: str, status: int, head: bool
) -> HttpResponse:
    """An answer of the view, with the headers every one of them carries.
    To HEAD it has no body, and the length the body would have had."""
    response = HttpResponse(
        b"" if head else content, content_type=content_type, status=status
    )
    response.headers["Content-Length"] = str(len(content))
    response.headers["Cache-Control"] = cache
    for name, value in HEADERS.items():
        response.headers[name] = value
    return response
