"""Where LangGraph is installed and where it is not
(docs/specs/m4-2-3-owner-reply-repair.md, "LangGraph in the images, and in
the tests"; criteria 1, 2, 15 and 18).

The three development images hold LangGraph, by a dependency group of its
own, and a hosted copy holds none of its packages: the production
Dockerfile installs no group. LangSmith, which comes with it, registers a
pytest plugin by entry point, and the one option of the pytest
configuration keeps it out of every test process.

The tests here read files and start interpreters of their own. None reaches
a database, and none imports a module of the three packages into the
process that runs the tests. The last one reads, from the same files, who
names a repair: the loop is on where the switch says so and nowhere else.
"""

import ast
import dataclasses
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest

SERVER = Path(__file__).resolve().parents[2]
REPOSITORY = SERVER.parent

# The seconds a child process is given before the test fails.
CHILD_LIMIT = 240

GROUP = "graph"
PINNED = "langgraph==1.2.25"
VERSION = "1.2.25"
PLUGIN = "langsmith_plugin"
PLUGIN_MODULE = "langsmith.pytest_plugin"

# The three packages a hosted copy is asked about by name, as
# scripts/check_prod.sh asks its image.
THREE = ("langgraph", "langchain_core", "langsmith")

# The 25 packages the group brought into the lock, written out: the lock
# held 56 packages before it, and the version of none of them moved.
GROUP_ALONE = {
    "certifi",
    "charset-normalizer",
    "distro",
    "httpcore",
    "httpx",
    "jsonpatch",
    "jsonpointer",
    "langchain-core",
    "langchain-protocol",
    "langgraph",
    "langgraph-checkpoint",
    "langgraph-prebuilt",
    "langgraph-sdk",
    "langsmith",
    "orjson",
    "ormsgpack",
    "pyyaml",
    "requests",
    "requests-toolbelt",
    "tenacity",
    "urllib3",
    "uuid-utils",
    "websockets",
    "xxhash",
    "zstandard",
}

# The 13 packages the tuning harness's group, `tune`, brought into the lock
# beside those (docs/specs/t2-a-tuning-harness.md), written out: what that
# group reaches and the product, the `dev` group and this group do not. The
# image of `tools` alone installs them.
TUNE_ALONE = {
    "attrs",
    "cachetools",
    "cloudpickle",
    "diskcache",
    "dspy",
    "gepa",
    "json-repair",
    "jsonschema",
    "jsonschema-specifications",
    "referencing",
    "regex",
    "rpds-py",
    "tqdm",
}


def _lock() -> dict[str, dict[str, Any]]:
    """The lock's packages by name."""
    lock = tomllib.loads((SERVER / "uv.lock").read_text())
    return {package["name"]: package for package in lock["package"]}


def _reached(
    packages: dict[str, dict[str, Any]], first: list[dict[str, Any]]
) -> set[str]:
    """Every package the lock reaches from a list of dependencies: each
    one's own dependencies and, where a dependency names extras, the
    dependencies of those extras."""
    seen: set[tuple[str, str | None]] = set()
    todo = list(first)
    while todo:
        entry = todo.pop()
        keys = [(entry["name"], None)] + [
            (entry["name"], extra) for extra in entry.get("extra", [])
        ]
        for key in keys:
            if key in seen:
                continue
            seen.add(key)
            package = packages[key[0]]
            if key[1] is None:
                todo += package.get("dependencies", [])
            else:
                todo += package.get("optional-dependencies", {}).get(key[1], [])
    return {name for name, _ in seen}


