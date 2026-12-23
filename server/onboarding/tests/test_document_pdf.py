"""A PDF sent to the form Add a document: who may, that a refusal comes before
the file is touched, and that nothing of it is kept
(docs/specs/m5-2-a-pdf-that-holds-text.md, tests 5 and 6). How the file is read
is `pdfreading/tests/`'s.

Every PDF is made up and written by code. Every test is rolled back.
"""

import logging
import tempfile
from contextlib import ExitStack
from pathlib import Path
from typing import Any, NoReturn
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.urls import resolve

from actions.tests.world import World, build_world, table_counts
from conftest import ApiClient, TwoCompanies
from onboarding import api
from pdfreading import run
from pdfreading.report import Refused
from pdfreading.tests import pdfs
from tenancy.context import set_company

pytestmark = pytest.mark.django_db

PDF = "application/pdf"
PROSE = pdfs.text(pdfs.prose())
FORMS = (
    PDF,
    "multipart/form-data; boundary=made-up",
    "application/x-www-form-urlencoded",
)


class Unreadable:
    """A request's body that says so when anything reads it."""

    def read(self, *_args: Any) -> NoReturn:
        raise AssertionError("the body was read")

    readline = read
    readlines = read


def address(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/document-pdf"


def send(
    client: ApiClient,
    association_id: UUID,
    data: bytes,
    content_type: str = PDF,
    csrf: bool = True,
    **environ: Any,
) -> Any:
    return client.client.post(
        address(association_id),
        data=data,
        content_type=content_type,
        headers={"X-CSRFToken": client.csrf_token()} if csrf else {},
        **environ,
    )


def unread(client: ApiClient, association_id: UUID, **changed: Any) -> tuple[int, str]:
    """The answer to a call whose body cannot be read."""
    environ: dict[str, Any] = {"wsgi.input": Unreadable(), **changed}
    answer = send(client, association_id, b"%PDF-1.4", **environ)
    return answer.status_code, answer.json()["detail"]


@pytest.mark.parametrize("content_type", FORMS)
def test_a_refusal_comes_before_the_file_is_touched(
    world: World, two_companies: TwoCompanies, settings: Any, content_type: str
) -> None:
    """protects=test 5 of the spec: whoever may not send a PDF, and everybody
    on a copy that takes in no document, is refused before a byte of the file
    is read, also where it is sent as a form;
    fails_when=anything reads the body, or another answer comes;
    no_claim=the web server takes the bytes in from the network before the app
    is asked, and drops them.
    """
    settings.DOCUMENT_ENTRY = True
    home = world.association_id
    as_it_is = {"content_type": content_type}
    for role in ("accountant", "read_only"):
        assert unread(world.client(role), home, **as_it_is) == (403, "forbidden")
    theirs = build_world(two_companies.b).client("admin")
    assert unread(theirs, home, **as_it_is) == (404, "not found")
    manager = world.client("manager")
    assert unread(manager, uuid4(), **as_it_is) == (404, "not found")
    assert unread(ApiClient(), home, **as_it_is)[0] == 401
    assert unread(ApiClient(), home, csrf=False, **as_it_is)[0] == 403
    assert unread(manager, home, csrf=False, **as_it_is)[0] == 403
    settings.DOCUMENT_ENTRY = False
    for role in ("admin", "manager"):
        got = unread(world.client(role), home, **as_it_is)
        assert got == (403, "document_entry_off"), role


def test_what_is_no_pdf_by_its_own_word_is_refused_unread(
    world: World, settings: Any
) -> None:
    """protects=step 5 of the upload: the kind and the size a request gives of
    itself are looked at before its body;
    fails_when=another kind is taken, a body of no said size or of too great a
    one is read, or a size that is no number is a fault of the server's;
    no_claim=that no more than the said size is read is the web server's.
    """
    settings.DOCUMENT_ENTRY = True
    client, home = world.client("manager"), world.association_id
    others = [*FORMS[1:], "application/json", "application/pdf; charset=utf-8", ""]
    for kind in others:
        got = unread(client, home, content_type=kind)
        assert got == (415, "not_sent_as_a_pdf"), kind
    for size in ("", "-1", "ten", "\u0663"):
        got = unread(client, home, CONTENT_LENGTH=size)
        assert got == (411, "length_required"), size
    for size in (str(run.MOST_FILE_BYTES + 1), "9" * 5000):
        got = unread(client, home, CONTENT_LENGTH=size)
        assert got == (413, "pdf_too_large")


def test_a_pdf_is_read_page_by_page(world: World, settings: Any) -> None:
    """protects=the answer the page is made from, for a file larger than the
    product takes in any other request;
    fails_when=the shape changes, a page is missing, or the limit on other
    requests stops it;
    no_claim=how well a page is read is not looked at here.
    """
    settings.DOCUMENT_ENTRY = True
    heavy = pdfs.Page(PROSE.content + b"%" + b"x" * 3_000_000 + b"\n")
    data = pdfs.pdf([PROSE, pdfs.text(["Few words."]), heavy])
    assert len(data) > settings.DATA_UPLOAD_MAX_MEMORY_SIZE
    answer = send(world.client("manager"), world.association_id, data)
    assert answer.status_code == 200, answer.content
    body = answer.json()
    assert set(body) == {"pages", "hyphens", "repaired", "attachments"}
    assert [(page["page"], page["state"]) for page in body["pages"]] == [
        (1, "read"),
        (2, "little"),
        (3, "read"),
    ]
    assert body["pages"][1] == {
        "page": 2,
        "lines": [{"text": "Few words.", "repeated": False}],
        "state": "little",
        "doubts": [],
        "has_picture": False,
        "raised": [],
    }


def _tables_that_hold(marker: str) -> list[str]:
    """Every table with a row that holds the marker in any column. The company
    must be set. That it sees a text that is kept is shown by
    `homeagent/tests/test_document_refused_unread.py`, whose own it is."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT c.relname FROM pg_class c "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') "
            "AND has_table_privilege(c.oid, 'SELECT') ORDER BY c.relname"
        )
        tables = [name for (name,) in cursor.fetchall()]
        assert {"audit_entry", "document", "document_section"} <= set(tables)
        held = []
        for table in tables:
            cursor.execute(
                f'SELECT EXISTS (SELECT 1 FROM "{table}" AS one '
                "WHERE position(%s in one::text) > 0)",
                [marker],
            )
            if cursor.fetchone()[0]:
                held.append(table)
    return held


@pytest.mark.parametrize(
    ("kind", "code", "detail"),
    [
        ("read", 200, None),
        ("off", 403, "document_entry_off"),
        ("no pdf", 422, "not_a_pdf"),
        ("broken", 422, "pdf_broken"),
        ("protected", 422, "pdf_protected"),
        ("a reader that fails", 422, "pdf_reader_failed"),
        ("no lock", 503, "pdf_reader_unavailable"),
    ],
)
def test_nothing_of_a_pdf_is_kept(
    world: World,
    settings: Any,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    kind: str,
    code: int,
    detail: str | None,
) -> None:
    """protects=test 6 of the spec: of a PDF that was read or refused no word,
    no name and no trace is left: no row, no audit entry, no file, and no log
    line but the code, the seconds and the size;
    fails_when=a word of the file stands in any table or log line, a row or a
    file is added, or the answer is another;
    no_claim=what a proxy in front of the app writes is not seen.
    """
    settings.DOCUMENT_ENTRY = kind != "off"
    marker = f"marigold{uuid4().hex}"
    page = pdfs.text([f"A boat is painted {marker}.", *pdfs.prose()])
    data = {
        "no pdf": f"{marker} is no PDF".encode(),
        "broken": f"%PDF-1.4 {marker}".encode(),
        "protected": pdfs.pdf([page], trailer=pdfs.PROTECTION),
    }.get(kind, pdfs.pdf([page]))
    if kind in ("a reader that fails", "no lock"):
        child = tmp_path / "child.py"
        ends = 3 if kind == "no lock" else 1
        child.write_text(
            "import sys\nprint(sys.stdin.buffer.read())\n"
            "print(sys.argv, file=sys.stderr)\n"
            f"sys.exit({ends})\n"
        )
        monkeypatch.setattr(run, "CHILD", child)
    folder = tmp_path / "temporary"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    client = world.client("manager")
    client.csrf_token()
    set_company(world.company.id)
    before = table_counts()
    caplog.clear()
    with ExitStack() as levels:
        levels.enter_context(caplog.at_level(logging.DEBUG))
        for name, logger in list(logging.root.manager.loggerDict.items()):
            if isinstance(logger, logging.Logger):
                levels.enter_context(caplog.at_level(logging.DEBUG, logger=name))
        answer = send(client, world.association_id, data)
        lines = [caplog.text, *(str(vars(record)) for record in caplog.records)]
    assert answer.status_code == code, answer.content
    if detail is None:
        assert marker in str(answer.json())
    else:
        assert answer.json()["detail"] == detail
        assert marker not in str(answer.json())
    set_company(world.company.id)
    assert table_counts() == before
    assert _tables_that_hold(marker) == []
    assert not any(marker in line for line in lines)
    assert list(folder.iterdir()) == []
    if kind not in ("read", "off"):
        assert any(f"a PDF was refused: {detail}," in line for line in lines)


def test_no_transaction_is_held_while_a_pdf_is_read(
    world: World, settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a PDF that takes 25 seconds to arrive and to be read holds no
    transaction of the database meanwhile: the view stands in none but those it
    begins and ends itself;
    fails_when=Django's own, around every other view, is around this one too;
    no_claim=the test's own transaction is around all of it, and is counted
    off.
    """
    settings.DOCUMENT_ENTRY = True
    client = world.client("manager")
    client.csrf_token()
    depths: list[int] = []

    def reads(*_given: Any) -> Refused:
        depths.append(len(connection.atomic_blocks))
        return Refused("pdf_reader_busy")

    monkeypatch.setattr(api, "read_pdf", reads)
    outside = len(connection.atomic_blocks)
    answer = send(client, world.association_id, b"%PDF-1.4")
    assert (answer.status_code, answer.json()["detail"]) == (503, "pdf_reader_busy")
    assert depths == [outside]


def test_the_middleware_knows_the_address_by_its_name(world: World) -> None:
    """protects=the forgery check is kept from reading a file by the address's
    name in `homeagent/middleware.py`;
    fails_when=the address goes by another name, so that nothing is held back;
    no_claim=that it then reads nothing is the first test's.
    """
    from homeagent.middleware import _PDF_URL_NAME

    assert resolve(address(world.association_id)).url_name == _PDF_URL_NAME
