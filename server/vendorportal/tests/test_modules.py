"""The vendor's portal held to the owner's, as two modules beside each
other (docs/specs/m3-5-a-vendors-own-view.md, "What is a sibling of what"
and "The module of logins"; vendor portal rules 3 and 5).

`vendorportal/logins.py` holds the public functions of `portal/logins.py`
by name; neither app imports the other; every class of the vendor's a
schema is made from has a name of its own; a link signed for the one opens
nothing of the other; and nothing of the vendor's reads whether a vendor is
marked active but the sending of an invoice.

These tests read files, loaded modules and, in one place, the database's
own functions. None writes a row. No token is printed: a token is made and
read here for ids that name no row, and is compared and never shown.
"""

import ast
import inspect
import json
import re
from collections import Counter
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any
from uuid import uuid4

import pytest
from ninja import Schema
from pydantic import BaseModel

import homeagent.api
from actions.registry import registered_commands
from portal import logins as owner_logins
from vendorportal import api as vendor_api
from vendorportal import logins as vendor_logins
from vendorportal.tests.support import run_sql

SERVER = Path(__file__).resolve().parents[2]
REPO_ROOT = SERVER.parent
VENDORS = SERVER / "vendorportal"
OWNERS = SERVER / "portal"

# The public functions of `vendorportal/logins.py`, as the spec lists them.
THIRTEEN = [
    "lock_vendor",
    "login_of",
    "invite_kind",
    "usable_invite",
    "usable_invite_by_id",
    "invite_token",
    "link_path",
    "read_token",
    "take_link",
    "invite_details",
    "set_password",
    "shut_access",
    "open_access",
]

# Every class of `vendorportal/api.py` that a schema is made from.
SCHEMA_CLASSES = [
    "VendorPortalAccessInviteOut",
    "VendorPortalAccessOut",
    "VendorPortalActivateIn",
    "VendorPortalCountOut",
    "VendorPortalInviteDetailsOut",
    "VendorPortalInvoiceOut",
    "VendorPortalInvoicePage",
    "VendorPortalInvoiceParams",
    "VendorPortalLinkOut",
    "VendorPortalLoginIn",
    "VendorPortalMeOut",
    "VendorPortalPaymentOut",
    "VendorPortalSubmissionFormOut",
    "VendorPortalSubmissionIn",
    "VendorPortalSubmissionList",
    "VendorPortalSubmissionOut",
    "VendorPortalSubmissionRefusedOut",
    "VendorPortalSummaryOut",
    "VendorPortalTokenIn",
    "VendorPortalVendorOut",
    "VendorPortalWeakPasswordOut",
    "VendorSubmissionAssociationOut",
    "VendorSubmissionBillOut",
    "VendorSubmissionDetailOut",
    "VendorSubmissionDetailParams",
    "VendorSubmissionOut",
    "VendorSubmissionPage",
    "VendorSubmissionParams",
    "VendorSubmissionVendorOut",
]

# The four commands of the app, with the classes of their payload and result.
COMMAND_CLASSES = {
    "invite_vendor": ("InviteVendorPayload", "InviteVendorResult"),
    "set_vendor_portal_access": (
        "SetVendorPortalAccessPayload",
        "SetVendorPortalAccessResult",
    ),
    "submit_vendor_invoice": (
        "SubmitVendorInvoicePayload",
        "SubmitVendorInvoiceResult",
    ),
    "return_vendor_submission": (
        "ReturnVendorSubmissionPayload",
        "ReturnVendorSubmissionResult",
    ),
}


def _files(folder: Path, tests: bool) -> list[Path]:
    """Every Python file under a folder, with or without those of its
    tests."""
    return sorted(
        path
        for path in folder.rglob("*.py")
        if tests or "tests" not in path.relative_to(folder).parts
    )


def _every_subclass(base: type) -> set[type]:
    """Every loaded class that descends from `base`, however far."""
    found: set[type] = set()
    waiting: list[type] = [base]
    while waiting:
        children: list[type] = waiting.pop().__subclasses__()
        for child in children:
            if child not in found:
                found.add(child)
                waiting.append(child)
    return found


# --- The two modules of logins -----------------------------------------------------