def test_the_group_holds_langgraph_alone_and_no_hosted_copy_installs_it() -> None:
    """protects=LangGraph is installed in the development images alone, at
    one pinned version, and a hosted copy's image gains no package by it
    (criterion 18);
    fails_when=the group `graph` of pyproject.toml holds anything but
    `langgraph==1.2.25`, the lock holds another version of it or names it
    among the project's own dependencies, a package the product installs
    reaches one of the 25 the group brought, the lock's packages are no
    longer the product's, the `dev` group's, those 25 and the 13 the
    tuning harness's group `tune` brought beside them, pyproject.toml
    holds a group beside `dev`, this one and `tune`, server/Dockerfile
    does not install the group, or installs with another line than the
    one that also takes the groups a build names, or the production
    Dockerfile names a group or loses `--no-dev`;
    no_claim=the files are read as text and no image is built: that the
    production image holds none of the three packages is asked of the
    image itself by scripts/check_prod.sh.
    """
    project = tomllib.loads((SERVER / "pyproject.toml").read_text())
    assert project["dependency-groups"][GROUP] == [PINNED]
    assert set(project["dependency-groups"]) == {"dev", GROUP, "tune"}
    assert not any("lang" in name for name in project["project"]["dependencies"])

    packages = _lock()
    assert packages["langgraph"]["version"] == VERSION
    root = packages["homeagent-server"]
    assert root["dev-dependencies"][GROUP] == [{"name": "langgraph"}]
    assert root["metadata"]["requires-dev"][GROUP] == [
        {"name": "langgraph", "specifier": f"=={VERSION}"}
    ]

    # What the product installs reaches none of the 25, and the lock holds
    # nothing but the product's, the `dev` group's, those, and the 13 the
    # tuning harness's group brought beside them.
    product = _reached(packages, root["dependencies"])
    dev = _reached(packages, root["dev-dependencies"]["dev"])
    graph = _reached(packages, root["dev-dependencies"][GROUP])
    tune = _reached(packages, root["dev-dependencies"]["tune"])
    assert not product & GROUP_ALONE
    assert not dev & GROUP_ALONE
    assert graph - product - dev == GROUP_ALONE
    assert tune - product - dev - graph == TUNE_ALONE
    assert set(packages) - {"homeagent-server"} == (
        product | dev | GROUP_ALONE | TUNE_ALONE
    )
    assert len(packages) == 95

    # The one install: this group for the three development images, and
    # after it the groups a build names, which docker-compose.yml sets for
    # `tools` alone.
    development = (SERVER / "Dockerfile").read_text()
    assert [line for line in development.splitlines() if "uv sync" in line] == [
        f"RUN uv sync --frozen --group {GROUP} ${{HA_UV_GROUPS}}"
    ]
    production = (REPOSITORY / "Dockerfile").read_text()
    assert [line for line in production.splitlines() if "uv sync" in line] == [
        "RUN uv sync --frozen --no-dev --compile-bytecode"
    ]
    # No instruction of the production Dockerfile names a group; its
    # comment on that line says "the dev group", and is not read.
    instructions = [
        line for line in production.splitlines() if not line.lstrip().startswith("#")
    ]
    assert not any("group" in line or "--all-" in line for line in instructions)
    assert not any("uv pip" in line or "uv add" in line for line in instructions)


def test_this_pytest_holds_no_plugin_of_langsmith(
    request: pytest.FixtureRequest,
) -> None:
    """protects=no test process of the gate loads the plugin LangSmith
    registers by entry point (criterion 15);
    fails_when=the plugin manager of the pytest that runs this test knows
    a plugin named `langsmith_plugin` or does not hold that name as
    blocked, or the process holds the module `langsmith.pytest_plugin`;
    no_claim=it is asked of the one process that runs this file; that the
    configuration is the same for every process is held by the test of
    homeagent/tests/test_gate.py that reads `addopts`.
    """
    manager = request.config.pluginmanager
    known = manager.get_plugin(PLUGIN)
    blocked = manager.is_blocked(PLUGIN)
    held = PLUGIN_MODULE in sys.modules
    assert known is None
    assert blocked
    assert not held


def _child_environment() -> dict[str, str]:
    """This process's environment for a child of its own, without what
    pytest and pytest-xdist put there for a worker: a child is no worker,
    and reaches no database."""
    return {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("PYTEST")
    }


