"""Sets which management company the current transaction may see."""

from uuid import UUID

from django.db import connections


def set_company(company_id: UUID | str | None, using: str = "default") -> None:
    """Fence the current transaction on `using` to one company, or to none.

    The setting is transaction-local, so it must be made inside the
    transaction that runs the queries. Middleware runs before the request
    transaction starts, so one that needs this opens a transaction of its
    own, as `homeagent.middleware` does for its sign-in check.
    """
    connection = connections[using]
    if not connection.in_atomic_block:
        raise RuntimeError("set_company must be called inside a transaction")
    value = "" if company_id is None else str(company_id)
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('app.company_id', %s, true)", [value])