def _public_functions(module: ModuleType) -> dict[str, Any]:
    """The functions a module defines itself whose names do not start with
    `_`, found with `inspect`: a function a module imported is another
    module's."""
    return {
        name: function
        for name, function in inspect.getmembers(module, inspect.isfunction)
        if function.__module__ == module.__name__ and not name.startswith("_")
    }


def _public_classes(module: ModuleType) -> set[str]:
    """The names of the classes a module defines itself."""
    return {
        name
        for name, found in inspect.getmembers(module, inspect.isclass)
        if found.__module__ == module.__name__ and not name.startswith("_")
    }


def test_the_two_modules_of_logins_hold_the_same_public_functions() -> None:
    """protects=vendor portal rule 3 and the spec's "The module of logins":
    `vendorportal/logins.py` holds the public functions of
    `portal/logins.py`, each under the same name, but for `lock_person` and
    `lock_vendor`, with the same arguments, a vendor in a person's place;
    and they are exactly the thirteen the spec lists;
    fails_when=one of the two modules gains or loses a public function the
    other has not, a function of the vendor's is renamed, the vendor's are
    not the thirteen, an argument is added, dropped, renamed or moved in
    one of a pair, or the two define other classes than each other;
    no_claim=names and the names of arguments, read with `inspect`; nothing
    reads the bodies, which the spec's known limits say: the two are held
    together by their functions' names and by nothing that reads what they
    do.
    """
    owners = _public_functions(owner_logins)
    vendors = _public_functions(vendor_logins)

    assert sorted(vendors) == sorted(THIRTEEN)
    assert len(vendors) == len(THIRTEEN) == 13
    assert "lock_vendor" in vendors and "lock_person" not in vendors
    assert "lock_person" in owners and "lock_vendor" not in owners
    assert set(vendors) - {"lock_vendor"} == set(owners) - {"lock_person"}
    assert len(owners) == 13

    # The same arguments, in the same order, a vendor in a person's place.
    for name, function in owners.items():
        sibling = vendors[name.replace("person", "vendor")]
        theirs = [
            argument.replace("person", "vendor")
            for argument in inspect.signature(function).parameters
        ]
        assert theirs == list(inspect.signature(sibling).parameters), name
    assert list(inspect.signature(vendors["lock_vendor"]).parameters) == ["vendor_id"]
    assert list(inspect.signature(vendors["shut_access"]).parameters) == ["vendor"]

    # And the same classes: the three refusals and a usable invite.
    assert _public_classes(vendor_logins) == _public_classes(owner_logins)
    assert _public_classes(vendor_logins) == {
        "LinkNotFound",
        "WeakPassword",
        "EmailInUse",
        "UsableInvite",
    }


def _reading(module: ModuleType, token: str) -> object:
    """What a module's `read_token` makes of a token: the two ids it was
    made from, or the name of its one refusal. The refusal is caught here,
    so that no traceback of it passes through a function that was handed
    the token."""
    try:
        read: object = module.read_token(token)
    except module.LinkNotFound:
        return "LinkNotFound"
    return read


def test_the_token_salt_and_the_activation_path_are_the_vendors_own() -> None:
    """protects=the spec's "The token": `TOKEN_SALT` and `ACTIVATE_PATH` of
    the vendor's module differ from the owner's, so that a link signed for
    an owner opens nothing here and the reverse;
    fails_when=either of the two is the owner's, is not `vendor-portal.invite`
    or `/vendor-portal/activate`, a token the owner's module signs is read
    by the vendor's, or one the vendor's signs is read by the owner's, or a
    module does not read its own;
    no_claim=tokens for two ids that name no row, signed with the test
    settings' secret; nothing is read from the database, and what a usable
    invite's row then decides is the links' tests' to hold.
    """
    assert vendor_logins.TOKEN_SALT == "vendor-portal.invite"
    assert vendor_logins.ACTIVATE_PATH == "/vendor-portal/activate"
    assert owner_logins.TOKEN_SALT == "portal.invite"
    assert owner_logins.ACTIVATE_PATH == "/portal/activate"
    assert vendor_logins.TOKEN_SALT != owner_logins.TOKEN_SALT
    assert vendor_logins.ACTIVATE_PATH != owner_logins.ACTIVATE_PATH

    company_id, invite_id = uuid4(), uuid4()
    for_a_vendor = vendor_logins.invite_token(company_id, invite_id)
    for_an_owner = owner_logins.invite_token(company_id, invite_id)
    # Whatever is done with a token is done apart from an assertion, whose
    # failure shows the values of its expression, a call's arguments among
    # them: an assertion here holds what came of a token and never the token.
    same = for_a_vendor == for_an_owner
    assert same is False
    read = {
        "the vendor's, of a vendor's": _reading(vendor_logins, for_a_vendor),
        "the owner's, of an owner's": _reading(owner_logins, for_an_owner),
        "the vendor's, of an owner's": _reading(vendor_logins, for_an_owner),
        "the owner's, of a vendor's": _reading(owner_logins, for_a_vendor),
    }
    assert read == {
        "the vendor's, of a vendor's": (company_id, invite_id),
        "the owner's, of an owner's": (company_id, invite_id),
        "the vendor's, of an owner's": "LinkNotFound",
        "the owner's, of a vendor's": "LinkNotFound",
    }

    # A link's path begins with the page of its own side.
    path = vendor_logins.link_path(company_id, invite_id)
    begins = path.startswith("/vendor-portal/activate#token=")
    assert begins is True
    ends = path.endswith(for_a_vendor)
    assert ends is True