# What a child prints of the modules it holds at its end: those of
# LangSmith, by their first name.
HELD = (
    "print('held', sorted(name for name in sys.modules "
    "if name.split('.')[0] == 'langsmith'))"
)


# The option every child pytest of this file is given: without it the
# child would write `.pytest_cache` into the server's folder, which is the
# tree, when its session ends.
NO_CACHE = ["-p", "no:cacheprovider"]
# What a child's own pytest is asked as it ends, and the child then prints:
# whether it holds pytest's cache plugin, which is what writes that folder.
ASKED_OF_THE_CACHE = (
    "class Asked:\n"
    "    cache = None\n"
    "    def pytest_unconfigure(self, config):\n"
    "        self.cache = config.pluginmanager.hasplugin('cacheprovider')\n"
    "asked = Asked()\n"
)


def _a_pytest_of_its_own(options: list[str]) -> subprocess.CompletedProcess[str]:
    """A pytest in a process of its own, in the server's folder, so that it
    reads the gate's configuration, on the first test of this file, which
    reads files and imports nothing of the graph. It is told to keep no
    cache, and prints whether it held the plugin that keeps one."""
    test = (
        "agents/tests/test_owner_reply_graph_images.py::"
        "test_the_group_holds_langgraph_alone_and_no_hosted_copy_installs_it"
    )
    script = (
        "import sys, pytest\n"
        f"{ASKED_OF_THE_CACHE}"
        f"code = pytest.main({[*NO_CACHE, *options, test]!r}, plugins=[asked])\n"
        "print('cache', asked.cache)\n"
        f"{HELD}\n"
        "sys.exit(int(code))\n"
    )
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=SERVER,
        env=_child_environment(),
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_LIMIT,
    )


def test_a_pytest_of_its_own_ends_holding_nothing_of_langsmith() -> None:
    """protects=the gate's configuration keeps LangSmith out of a pytest
    process altogether: neither its plugin nor any module of it is loaded
    by running a test that imports nothing of the graph (criterion 15);
    fails_when=a pytest started in a process of its own in the server's
    folder, with no option of its own but the one that keeps it from
    writing a cache, on one test that reads files, does not pass that
    test or ends holding a module of `langsmith`; or the same pytest with
    `addopts` emptied does not hold `langsmith.pytest_plugin`, which is
    the control: it shows that the plugin is there to be kept out and
    that the question can be answered yes; or either child held pytest's
    cache plugin, by which it would write `.pytest_cache` into the
    server's folder;
    no_claim=two child processes, which reach no database; the child reads
    pyproject.toml as the gate's three lines do, and no line of
    scripts/test_server.sh is run. A child that has not ended after four
    minutes fails the test. That a child writes no cache is asked of its
    own plugin manager: the folder itself is not looked at, since another
    pytest of the same tree may write there in the same seconds.
    """
    kept_out = _a_pytest_of_its_own([])
    assert kept_out.returncode == 0, kept_out.stdout + kept_out.stderr
    assert kept_out.stdout.splitlines()[-1] == "held []", kept_out.stdout
    assert kept_out.stdout.splitlines()[-2] == "cache False", kept_out.stdout

    # The control: with no `addopts` the plugin is loaded.
    let_in = _a_pytest_of_its_own(["-o", "addopts="])
    assert let_in.returncode == 0, let_in.stdout + let_in.stderr
    last = let_in.stdout.splitlines()[-1]
    assert last.startswith("held [") and f"'{PLUGIN_MODULE}'" in last, let_in.stdout
    assert let_in.stdout.splitlines()[-2] == "cache False", let_in.stdout


