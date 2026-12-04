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
process that runs the tests.
"""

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
    longer the product's, the `dev` group's and those 25, server/Dockerfile
    does not install the group, or the production Dockerfile names a group
    or loses `--no-dev`;
    no_claim=the files are read as text and no image is built: that the
    production image holds none of the three packages is asked of the
    image itself by scripts/check_prod.sh.
    """
    project = tomllib.loads((SERVER / "pyproject.toml").read_text())
    assert project["dependency-groups"][GROUP] == [PINNED]
    assert set(project["dependency-groups"]) == {"dev", GROUP}
    assert not any("lang" in name for name in project["project"]["dependencies"])

    packages = _lock()
    assert packages["langgraph"]["version"] == VERSION
    root = packages["homeagent-server"]
    assert root["dev-dependencies"][GROUP] == [{"name": "langgraph"}]
    assert root["metadata"]["requires-dev"][GROUP] == [
        {"name": "langgraph", "specifier": f"=={VERSION}"}
    ]

    # What the product installs reaches none of the 25, and the lock holds
    # nothing but the product's, the `dev` group's and those.
    product = _reached(packages, root["dependencies"])
    dev = _reached(packages, root["dev-dependencies"]["dev"])
    graph = _reached(packages, root["dev-dependencies"][GROUP])
    assert not product & GROUP_ALONE
    assert not dev & GROUP_ALONE
    assert graph - product - dev == GROUP_ALONE
    assert set(packages) - {"homeagent-server"} == product | dev | GROUP_ALONE
    assert len(packages) == 81

    development = (SERVER / "Dockerfile").read_text()
    assert [line for line in development.splitlines() if "uv sync" in line] == [
        f"RUN uv sync --frozen --group {GROUP}"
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


def _a_pytest_of_its_own(options: list[str]) -> subprocess.CompletedProcess[str]:
    """A pytest in a process of its own, in the server's folder, so that it
    reads the gate's configuration, on the first test of this file, which
    reads files and imports nothing of the graph."""
    test = (
        "agents/tests/test_owner_reply_graph_images.py::"
        "test_the_group_holds_langgraph_alone_and_no_hosted_copy_installs_it"
    )
    script = (
        "import sys, pytest\n"
        f"code = pytest.main({[*options, test]!r})\n"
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
    folder, with no option of its own, on one test that reads files, does
    not pass that test or ends holding a module of `langsmith`; or the
    same pytest with `addopts` emptied does not hold
    `langsmith.pytest_plugin`, which is the control: it shows that the
    plugin is there to be kept out and that the question can be answered
    yes;
    no_claim=two child processes, which reach no database; the child reads
    pyproject.toml as the gate's three lines do, and no line of
    scripts/test_server.sh is run. A child that has not ended after four
    minutes fails the test.
    """
    kept_out = _a_pytest_of_its_own([])
    assert kept_out.returncode == 0, kept_out.stdout + kept_out.stderr
    assert kept_out.stdout.splitlines()[-1] == "held []", kept_out.stdout

    # The control: with no `addopts` the plugin is loaded.
    let_in = _a_pytest_of_its_own(["-o", "addopts="])
    assert let_in.returncode == 0, let_in.stdout + let_in.stderr
    last = let_in.stdout.splitlines()[-1]
    assert last.startswith("held [") and f"'{PLUGIN_MODULE}'" in last, let_in.stdout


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
