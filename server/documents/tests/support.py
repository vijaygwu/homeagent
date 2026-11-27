"""Test support for the documents tests: payloads of `record_document`,
what the two tables hold, and rows written by raw SQL, around the command.

Not a test module.
"""

from typing import Any
from uuid import UUID, uuid4

from django.db import connections

from actions.actor import Actor
from actions.tests.world import table_counts
from conftest import executed
from documents.models import Document, DocumentSection

DOCUMENT_TABLES = ("document", "document_section")


def run_sql(
    sql: str, params: list[Any] | None = None, using: str = "default"
) -> list[tuple[Any, ...]]:
    """Run one statement; return its rows, or [] if it returns none."""
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall()) if cursor.description else []


def section(
    number: str, heading: str = "A Heading", body: str = "A body."
) -> dict[str, str]:
    return {"number": number, "heading": heading, "body": body}


def document_payload(
    association_id: UUID,
    *,
    kind: str = "declaration",
    title: str | None = None,
    effective_date: str = "2020-01-01",
    amends: UUID | None = None,
    sections: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """A payload `record_document` accepts, with a title no other call has
    unless one is given."""
    return {
        "association_id": str(association_id),
        "kind": kind,
        "title": title or f"Document {uuid4().hex[:10]}",
        "effective_date": effective_date,
        "amends_document_id": None if amends is None else str(amends),
        "sections": sections or [section("1")],
    }


def record(actor: Actor, association_id: UUID, **fields: Any) -> UUID:
    """Record a document that the test needs, and return its id."""
    result = executed(
        "record_document", document_payload(association_id, **fields), actor
    )
    return UUID(result["document_id"])


def new_association(actor: Actor) -> UUID:
    """A new association with no document."""
    result = executed(
        "create_association",
        {"name": f"Paper Association {uuid4().hex[:8]}", "kind": "hoa", "state": "TX"},
        actor,
    )
    return UUID(result["association_id"])


def stored_sections(document_id: UUID) -> list[tuple[int, str, str, str]]:
    """A document's sections as stored: position, number, heading, body."""
    return list(
        DocumentSection.objects.filter(document_id=document_id)
        .order_by("position")
        .values_list("position", "number", "heading", "body")
    )


def document_rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    """Every row of the two tables that the company that is set can see."""
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in DOCUMENT_TABLES
    }


def state() -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: every row of the two
    tables, and the row counts of every table but the audit log."""
    counts = table_counts()
    del counts["audit_entry"]
    return (document_rows(), counts)


def insert_document(
    company_id: UUID, association_id: UUID, using: str = "default", **columns: Any
) -> UUID:
    """Insert a document by raw SQL: a declaration recorded by the system,
    with a title of its own, unless `columns` say otherwise."""
    row = {
        "company_id": company_id,
        "association_id": association_id,
        "kind": "declaration",
        "title": f"Raw Document {uuid4().hex[:10]}",
        "effective_date": "2020-01-01",
        "amends_id": None,
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }
    return _insert("document", row, using)


def insert_section(
    company_id: UUID,
    association_id: UUID,
    document_id: UUID,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a section by raw SQL, at a place and under a number of its
    own unless `columns` say otherwise."""
    taken = DocumentSection.objects.using(using).filter(document_id=document_id).count()
    row = {
        "company_id": company_id,
        "association_id": association_id,
        "document_id": document_id,
        "position": taken + 1,
        "number": str(taken + 1),
        "heading": "A Heading",
        "body": "A body.",
        **columns,
    }
    return _insert("document_section", row, using)


def _insert(table: str, row: dict[str, Any], using: str) -> UUID:
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def documents_of(association_id: UUID) -> list[Document]:
    """An association's documents, oldest first by when they were recorded."""
    return list(
        Document.objects.filter(association_id=association_id).order_by(
            "created_at", "id"
        )
    )