# A finder that makes the three packages impossible to import, and what a
# child prints of the modules it holds of them at its end.
REFUSE_THE_THREE = (
    "import sys\n"
    "class Refuse:\n"
    "    def find_spec(self, name, path=None, target=None):\n"
    f"        if name.split('.')[0] in {THREE!r}:\n"
    "            raise ImportError(name + ' cannot be imported here')\n"
    "        return None\n"
    "sys.meta_path.insert(0, Refuse())\n"
)
HELD_OF_THE_THREE = (
    f"print(sorted(name for name in sys.modules if name.split('.')[0] in {THREE!r}))"
)


def test_the_app_and_the_seed_load_where_the_three_packages_cannot_be_imported() -> (
    None
):
    """protects=a hosted copy, whose image holds none of LangGraph's
    packages, loads the app and the command of the demo's 77th step: the
    stand-in is never asked again, and nothing on its way imports the
    graph (criterion 2);
    fails_when=an interpreter of its own in which `langgraph`,
    `langchain_core` and `langsmith` cannot be imported fails to import
    `homeagent.urls`, `homeagent.wsgi` or the module of
    `seed_owner_reply_drafts`, or holds a module of the three afterwards;
    or the control, which imports `langgraph` under the same finder, is
    not refused;
    no_claim=a child process with this process's environment, which
    reaches no database: the modules are imported and no command is run.
    That the seed sends the commands it sent is the runner's tests'.
    """
    loaded = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                f"{REFUSE_THE_THREE}"
                "import django; django.setup()\n"
                "import homeagent.urls, homeagent.wsgi\n"
                "import agents.management.commands.seed_owner_reply_drafts\n"
                f"{HELD_OF_THE_THREE}\n"
            ),
        ],
        cwd=SERVER,
        env={**_child_environment(), "DJANGO_SETTINGS_MODULE": "homeagent.settings"},
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_LIMIT,
    )
    assert loaded.returncode == 0, loaded.stderr
    assert loaded.stdout == "[]\n", loaded.stdout

    # The control: under that finder the package is refused.
    refused = subprocess.run(
        [sys.executable, "-c", f"{REFUSE_THE_THREE}import langgraph\n"],
        cwd=SERVER,
        env=_child_environment(),
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_LIMIT,
    )
    assert refused.returncode != 0
    assert "langgraph cannot be imported here" in refused.stderr


def test_the_runner_its_model_and_its_commands_bring_in_nothing_of_langgraph() -> None:
    """protects=the runner imports nothing of LangGraph as it is loaded,
    also with the loop on, as the switch of this build has it: a worker,
    the seed and the command that drafts hold no module of it until a
    run with a repair reaches the graph (criterion 1);
    fails_when=an interpreter of its own that imports the runner's
    module, the repair's, the model's and the modules of
    `draft_owner_replies` and `seed_owner_reply_drafts` holds a module of
    `langgraph`, `langchain_core` or `langsmith` afterwards; or the
    control, which imports the graph's module as well, holds none, which
    would mean that the question cannot be answered yes;
    no_claim=two child processes with this process's environment, which
    reach no database: the modules are imported and nothing is run.
    """
    modules = (
        "import agents.owner_reply, agents.owner_reply_repair\n"
        "import agents.owner_reply_model\n"
        "import agents.management.commands.draft_owner_replies\n"
        "import agents.management.commands.seed_owner_reply_drafts\n"
    )

    def held_after(more: str) -> str:
        child = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys, django; django.setup()\n"
                    f"{modules}{more}{HELD_OF_THE_THREE}\n"
                ),
            ],
            cwd=SERVER,
            env={
                **_child_environment(),
                "DJANGO_SETTINGS_MODULE": "homeagent.settings",
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=CHILD_LIMIT,
        )
        assert child.returncode == 0, child.stderr
        return child.stdout

    assert held_after("") == "[]\n"
    # The control: the graph's module brings the three in.
    with_the_graph = held_after("import agents.owner_reply_graph\n")
    for name in THREE:
        assert f"'{name}'" in with_the_graph, name


# --- The imports, read from the files (criterion 17) ----------------------------------