# --- Neither app imports the other -----------------------------------------------------


def _imports(path: Path) -> set[str]:
    """Every module a file names in an import, read with `ast`: `import a`,
    `from a import b`, which gives `a` and `a.b` since `b` may be a module,
    and a call of `import_module` or `__import__` whose name is written out.
    Such a call with a name that is worked out is refused, but for one that
    begins with the file's own `__name__`, which stays inside its package.
    A relative import stays inside its package too, and is not listed."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module is not None:
                found.add(node.module)
                found |= {f"{node.module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Call):
            called = node.func
            name = called.attr if isinstance(called, ast.Attribute) else None
            if isinstance(called, ast.Name):
                name = called.id
            if name not in ("import_module", "__import__"):
                continue
            (asked,) = node.args
            if isinstance(asked, ast.Constant) and isinstance(asked.value, str):
                found.add(asked.value)
            else:
                assert ast.unparse(asked).startswith("f'{__name__}."), path.name
    return found


def _names(module: str, app: str) -> bool:
    """Whether a dotted name is an app's package or something inside it."""
    return module == app or module.startswith(f"{app}.")


def test_neither_portal_imports_the_other() -> None:
    """protects=the spec's "What is a sibling of what": each sibling is
    written in the new app and imports nothing of `server/portal/`, and the
    owner's imports nothing of the vendor's; the vendor's migration depends
    on no migration of the owner's;
    fails_when=a file under `server/vendorportal/`, its tests aside,
    imports `portal` or a module inside it, by `import`, by `from ... import`
    or by `import_module`; a file under `server/portal/`, its tests among
    them, imports `vendorportal`; or the migration names the app `portal`
    among its dependencies;
    no_claim=imports are read and none is followed: a helper of a third app
    that itself imports the owner's is not seen. The vendor's tests may
    import the owner's helpers, for the tests that hold the two sides to
    each other, and are left out.
    """
    vendors = _files(VENDORS, tests=False)
    owners = _files(OWNERS, tests=True)
    # The walk found the files it is about.
    assert {path.relative_to(VENDORS).as_posix() for path in vendors} >= {
        "api.py",
        "auth.py",
        "backends.py",
        "invoices.py",
        "logins.py",
        "models.py",
        "commands/__init__.py",
        "commands/invite_vendor.py",
        "commands/set_vendor_portal_access.py",
        "migrations/0001_initial.py",
    }
    assert {path.relative_to(OWNERS).as_posix() for path in owners} >= {
        "api.py",
        "logins.py",
        "dues.py",
        "tests/test_signin.py",
        "tests/support.py",
    }

    for path in vendors:
        for module in _imports(path):
            assert not _names(module, "portal"), (path.name, module)
    for path in owners:
        for module in _imports(path):
            assert not _names(module, "vendorportal"), (path.name, module)
    # The reader does see an import where there is one: the vendor's own
    # modules import their own app, and the owner's theirs.
    assert any(
        _names(module, "vendorportal") for module in _imports(VENDORS / "api.py")
    )
    assert any(_names(module, "portal") for module in _imports(OWNERS / "api.py"))
    assert "vendorportal.commands" in _imports(VENDORS / "apps.py")

    migration = import_module("vendorportal.migrations.0001_initial").Migration
    apps = [dependency[0] for dependency in migration.dependencies]
    assert "portal" not in apps
    assert {"accounts", "tenancy", "ledger"} <= set(apps)


