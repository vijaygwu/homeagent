"""The names the vendor module takes from other modules (C1-18 of
docs/specs/c1-agents-in-view-and-small-repairs.md): none is private to the
module it comes from, and the condition both lists page by is one text.
"""

import ast
from pathlib import Path

from ledger import api, vendors_api


def test_the_vendor_module_imports_no_private_name() -> None:
    """protects=a name one module keeps to itself is not relied on by
    another: the vendor endpoints take only public names from the modules
    they import, and page their bills by the bills endpoint's own
    condition;
    fails_when=`ledger/vendors_api.py` imports a name that begins with an
    underscore, the condition is written a second time there, or its text
    is another than the one the bills were paged by;
    no_claim=the module's imports are read from its source; what it does
    with the names is held by the vendors' own tests.
    """
    source = Path(vendors_api.__file__).read_text(encoding="utf-8")
    imported = [
        (node.module or "", alias.name)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    ] + [
        ("", alias.name)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Import)
        for alias in node.names
    ]
    # The module does import: the list is not empty by a misreading.
    assert ("ledger.api", "AFTER_CURSOR_SQL") in imported
    private = [
        (module, name)
        for module, name in imported
        if any(part.startswith("_") for part in (*module.split("."), name))
    ]
    assert private == []

    # One text, in one place: the vendor module uses the bills endpoint's.
    assert api.AFTER_CURSOR_SQL == " AND (b.invoice_date, b.id) < (%s, %s)"
    assert vars(vendors_api)["AFTER_CURSOR_SQL"] is api.AFTER_CURSOR_SQL
    assert source.count("AFTER_CURSOR_SQL") == 2
    assert "(b.invoice_date, b.id) <" not in source
    assert not hasattr(api, "_AFTER_CURSOR_SQL")