# The two names that would switch LangChain's printing of a run's state
# on, each written in two pieces so that this file holds neither.
PRINTING = ("set_" + "debug", "set_" + "verbose")
# The file that holds the graph, the file that calls it, and the repair
# eval, which runs the same graph: the only files outside a tests' folder
# that may import the graph's module.
GRAPH = "agents/owner_reply_graph.py"
RUNNER = "agents/owner_reply.py"
REPAIR_EVAL = "agents/owner_reply_repair_eval.py"
# The one test file that may import `langsmith` or `langchain_core`.
TRACING_TESTS = "agents/tests/test_owner_reply_graph_tracing.py"


@dataclasses.dataclass(frozen=True)
class Imported:
    """One import of a file: the module it names, the names it takes from
    it, and the function it stands in, or None at the file's top."""

    module: str
    names: tuple[str, ...]
    function: str | None

    def reaches(self, *packages: str) -> bool:
        """Whether the import is of one of these packages or of a module
        of one."""
        return any(
            self.module == package or self.module.startswith(f"{package}.")
            for package in packages
        )


def imports_of(path: Path) -> list[Imported]:
    """Every import of a file, wherever it stands, with the function
    around it. `from agents import owner_reply_graph` is read as an import
    of `agents.owner_reply_graph` as well, since it is one."""
    found: list[Imported] = []

    def walk(node: ast.AST, function: str | None) -> None:
        for child in ast.iter_child_nodes(node):
            inside = function
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                inside = child.name
            if isinstance(child, ast.Import):
                for alias in child.names:
                    found.append(Imported(alias.name, (), function))
            elif isinstance(child, ast.ImportFrom) and child.module:
                names = tuple(alias.name for alias in child.names)
                found.append(Imported(child.module, names, function))
                for name in names:
                    found.append(Imported(f"{child.module}.{name}", (), function))
            walk(child, inside)

    walk(ast.parse(path.read_text(encoding="utf-8")), None)
    return found


def import_statements_of(path: Path, package: str) -> list[str]:
    """Every import statement of a file that names a package or a module
    of it, wherever it stands, each as it is written out again from its
    syntax: a second statement is a second entry, whatever it takes and
    under whatever name."""
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules = [node.module]
        else:
            continue
        if any(
            module == package or module.startswith(f"{package}.") for module in modules
        ):
            found.append(ast.unparse(node))
    return found