# --- Names of their own ----------------------------------------------------------------


def test_every_schema_class_of_the_vendors_has_a_name_of_its_own() -> None:
    """protects=the spec's "What is a sibling of what": every class of the
    new app that a schema is made from, a request's and an answer's alike,
    has a name no other class of the server has, the ledger's that begin
    `Vendor` among them, since a class's name is one of the whole schema;
    fails_when=a subclass of Ninja's `Schema` defined in
    `vendorportal/api.py` shares its name with another loaded subclass of
    `Schema`, or with any other loaded Pydantic model, a command's payload
    or result among them; a class is added there and not listed here; or
    the component of that name in `web/openapi.json` does not hold exactly
    that class's fields;
    no_claim=the classes are found by walking the loaded subclasses of
    `Schema` and of Pydantic's `BaseModel`, once `homeagent.api` is
    imported, which imports every router and registers every command; a
    class of a module nothing has imported is not seen. Ninja makes classes
    of its own for an operation's parameters, all of one name: they are
    among those walked and none has a name of these.
    """
    assert homeagent.api.api is not None
    own = {
        name: found
        for name, found in inspect.getmembers(vendor_api, inspect.isclass)
        if issubclass(found, Schema) and found.__module__ == vendor_api.__name__
    }
    assert sorted(own) == SCHEMA_CLASSES
    assert len(own) == 29

    schemas = _every_subclass(Schema)
    models = _every_subclass(BaseModel)
    assert schemas <= models
    # The walk reached the other apps: the ledger's classes that begin
    # `Vendor`, the owner's portal's, and far more than the vendor's own.
    by_module = Counter(found.__module__ for found in schemas)
    assert by_module["ledger.vendors_api"] > 10
    assert by_module["portal.api"] > 10
    assert by_module["vendorportal.api"] == 29
    assert len({found.__module__ for found in schemas}) > 12

    schema_names = Counter(found.__name__ for found in schemas)
    model_names = Counter(found.__name__ for found in models)
    for name in own:
        assert schema_names[name] == 1, name
        assert model_names[name] == 1, name
    # None is a name of the ledger's, whose vendors' classes begin alike.
    ledgers = {
        found.__name__ for found in schemas if found.__module__.startswith("ledger.")
    }
    assert any(name.startswith("Vendor") for name in ledgers)
    assert ledgers.isdisjoint(own)

    # In the generated schema the component of each name is that class's.
    components = json.loads((REPO_ROOT / "web" / "openapi.json").read_bytes())[
        "components"
    ]["schemas"]
    for name, found in own.items():
        assert set(components[name]["properties"]) == set(found.model_fields), name


def test_the_four_commands_classes_have_names_no_other_command_has() -> None:
    """protects=the four commands' payload and result classes have names no
    other command's has, so that each operation keeps its own typed body in
    the exported schema;
    fails_when=one of the four commands listed here is not registered, is not the vendor's app's, its payload or its result is not
    the class listed here, or one of the eight names is the name of another
    registered command's payload or result, or of any other loaded Pydantic
    model;
    no_claim=the commands are those of the registry, `registered_commands()`
    of `actions/registry.py`, which holds every command once the apps are
    loaded.
    """
    commands = registered_commands()
    assert len(commands) > 50
    # Every payload and result class of every command, each once.
    classes = {
        found
        for command in commands.values()
        for found in (command.Payload, command.Result)
    }
    names = Counter(found.__name__ for found in classes)
    models = Counter(found.__name__ for found in _every_subclass(BaseModel))

    for name, (payload, result) in COMMAND_CLASSES.items():
        command = commands[name]
        assert command.__module__ == f"vendorportal.commands.{name}"
        assert (command.Payload.__name__, command.Result.__name__) == (payload, result)
        for class_name in (payload, result):
            assert names[class_name] == 1, class_name
            assert models[class_name] == 1, class_name
    # The app registers these four and no other.
    assert sorted(
        name
        for name, command in commands.items()
        if command.__module__.startswith("vendorportal.")
    ) == sorted(COMMAND_CLASSES)
    # The owner's two have names of their own as well.
    assert commands["invite_owner"].Payload.__name__ == "InviteOwnerPayload"
    assert commands["set_portal_access"].Payload.__name__ == "SetPortalAccessPayload"