def test_the_graphs_file_alone_imports_langgraph_and_one_name_of_langsmith() -> None:
    """protects=LangGraph and LangSmith are reached from one file, which
    takes of LangSmith the one name that switches tracing off, and from
    nothing that touches the database, Temporal or the action layer: so a
    run with no repair, the app and a hosted copy never load them
    (criterion 17; owner reply rule 20 as the merge words it);
    fails_when=read from the files: a file of the server outside a tests'
    folder, other than the graph's, imports `langgraph` or `langsmith`;
    the graph's file takes anything of `langsmith` but `tracing_context`,
    or holds a second import of `langsmith` beside that one: the bare
    package, the package under another name, by which
    `langsmith.Client` could be reached, or the one name taken twice;
    a file imports `langchain_core` or `temporalio.langgraph`, or names
    `set_debug` or `set_verbose`; a test file other than the tracing
    tests' imports `langsmith` or `langchain_core`; the graph's file
    imports anything of `django.db`, `temporalio` or `actions`; the
    graph's module is imported at the top of the runner's file or in a
    second place of it, or by a file outside the tests that is neither
    the runner's nor the repair eval's; or the repair eval does not
    import it, and so runs another thing than the runner's graph;
    no_claim=the files are read as text and their imports as syntax: an
    import that is put together at run time is not seen. That a process
    holds none of the packages is the tests of this file that start an
    interpreter of their own.
    """
    scanned = 0
    graph_importers: dict[str, list[Imported]] = {}
    for path in sorted(SERVER.rglob("*.py")):
        relative = path.relative_to(SERVER).as_posix()
        if relative.startswith(".") or "/." in relative:
            continue
        scanned += 1
        in_tests = "tests" in path.relative_to(SERVER).parts
        found = imports_of(path)

        if not in_tests:
            text = path.read_text(encoding="utf-8")
            for name in PRINTING:
                assert name not in text, (relative, name)
            for one in found:
                assert not one.reaches("langchain_core"), relative
                assert not one.reaches("temporalio.langgraph"), relative
                if relative != GRAPH:
                    assert not one.reaches("langgraph", "langsmith"), relative
            if any(one.reaches("agents.owner_reply_graph") for one in found):
                graph_importers[relative] = [
                    one for one in found if one.reaches("agents.owner_reply_graph")
                ]
        elif relative != TRACING_TESTS:
            for one in found:
                assert not one.reaches("langsmith", "langchain_core"), relative
            # No test reaches Temporal's own integration either.
            assert not any(one.reaches("temporalio.langgraph") for one in found)
    assert scanned > 500, scanned

    # The graph's own file: LangGraph, the one name of LangSmith, and
    # nothing of the database, Temporal or the action layer.
    graph = imports_of(SERVER / GRAPH)
    assert any(one.reaches("langgraph") for one in graph)
    of_langsmith = [one for one in graph if one.reaches("langsmith")]
    assert [(one.module, one.names) for one in of_langsmith if one.names] == [
        ("langsmith", ("tracing_context",))
    ]
    assert {one.module for one in of_langsmith} == {
        "langsmith",
        "langsmith.tracing_context",
    }
    # And that import is the file's one import of the package: a bare
    # `import langsmith` beside it, under its own name or another, would
    # pass the two lines above.
    assert import_statements_of(SERVER / GRAPH, "langsmith") == [
        "from langsmith import tracing_context"
    ]
    for one in graph:
        assert not one.reaches("django.db", "temporalio", "actions"), one.module
        assert one.function is None, one.module

    # Who imports the graph's module: the runner, in the one function,
    # once; and the repair eval, which runs the same graph.
    assert RUNNER in graph_importers
    assert set(graph_importers) == {RUNNER, REPAIR_EVAL}
    in_the_runner = graph_importers[RUNNER]
    assert [(one.module, one.names, one.function) for one in in_the_runner] == [
        ("agents.owner_reply_graph", (), "_draft_one")
    ]


# --- Who names a repair, read from the files (the switch) ------------------------------

# The module that holds the repairs and the switch, and the two commands
# that call the runner: the one a person and the worker run, and the
# seed's.
REPAIR = "agents/owner_reply_repair.py"
DRAFT_COMMAND = "agents/management/commands/draft_owner_replies.py"
SEED_COMMAND = "agents/management/commands/seed_owner_reply_drafts.py"
# The repair eval's own four files. Its module takes the repair under test
# from `REPAIRS`, and its command lists their names as the choices of
# `--repair`; its record and the command that shows a run's failures name
# none of them.
REPAIR_EVAL_COMMAND = "agents/management/commands/eval_owner_reply_repair.py"
REPAIR_EVAL_RECORD = "agents/owner_reply_repair_record.py"
REPAIR_FAILURES_COMMAND = (
    "agents/management/commands/show_owner_reply_repair_failures.py"
)
# The files outside a tests' folder that name `REPAIRS`, and no other does.
NAME_THE_REPAIRS = [REPAIR, REPAIR_EVAL, REPAIR_EVAL_COMMAND]


def product_files() -> list[tuple[str, ast.Module]]:
    """Every file of the server outside a tests' folder, by its path from
    the server's folder, with its syntax."""
    found: list[tuple[str, ast.Module]] = []
    for path in sorted(SERVER.rglob("*.py")):
        inside = path.relative_to(SERVER)
        relative = inside.as_posix()
        if relative.startswith(".") or "/." in relative or "tests" in inside.parts:
            continue
        found.append((relative, ast.parse(path.read_text(encoding="utf-8"))))
    return found


def named(tree: ast.AST, name: str) -> list[str]:
    """How a file's syntax names `name`, place by place, by the kind of
    its node: the name itself, read or bound; an attribute of that name,
    read off anything or set on it; an import that takes it, under its own
    name or another; a `global`; and a text that is that name and nothing
    more, by which `getattr` would reach it. A longer text or a comment
    that holds the letters is not among them."""
    kinds: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == name:
            kinds.append("Name")
        elif isinstance(node, ast.Attribute) and node.attr == name:
            kinds.append("Attribute")
        elif isinstance(node, ast.alias) and name in (node.name, node.asname):
            kinds.append("alias")
        elif isinstance(node, (ast.Global, ast.Nonlocal)) and name in node.names:
            kinds.append("Global")
        elif isinstance(node, ast.Constant) and node.value == name:
            kinds.append("Constant")
    return kinds


def bound(tree: ast.AST, name: str) -> list[str]:
    """Every place of a file's syntax that binds `name`, by the kind of
    its node: a target of an assignment, of a loop or of a `with`; an
    argument; an import; a `global`; a definition; and the name of a
    handler or of a pattern. The keyword of a call, as in `repair=repair`,
    binds nothing, and neither does an attribute that is set."""
    kinds: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            if node.id == name and not isinstance(node.ctx, ast.Load):
                kinds.append("Name")
        elif isinstance(node, ast.alias):
            if (node.asname or node.name.split(".")[0]) == name:
                kinds.append("alias")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            if name in node.names:
                kinds.append("Global")
        elif isinstance(node, ast.keyword):
            continue
        elif name in (getattr(node, "name", None), getattr(node, "arg", None)):
            kinds.append(type(node).__name__)
    return kinds