def test_the_append_only_function_has_no_portal_in_its_name() -> None:
    """protects=the spec's "What is a sibling of what": the invite is
    append-only by a function of this app's own, `vendor_invite_append_only`,
    whose name holds no `portal`, since a test of the owner's holds the
    database's functions of that name to one;
    fails_when=the migration creates a function under another name, one
    whose name holds `portal`, more than one function, or a trigger that
    runs another function;
    no_claim=the migration's text; the database's own functions are read in
    the test after this one.
    """
    source = (VENDORS / "migrations" / "0001_initial.py").read_text()
    created = re.findall(r"CREATE (?:OR REPLACE )?FUNCTION\s+(\w+)\s*\(", source)
    assert created == ["vendor_invite_append_only"]
    assert "portal" not in created[0]
    run = re.findall(r"EXECUTE FUNCTION\s+(\w+)\s*\(", source)
    assert run == ["vendor_invite_append_only"] * 2
    assert re.findall(r"DROP FUNCTION\s+(\w+)\s*\(", source) == [
        "vendor_invite_append_only"
    ]


@pytest.mark.django_db
def test_the_database_holds_one_function_of_each_portal() -> None:
    """protects=the same, in the database the migrations built: the
    triggers of `vendor_portal_invite` run `vendor_invite_append_only`, and
    the one function whose name holds `portal` is still the owner's;
    fails_when=a trigger of the vendor's invites runs another function, the
    vendor's function is missing, or the database holds a second function
    whose name holds `portal`;
    no_claim=the functions of the schema `public`, read as the app role.
    """
    run = run_sql(
        "SELECT DISTINCT p.proname FROM pg_trigger t "
        "JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE NOT t.tgisinternal AND t.tgrelid = 'vendor_portal_invite'::regclass"
    )
    assert run == [("vendor_invite_append_only",)]
    functions = [
        str(name)
        for (name,) in run_sql(
            "SELECT p.proname FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' ORDER BY p.proname"
        )
    ]
    assert [name for name in functions if "portal" in name] == [
        "portal_invite_append_only"
    ]
    assert functions.count("vendor_invite_append_only") == 1


# --- Whether a vendor is marked active ---------------------------------------------


def _root(node: ast.AST) -> str:
    """The name a chain of attributes and calls starts from: for
    `A.objects.filter(x=1).update(y=2)` it is `A`."""
    while isinstance(node, ast.Attribute | ast.Call):
        node = node.value if isinstance(node, ast.Attribute) else node.func
    return node.id if isinstance(node, ast.Name) else ast.unparse(node)