def called(call: ast.Call) -> str | None:
    """The last name of what a call calls: `run` of `module.run(...)`."""
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def calls_of(tree: ast.AST, name: str) -> list[ast.Call]:
    """Every call of a file whose last name is `name`."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and called(node) == name
    ]


def test_no_file_outside_the_tests_hands_the_runner_a_repair_of_its_own() -> None:
    """protects=the loop is on where the switch says so and nowhere
    else: outside the tests, the repairs are named, and a repair is made,
    in the switch's own module and in the repair eval alone, and the
    command a person and the worker run hands the runner the repair it
    read from the switch and no other. So `repair=REPAIRS["r1"]` written
    into that command cannot switch the loop on while the gate's test of
    the switch says nothing (owner reply rule 19 as the merge words it);
    fails_when=read from the files as syntax: a file of the server
    outside a tests' folder, other than `owner_reply_repair.py`, the
    repair eval's module and the eval's command, names `REPAIRS`: as a
    name, as an attribute of a module, in an import under whatever name,
    or as a text that is that name alone; `Repair` is called anywhere but
    once, in `owner_reply_repair.py`, or is imported under another name;
    `CURRENT_REPAIR` is bound anywhere but once, at the top of its own
    module, or is set on a module, deleted, declared `global` or written
    as a text of its own in any file; `draft_replies` is called by
    another file than the two commands, or more than once by either; the
    seed's call names a repair or takes its keywords from a dictionary;
    the command's call hands on anything but its own name `repair`, or
    takes its keywords from a dictionary; that name is bound more than
    once in the command's file, or to anything but
    `runs_with(owner_reply_repair.CURRENT_REPAIR, model)`; or
    `owner_reply_repair` or `runs_with` is anything there but what the
    file's two imports of `agents.owner_reply_repair` give;
    no_claim=the files are read as text and their syntax alone: a name
    that is put together at run time is not seen, and neither is a repair
    made from another by `dataclasses.replace`, which is how a test makes
    one. What `runs_with` gives, that a run which names no repair takes
    the switch, and that the switch is None or a repair whose measurement
    passed are `test_owner_reply_repair_start.py`'s and the gate's test
    of the switch's.
    """
    files = product_files()
    assert len(files) > 300, len(files)
    trees = dict(files)
    for own in (
        REPAIR,
        REPAIR_EVAL,
        REPAIR_EVAL_COMMAND,
        REPAIR_EVAL_RECORD,
        REPAIR_FAILURES_COMMAND,
        DRAFT_COMMAND,
        SEED_COMMAND,
    ):
        assert own in trees, own

    # Who names the repairs, and who makes one.
    name_the_repairs = [relative for relative, tree in files if named(tree, "REPAIRS")]
    assert sorted(name_the_repairs) == sorted(NAME_THE_REPAIRS)
    make_a_repair = [
        relative for relative, tree in files for _ in calls_of(tree, "Repair")
    ]
    assert make_a_repair == [REPAIR]
    for relative, tree in files:
        aliases = [node for node in ast.walk(tree) if isinstance(node, ast.alias)]
        under_another_name = [
            alias
            for alias in aliases
            if alias.name == "Repair" and alias.asname not in (None, "Repair")
        ]
        assert not under_another_name, relative

    # The switch is bound once, at the top of its own module; no file sets
    # it on the module, deletes it, declares it `global` or writes its
    # name as a text.
    for relative, tree in files:
        kinds = named(tree, "CURRENT_REPAIR")
        assert "Constant" not in kinds and "Global" not in kinds, relative
        set_or_deleted = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute)
            and node.attr == "CURRENT_REPAIR"
            and not isinstance(node.ctx, ast.Load)
        ]
        assert not set_or_deleted, relative
        expected = ["Name"] if relative == REPAIR else []
        assert bound(tree, "CURRENT_REPAIR") == expected, relative
    at_the_top = [
        statement
        for statement in trees[REPAIR].body
        if isinstance(statement, (ast.Assign, ast.AnnAssign))
        and bound(statement, "CURRENT_REPAIR")
    ]
    assert len(at_the_top) == 1

    # Who calls the runner: the two commands, once each. The seed names no
    # repair, so it takes the switch, and the stand-in runs with none.
    callers = {
        relative: calls_of(tree, "draft_replies")
        for relative, tree in files
        if calls_of(tree, "draft_replies")
    }
    assert sorted(callers) == sorted([DRAFT_COMMAND, SEED_COMMAND])
    (of_the_seed,) = callers[SEED_COMMAND]
    (of_the_command,) = callers[DRAFT_COMMAND]
    seeds_keywords = [keyword.arg for keyword in of_the_seed.keywords]
    assert "repair" not in seeds_keywords and None not in seeds_keywords

    # The command hands on its own name `repair`, which its file binds
    # once: to what the switch holds when the command runs, as `runs_with`
    # gives it for the command's model.
    commands_keywords = [keyword.arg for keyword in of_the_command.keywords]
    assert commands_keywords.count("repair") == 1 and None not in commands_keywords
    handed = [
        ast.unparse(keyword.value)
        for keyword in of_the_command.keywords
        if keyword.arg == "repair"
    ]
    assert handed == ["repair"]
    command = trees[DRAFT_COMMAND]
    assert bound(command, "repair") == ["Name"]
    assignments = [
        ast.unparse(node)
        for node in ast.walk(command)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "repair"
            for target in node.targets
        )
    ]
    assert assignments == [
        "repair = runs_with(owner_reply_repair.CURRENT_REPAIR, model)"
    ]
    imports = [
        ast.unparse(node)
        for node in ast.walk(command)
        if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    assert "from agents import owner_reply_repair" in imports
    assert (
        "from agents.owner_reply_repair import runs_with, why_the_loop_cannot_run"
        in imports
    )
    assert bound(command, "owner_reply_repair") == ["alias"]
    assert bound(command, "runs_with") == ["alias"]