def test_only_sending_an_invoice_reads_whether_a_vendor_is_marked_active() -> None:
    """protects=vendor portal rule 5: a vendor's access is its login's
    alone, and whether a vendor is marked active plays no part but in
    sending an invoice: not in the session's check, not in the backend, not
    in a usable invite, and in no other command and no other reading;
    fails_when=a file under `server/vendorportal/`, its tests aside, comes
    to hold `is_active` in another place than these: as an attribute of the
    name `user` in `auth.py` or of the name `login` in `logins.py` and in
    `commands/invite_vendor.py`; as an attribute of `login`, the login's own,
    and of `vendor` in `commands/submit_vendor_invoice.py`, and of `vendor`
    in `api.py`, for the form's `can_send`; as a keyword of a call that starts from
    `VendorPortalUser`, in `logins.py` and `backends.py`; in the text of a
    statement as `l.is_active`, in `logins.py` and `api.py`, where every
    table joined as `l` is `vendor_portal_user`; as a local name inside
    `_access_out` of `api.py`, which is that column of the statement's row;
    and as the login's own field, in the class `VendorPortalUser` of
    `models.py` and in its table's `CreateModel` of the migration;
    no_claim=the files' own syntax and text, read with `ast`: every
    attribute, every keyword of a call, every name and every text constant
    that holds `is_active`. Comments and docstrings are not read. The ORM
    loads a vendor's whole row where the code asks for a `Vendor`, in
    `lock_vendor` and for the vendor's name in `me`, so the column is among
    those selected there, and nothing looks at it; a read through another
    app's function or by a worked-out name is not seen. That a vendor marked
    inactive signs in and reads as before is held by the tests of the
    sign-in and of the two readings.
    """
    attributes: set[tuple[str, str]] = set()
    keywords: set[tuple[str, str]] = set()
    texts: set[str] = set()
    names: set[tuple[str, str]] = set()
    files = _files(VENDORS, tests=False)
    assert len(files) >= 13
    for path in files:
        file = path.relative_to(VENDORS).as_posix()
        tree = ast.parse(path.read_text())
        docstrings = {
            id(node.body[0].value)
            for node in ast.walk(tree)
            if isinstance(
                node,
                ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
            )
            and node.body
            and isinstance(node.body[0], ast.Expr)
        }
        # Where each name stands: the function or the class around it.
        around: dict[int, str] = {}
        for outer in ast.walk(tree):
            if isinstance(outer, ast.FunctionDef | ast.ClassDef):
                for inner in ast.walk(outer):
                    around.setdefault(id(inner), outer.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr == "is_active":
                attributes.add((file, ast.unparse(node.value)))
            elif isinstance(node, ast.Call):
                for keyword in node.keywords:
                    if keyword.arg is not None and "is_active" in keyword.arg:
                        assert keyword.arg == "is_active", (file, keyword.arg)
                        keywords.add((file, _root(node.func)))
            elif isinstance(node, ast.Name) and node.id == "is_active":
                names.add((file, around.get(id(node), "the module")))
            elif (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and "is_active" in node.value
                and id(node) not in docstrings
            ):
                texts.add(file)
                if file == "migrations/0001_initial.py":
                    # The field's own name, and nothing else.
                    assert node.value == "is_active"
                else:
                    # Every mention in a statement's text is the login's.
                    assert node.value.count("is_active") == len(
                        re.findall(r"(?<![\w.])l\.is_active\b", node.value)
                    ), file

    assert attributes == {
        ("auth.py", "user"),
        ("logins.py", "login"),
        ("commands/invite_vendor.py", "login"),
        # Sending an invoice: the login's own, and the vendor's twice.
        ("commands/submit_vendor_invoice.py", "login"),
        ("commands/submit_vendor_invoice.py", "vendor"),
        ("api.py", "vendor"),
    }
    assert keywords == {
        ("logins.py", "VendorPortalUser"),
        ("backends.py", "VendorPortalUser"),
    }
    assert texts == {"logins.py", "api.py", "migrations/0001_initial.py"}
    assert names == {("api.py", "_access_out"), ("models.py", "VendorPortalUser")}

    # `user` of the session's check is a vendor's login where its
    # `is_active` is read, and `login` is what `login_of` gave.
    auth = (VENDORS / "auth.py").read_text()
    assert re.search(
        r"isinstance\(user, VendorPortalUser\)\s+and user\.is_active", auth
    )
    for file in ("logins.py", "commands/invite_vendor.py"):
        tree = ast.parse((VENDORS / file).read_text())
        given = {
            ast.unparse(node.value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Assign)
            and [ast.unparse(target) for target in node.targets] == ["login"]
        }
        assert given, file
        for value in given:
            assert re.fullmatch(
                r"(logins\.)?login_of\(vendor(_id|\.id)\)|VendorPortalUser\(.*\)",
                value,
                re.DOTALL,
            ), (file, value)

    # In every statement of the app, the table joined as `l` is the
    # login's, and the vendor's own row goes by another name.
    joined: list[str] = []
    for path in files:
        joined += re.findall(r"JOIN\s+(\w+)\s+l\s+ON\b", path.read_text())
        assert re.search(r"\b(?:FROM|JOIN)\s+vendor\s+l\b", path.read_text()) is None
    assert joined == ["vendor_portal_user"] * len(joined)
    assert len(joined) >= 2

    # The migration's one mention is a field of the login's table.
    migration = ast.parse((VENDORS / "migrations" / "0001_initial.py").read_text())
    holds: dict[str, bool] = {}
    for node in ast.walk(migration):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "CreateModel"
        ):
            continue
        (model,) = [
            keyword.value.value
            for keyword in node.keywords
            if keyword.arg == "name" and isinstance(keyword.value, ast.Constant)
        ]
        holds[str(model)] = any(
            isinstance(inner, ast.Constant) and inner.value == "is_active"
            for inner in ast.walk(node)
        )
    assert holds == {"VendorPortalInvite": False, "VendorPortalUser": True}
