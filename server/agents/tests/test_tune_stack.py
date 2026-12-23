"""The tuning harness beside the product (criterion T2-3 of
docs/specs/t2-a-tuning-harness.md): where DSPy and GEPA are installed,
which files import them, and which files import the harness.

Every file is read as text or as syntax, and no test here asks for a
database, builds an image or imports DSPy itself: one test asks two
interpreters of their own what they hold after their imports. That the
image of `tools` holds the two tools and the images of `server` and
`worker` hold neither is shown by the commands the progress file records.
Two tests hold the four targets, the gate's two lines and the options of
the two commands (criteria T2-12 and T2-16), and the last asks the spend
guard which records it reads (criterion T2-13).
"""

import ast
import dataclasses
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import load_command_class
from django.core.management.base import BaseCommand, CommandError

from agents.files import AgentFiles, repository_files
from agents.inspection_eval import DEFAULT_WORLD_DIR
from agents.spend import LedgerMissing, SpendGuard, append_line
from agents.tests.test_tracing import services_of

REPO_ROOT = Path(__file__).resolve().parents[3]
SERVER = REPO_ROOT / "server"
# The most a child process of a test may take, in seconds.
CHILD_LIMIT = 120

# The two tools, as the one group names them, and the wheels PyPI serves
# for them, by the SHA-256 the spec read them under on 2026-12-03.
PINNED = ["dspy==3.5.0", "gepa==0.1.4"]
VERSIONS = {"dspy": "3.5.0", "gepa": "0.1.4"}
WHEELS = {
    "dspy": "sha256:4e7b7eb62058b614f8debcbd907aa4252b539fccd555b077068b050141ab6fdd",
    "gepa": "sha256:12b971039599625c156d2231f6d72a29c31a22e9c237689459b5f1a3c353f532",
}
# What the lock gained with the group: the two tools and what DSPy asks
# for that the lock did not hold.
GAINED = [
    "attrs",
    "cachetools",
    "certifi",
    "charset-normalizer",
    "cloudpickle",
    "diskcache",
    "dspy",
    "gepa",
    "json-repair",
    "jsonschema",
    "jsonschema-specifications",
    "orjson",
    "pyyaml",
    "referencing",
    "regex",
    "requests",
    "rpds-py",
    "tqdm",
    "urllib3",
]
# What is never installed: DSPy reaches a provider through neither, since
# every call of a run is the project's own model class's.
NEVER = ("litellm", "openai")

# The one module that imports the two tools, and the harness's own tests,
# which may import them and the harness.
THE_ONE_MODULE = "tuning/gepa_run.py"
HARNESS = "tuning"
TOOLS = ("dspy", "gepa")
# The two commands that start the harness: each imports it inside
# `handle`, after it has refused a hosted copy.
COMMANDS = (
    "agents/management/commands/tune_inspection_agent.py",
    "agents/management/commands/tune_check_inspection_agent.py",
)


def is_a_harness_test(name: str) -> bool:
    """Whether a file under `server/` is one of the harness's own tests or
    their support."""
    folder, _, file = name.rpartition("/")
    return folder == "agents/tests" and (
        file == "tune_support.py"
        or (file.startswith("test_tune_") and file.endswith(".py"))
    )


def root_of(module: str) -> str:
    return module.split(".")[0]


def imported(tree: ast.AST) -> list[tuple[str, ast.AST]]:
    """Every module a syntax tree imports, by an `import`, a `from` or a
    call that is handed a module's name as a text, `import_module` and
    `__import__` among them, each with the node that imports it. A `from`
    with dots is of the file's own package and names no other."""
    found: list[tuple[str, ast.AST]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(alias.name, node) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module is not None:
                found.append((node.module, node))
                # `from agents import model` names `agents.model` as well.
                found += [(f"{node.module}.{alias.name}", node) for alias in node.names]
        elif isinstance(node, ast.Call):
            called = ast.unparse(node.func)
            if called.split(".")[-1] in ("import_module", "__import__"):
                for argument in node.args[:1]:
                    if isinstance(argument, ast.Constant) and isinstance(
                        argument.value, str
                    ):
                        found.append((argument.value, node))
    return found


def inside_handle(tree: ast.Module, node: ast.AST) -> bool:
    """Whether a node stands inside the method `handle` of the class
    `Command` of a command's file."""
    for outer in tree.body:
        if isinstance(outer, ast.ClassDef) and outer.name == "Command":
            for method in outer.body:
                if isinstance(method, ast.FunctionDef) and method.name == "handle":
                    return any(node is inner for inner in ast.walk(method))
    return False


def test_the_product_imports_nothing_of_dspy_and_nothing_of_the_harness() -> None:
    """protects=the product, the worker and a hosted copy run without DSPy
    and without the tuning harness: one module imports the two tools, and
    the harness is imported by itself, by its two commands once they have
    refused a hosted copy, and by its own tests (T2-3);
    fails_when=a Python file under `server/` but `tuning/gepa_run.py` and
    the harness's own tests imports `dspy` or `gepa`, by an `import`, a
    `from` or a name handed to `import_module`; a file outside
    `server/tuning/` but the two commands and those tests imports a module
    of `tuning`; or one of the two commands imports one outside its
    `handle`;
    no_claim=the files are read as syntax, so a name built at run time is
    not seen; what an interpreter loads is held by the next tests of this
    piece, in a new interpreter.
    """
    tools: dict[str, list[str]] = {}
    harness: dict[str, list[str]] = {}
    outside_handle: list[str] = []
    read = 0
    for path in sorted(SERVER.rglob("*.py")):
        name = path.relative_to(SERVER).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        read += 1
        for module, node in imported(tree):
            if root_of(module) in TOOLS:
                tools.setdefault(name, []).append(module)
            if root_of(module) == HARNESS and not name.startswith(f"{HARNESS}/"):
                harness.setdefault(name, []).append(module)
                if name in COMMANDS and not inside_handle(tree, node):
                    outside_handle.append(f"{name}: {module}")
    assert read > 800
    assert [
        name for name in tools if name != THE_ONE_MODULE and not is_a_harness_test(name)
    ] == []
    assert [
        name for name in harness if name not in COMMANDS and not is_a_harness_test(name)
    ] == []
    assert outside_handle == []


def test_the_reading_of_imports_sees_each_form() -> None:
    """protects=the test above reports every way a file can import a
    module that it names, so that it cannot pass by not looking;
    fails_when=an `import`, an `import … as`, a `from`, a `from` of a
    package that names a module, or a name handed to `import_module` or to
    `__import__` is not read as an import of that module, or an import
    inside a command's `handle` is not told from one outside it;
    no_claim=a name that is built at run time is not seen.
    """
    for line, module in (
        ("import dspy", "dspy"),
        ("import dspy.teleprompt as teleprompt", "dspy.teleprompt"),
        ("from gepa.api import optimize", "gepa.api"),
        ("from tuning import run", "tuning.run"),
        ("from tuning.run import tune_inspection_agent", "tuning.run"),
        ("module = import_module('tuning.gepa_run')", "tuning.gepa_run"),
        ("module = importlib.import_module('dspy')", "dspy"),
        ("module = __import__('gepa')", "gepa"),
    ):
        assert module in [name for name, _ in imported(ast.parse(line))], line
    # A `from` with dots is of the file's own package.
    relative = imported(ast.parse("from . import run\nimport json"))
    assert [name for name, _ in relative] == ["json"]
    command = ast.parse(
        "import tuning.record\n"
        "class Command:\n"
        "    def handle(self):\n"
        "        from tuning import run\n"
        "    def other(self):\n"
        "        from tuning import inspection\n"
    )
    where = {module: inside_handle(command, node) for module, node in imported(command)}
    assert where == {
        "tuning.record": False,
        "tuning": False,
        "tuning.run": True,
        "tuning.inspection": False,
    }


def distribution_of(requirement: str) -> str:
    """The name of the distribution a requirement names, in lower case,
    without its extras and its versions."""
    found = re.match(r"[A-Za-z0-9_.-]+", requirement)
    assert found is not None, requirement
    return found.group(0).lower()


def test_the_two_tools_are_pinned_in_the_group_tune_alone() -> None:
    """protects=DSPy and GEPA are the versions that were read, are
    installed only where a build names their group, and bring neither
    LiteLLM nor an OpenAI package: every call of a run is the project's
    own model class's (T2-3);
    fails_when=`server/pyproject.toml` names either tool anywhere but in
    the group `tune`, with another version, a range or an extra, names a
    default group, or holds another override for mypy that names DSPy,
    GEPA or the harness than the two written out here; the lock holds
    either tool at another version or from another wheel, holds `litellm`
    or `openai`, or lacks one of the nineteen packages it gained with the
    group;
    no_claim=the files are read as text; that the versions are still the
    newest is not held, and a later release is a change with its own
    reading; a group of another piece is held only to naming neither
    tool.
    """
    project = tomllib.loads((SERVER / "pyproject.toml").read_text())
    groups = project["dependency-groups"]
    assert groups["tune"] == PINNED
    # No extra of either, and no range.
    assert [distribution_of(name) for name in PINNED] == list(TOOLS)
    assert not [name for name in PINNED if "[" in name or name.count("==") != 1]
    named_elsewhere = [
        requirement
        for group, requirements in (
            ("project", project["project"]["dependencies"]),
            *groups.items(),
        )
        if group != "tune"
        for requirement in requirements
        if distribution_of(requirement) in (*TOOLS, *NEVER)
    ]
    assert named_elsewhere == []
    for extras in project["project"].get("optional-dependencies", {}).values():
        assert not [
            name for name in extras if distribution_of(name) in (*TOOLS, *NEVER)
        ]
    # `tune` is no default group: `uv sync` installs it only where a build
    # names it.
    assert "default-groups" not in project["tool"]["uv"]
    # mypy: DSPy has no stubs, and the one module may subclass its class.
    # No other override names either tool or the harness.
    ours = [
        override
        for override in project["tool"]["mypy"]["overrides"]
        if any(word in str(override["module"]) for word in ("dspy", "gepa", "tuning"))
    ]
    assert ours == [
        {"module": ["dspy", "dspy.*"], "ignore_missing_imports": True},
        {"module": "tuning.gepa_run", "disallow_subclassing_any": False},
    ]

    lock = tomllib.loads((SERVER / "uv.lock").read_text())
    packages = {package["name"]: package for package in lock["package"]}
    for name, version in VERSIONS.items():
        assert packages[name]["version"] == version, name
        assert [wheel["hash"] for wheel in packages[name]["wheels"]] == [
            WHEELS[name]
        ], name
    assert not [name for name in packages if "litellm" in name or "openai" in name]
    # The project's own entry names the group, with the two pins.
    own = packages["homeagent-server"]
    assert own["dev-dependencies"]["tune"] == [{"name": "dspy"}, {"name": "gepa"}]
    assert own["metadata"]["requires-dev"]["tune"] == [
        {"name": "dspy", "specifier": "==3.5.0"},
        {"name": "gepa", "specifier": "==0.1.4"},
    ]
    # GEPA asks for no package, and DSPy for none that is never installed.
    assert "dependencies" not in packages["gepa"]
    asked = [entry["name"] for entry in packages["dspy"]["dependencies"]]
    assert "gepa" in asked and not [name for name in asked if name in NEVER]
    # What the lock gained with the group: each is there.
    assert len(GAINED) == 19 and not [name for name in GAINED if name not in packages]


def test_the_image_of_tools_alone_installs_the_group() -> None:
    """protects=the images of `server` and `worker`, which run the product
    and its worker, and the production image hold no DSPy: the group is
    installed by a build argument that the `tools` service alone sets
    (T2-3);
    fails_when=`server/Dockerfile` installs with anything but `uv sync
    --frozen` and, last, the argument, names the group `tune` itself,
    gives the argument a default that is not empty, or installs a second
    time;
    `docker-compose.yml` gives the argument to another service than
    `tools`, or to `tools` with another value; the production
    `Dockerfile` installs without `--no-dev`, names a group or the
    argument; or `docker-compose.prod.yml` names either;
    no_claim=the files are read as text and no image is built here: what
    each image holds is shown by `import dspy` in each, which the progress
    file records, and for the production image by the founder's session's
    own look.
    """
    dockerfile = (SERVER / "Dockerfile").read_text().split("\n")
    commands = [line for line in dockerfile if line[:1] not in ("#", "")]
    installs = [line for line in commands if "uv sync" in line or "pip" in line]
    # One install, whose last word is the argument: where it is empty the
    # install is the one the images of `server` and `worker` always had.
    assert len(installs) == 1
    assert installs[0].startswith("RUN uv sync --frozen ")
    assert installs[0].endswith(" ${HA_UV_GROUPS}")
    assert installs[0].count("HA_UV_GROUPS") == 1
    assert dockerfile.count('ARG HA_UV_GROUPS=""') == 1
    assert dockerfile.index('ARG HA_UV_GROUPS=""') + 1 == dockerfile.index(installs[0])
    assert len([line for line in commands if "HA_UV_GROUPS" in line]) == 2
    # The Dockerfile itself names neither the group nor a tool.
    assert not [
        line
        for line in commands
        if "tune" in line or "dspy" in line.lower() or "gepa" in line.lower()
    ]

    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    services = services_of(compose)
    assert '      args:\n        HA_UV_GROUPS: "--group tune"\n' in services["tools"]
    # Under the build of `tools`, beside its context.
    lines = services["tools"].split("\n")
    build = lines.index("    build:")
    args = lines.index("      args:")
    assert build < lines.index("      context: ./server") < args
    assert lines[args + 1] == '        HA_UV_GROUPS: "--group tune"'
    assert not lines[args + 2].startswith("      ")
    for name, block in services.items():
        if name == "tools":
            continue
        told = [
            line
            for line in block.split("\n")
            if not line.lstrip().startswith("#")
            and ("HA_UV_GROUPS" in line or "args:" in line or "tune" in line)
        ]
        assert told == [], name
    # The three development services share the one Dockerfile.
    for name in ("server", "tools", "worker"):
        assert "      context: ./server" in services[name], name

    production = (REPO_ROOT / "Dockerfile").read_text().split("\n")
    installs = [
        line
        for line in production
        if line[:1] != "#" and ("uv sync" in line or "pip" in line)
    ]
    assert len(installs) == 1 and installs[0].startswith("RUN uv sync --frozen ")
    assert "--no-dev" in installs[0].split()
    assert not [word for word in installs[0].split() if "group" in word]
    for text in (
        (REPO_ROOT / "Dockerfile").read_text(),
        (REPO_ROOT / "docker-compose.prod.yml").read_text(),
        (REPO_ROOT / "scripts" / "check_prod.sh").read_text(),
    ):
        assert "HA_UV_GROUPS" not in text and "--group" not in text
        assert "dspy" not in text.lower() and "gepa" not in text.lower()


def loaded_after(imports: str) -> str:
    """What an interpreter of its own holds of the two tools, and of the
    two packages that are never installed, after Django is set up and
    `imports` are made: the names, in order, as it prints them."""
    script = (
        "import sys, django; django.setup(); "
        f"{imports}; "
        "print(sorted({name.split('.')[0] for name in sys.modules} "
        "& {'dspy', 'gepa', 'litellm', 'openai'}))"
    )
    child = subprocess.run(
        [sys.executable, "-c", script],
        cwd=SERVER,
        env={**os.environ, "DJANGO_SETTINGS_MODULE": "homeagent.settings"},
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_LIMIT,
    )
    assert child.returncode == 0, child.stderr[-2000:]
    return child.stdout


def test_the_app_and_the_harness_load_neither_tool_until_the_search() -> None:
    """protects=the product, both commands and every module of the
    harness but one can be loaded where DSPy is not installed, as in the
    images of `server` and `worker` and in the production image, and the
    one module that does load the two tools loads no LiteLLM (T2-3);
    fails_when=an interpreter of its own that sets Django up and imports
    `homeagent.urls`, `homeagent.wsgi`, the three commands' modules and
    every module of `tuning` but `gepa_run` holds a module of `dspy` or
    of `gepa`; or one that imports `tuning.gepa_run` holds neither, holds
    a module of `litellm` or of `openai`, or has not set
    `LITELLM_LOCAL_MODEL_COST_MAP`;
    no_claim=two child processes, in the image of `tools`, which holds
    both tools; that the other images hold neither is shown by the
    commands the progress file records. A child that has not ended after
    two minutes fails the test.
    """
    modules = sorted(path.stem for path in (SERVER / HARNESS).glob("*.py"))
    assert modules == ["__init__", "gepa_run", "inspection", "record", "reflection"] + [
        "run"
    ]
    without = [
        "homeagent.urls",
        "homeagent.wsgi",
        *(name.removesuffix(".py").replace("/", ".") for name in COMMANDS),
        "world.management.commands.build_inspection_tune_sets",
        HARNESS,
        *(f"{HARNESS}.{name}" for name in modules[2:]),
    ]
    assert len(without) == 10
    assert loaded_after("import " + ", ".join(without)) == "[]\n"
    with_the_search = loaded_after(
        "import os, tuning.gepa_run; "
        "print(os.environ.get('LITELLM_LOCAL_MODEL_COST_MAP'))"
    )
    assert with_the_search == "true\n['dspy', 'gepa']\n"


def recipe_of(makefile: str, target: str) -> list[str]:
    """The recipe of a target of the Makefile that is built first: the
    lines under it that begin with a tab."""
    lines = makefile.split("\n")
    start = lines.index(f"{target}: build")
    assert lines[start - 1] == f".PHONY: {target}"
    recipe = []
    for line in lines[start + 1 :]:
        if not line.startswith("\t"):
            break
        recipe.append(line)
    return recipe


def test_the_targets_and_the_gates_two_lines() -> None:
    """protects=a paid run, which loads DSPy and the packages it brings,
    holds the model key and not the owner role's database password; no
    target gives a run a version, a budget or a limit a person did not
    name; and the gate writes the two files of the tuning sets and starts
    no run (T2-3, T2-16);
    fails_when=the recipe of `tune-inspection-agent` or of
    `tune-check-inspection-agent` is another than the one line written
    here, which runs the command in `tools` with `HA_DB_OWNER_PASSWORD`
    handed in empty; the Makefile sets a default for `FROM`, `BUDGET`,
    `RUN` or `MAX_USD`; the two targets of the sets run another command
    or in another service than `server`; a script of the gate lacks its
    line directly after the golden file's; or a script, or another line
    of the Makefile, starts the harness;
    no_claim=the files are read as text and no target is run here: the
    gate runs the two targets of the sets, and the progress file records
    the stand-in run of `tune-inspection-agent`.
    """
    makefile = (REPO_ROOT / "Makefile").read_text()
    in_tools = "\t$(COMPOSE) run --rm -e HA_DB_OWNER_PASSWORD= tools uv run manage.py "
    world = "--dir /repo/var/world/seed-1-full"
    a_run = (
        f"{in_tools}tune_inspection_agent {world} --from $(FROM) --budget $(BUDGET) "
        "--max-usd $(MAX_USD) $(if $(MODEL),--model $(MODEL)) "
        "$(if $(REFLECTION_MODEL),--reflection-model $(REFLECTION_MODEL))"
    )
    a_check = (
        f"{in_tools}tune_check_inspection_agent {world} --run $(RUN) "
        "--max-usd $(MAX_USD)"
    )
    assert recipe_of(makefile, "tune-inspection-agent") == [a_run]
    assert recipe_of(makefile, "tune-check-inspection-agent") == [a_check]
    sets = (
        "\t$(COMPOSE) run --rm server uv run manage.py build_inspection_tune_sets "
        "--dir /repo/var/world/seed-$(SEED)-$(SCALE)"
    )
    assert recipe_of(makefile, "inspection-tune") == [sets]
    assert recipe_of(makefile, "inspection-tune-2") == [f"{sets} --second"]
    for name in ("FROM", "BUDGET", "RUN", "MAX_USD", "MODEL", "REFLECTION_MODEL"):
        assert not re.search(rf"^{name}\s*[:?+]?=", makefile, re.MULTILINE), name
    # Each command stands in one recipe, and the owner's password is
    # handed in empty by those two recipes and by no other line.
    recipes = [line for line in makefile.split("\n") if line.startswith("\t")]
    for command, times in (
        ("tune_inspection_agent", 1),
        ("tune_check_inspection_agent", 1),
        ("build_inspection_tune_sets", 2),
    ):
        assert len([line for line in recipes if f" {command} " in line]) == times
    assert len([line for line in recipes if "HA_DB_OWNER_PASSWORD=" in line]) == 2
    # No recipe runs one of the four targets: the gate's scripts run two.
    assert not [line for line in recipes if "tune" in line and "$(MAKE)" in line]
    assert not [line for line in recipes if re.search(r"\bmake \S*tune", line)]

    scripts = {
        path.name: path.read_text().split("\n")
        for path in sorted((REPO_ROOT / "scripts").glob("*.sh"))
    }
    for script, golden, tune in (
        ("check_inspections.sh", "inspection-golden", "inspection-tune"),
        ("check_more_kinds.sh", "inspection-golden-2", "inspection-tune-2"),
    ):
        lines = scripts[script]
        at = lines.index(f"make {golden} SEED=1 SCALE=full")
        assert lines[at + 1] == f"make {tune} SEED=1 SCALE=full", script
    commands = [
        (name, line)
        for name, lines in scripts.items()
        for line in lines
        if not line.lstrip().startswith("#") and "tune" in line
    ]
    assert commands == [
        ("check_inspections.sh", "make inspection-tune SEED=1 SCALE=full"),
        ("check_more_kinds.sh", "make inspection-tune-2 SEED=1 SCALE=full"),
    ]


def own_options(name: str) -> dict[str, object]:
    """The options a command of the agents' app adds to those every
    command has, each with its default."""
    parser = load_command_class("agents", name).create_parser("manage.py", name)
    every = vars(BaseCommand().create_parser("manage.py", "any").parse_args([]))
    return {
        option: default
        for option, default in vars(parser.parse_args([])).items()
        if option not in every
    }


def test_no_option_of_either_command_names_a_set_or_a_file_of_cases() -> None:
    """protects=a search can spend no measured set and a check compares
    under the run's own model: which cases are read follows from the
    starting version alone, and no option says otherwise (T2-12, T2-14);
    fails_when=`tune_inspection_agent` or `tune_check_inspection_agent`
    takes another option than those written here, an option for a set, a
    golden file or a file of cases, or the check one for a model; an
    option but the folder, the model and `--fixture` has a default; or an
    option is held to a type or a choice as it is read, so that a hosted
    copy would be told of an argument before it is refused;
    no_claim=the parsers are asked; what a run does with each option is
    the tests' of the run and of the check.
    """
    tune = own_options("tune_inspection_agent")
    assert tune == {
        "dir": str(DEFAULT_WORLD_DIR),
        "start": None,
        "budget": None,
        "max_usd": None,
        "model": settings.INSPECTION_AGENT_MODEL,
        "reflection_model": None,
        "fixture": False,
    }
    check = own_options("tune_check_inspection_agent")
    assert check == {
        "dir": str(DEFAULT_WORLD_DIR),
        "run": None,
        "max_usd": None,
        "fixture": False,
    }
    no_such = ("--golden", "--tune", "--cases", "--file", "--val", "--check")
    for name, refused in (
        ("tune_inspection_agent", no_such),
        ("tune_check_inspection_agent", (*no_such, "--model", "--from")),
    ):
        parser = load_command_class("agents", name).create_parser("manage.py", name)
        for option in refused:
            with pytest.raises(CommandError, match="unrecognized arguments"):
                parser.parse_args([option, "test"])
        # `--set` is read as the start of `--settings`, which every command
        # of Django has, and names no set.
        as_settings = vars(parser.parse_args(["--set", "test"]))
        assert as_settings["settings"] == "test"
        assert {
            option: value
            for option, value in as_settings.items()
            if option in (tune if name == "tune_inspection_agent" else check)
        } == (tune if name == "tune_inspection_agent" else check)
        # Every value is taken as text, whatever it is.
        taken = parser.parse_args(["--max-usd", "not an amount", "--dir", "nowhere"])
        assert (taken.max_usd, taken.dir) == ("not an amount", "nowhere")
    parser = load_command_class("agents", "tune_inspection_agent").create_parser(
        "manage.py", "tune_inspection_agent"
    )
    taken = parser.parse_args(["--budget", "many", "--from", "v9"])
    assert (taken.budget, taken.start) == ("many", "v9")


# --- T2-13: the guard's question --------------------------------------------------------


def test_the_guard_asks_the_tuning_record_whether_money_was_spent(
    files: AgentFiles, tmp_path: Path
) -> None:
    """protects=a ledger that is missing is not started empty where a
    tuning run has spent money: the guard asks the harness's tracked
    record with the agents' and the repair eval's, and a place that
    builds the agents' files without the harness's three is as it was
    (T2-13);
    fails_when=with the tuning record set and holding a line a guard
    whose ledger is missing starts one, or raises another error than
    `LedgerMissing` that names the record; where the record is not set
    `AgentFiles.spend` gives another list than the eight it gives, the
    first five agents', the repair eval's, the homeowner assistant's and
    then the architectural request agent's; the three fields have another
    default than none or do not stand last; or the checkout's own files
    name another record, page or folder;
    no_claim=the records are a test's own files, and no line of the
    checkout's tracked record is read or written here.
    """
    eight = (
        files.runs_record,
        files.lender_runs_record,
        files.report_runs_record,
        files.inspection_runs_record,
        files.owner_reply_runs_record,
        files.owner_reply_repair_runs_record,
        files.homeowner_assistant_runs_record,
        files.architectural_request_runs_record,
    )
    # The agents' tests hand in files that name none of the three.
    assert files.tuning_runs_record is None and files.tuning_runs_document is None
    assert files.tuning_runs is None
    assert files.spend.runs_records == eight
    names = [one.name for one in dataclasses.fields(AgentFiles)]
    assert names[-3:] == ["tuning_runs_record", "tuning_runs_document", "tuning_runs"]
    assert [one.default for one in dataclasses.fields(AgentFiles)[-3:]] == [None] * 3

    record = tmp_path / "docs" / "tuning-runs.jsonl"
    with_tuning = dataclasses.replace(files, tuning_runs_record=record)
    assert with_tuning.spend.runs_records == (*eight, record)
    assert with_tuning.spend.ledger == files.spend.ledger
    assert with_tuning.spend.lock == files.spend.lock

    # No line anywhere: a ledger is started, empty.
    guard = SpendGuard(with_tuning.spend)
    with guard:
        assert guard.ready().attempts == {}
    files.spend_ledger.unlink()
    # A line of a tuning run, and no ledger: money was spent that this
    # checkout's ledger does not know of.
    append_line(record, {"kind": "opened", "run": "20261203T100000000000Z"})
    with guard, pytest.raises(LedgerMissing) as missing:
        guard.ready()
    assert str(record) in missing.value.reason
    assert not files.spend_ledger.exists()
    # Where the record is not set, the same folder starts a ledger.
    with SpendGuard(files.spend) as without:
        assert without.ready().attempts == {}

    tracked = repository_files()
    assert tracked.tuning_runs_record == REPO_ROOT / "docs/evals/tuning-runs.jsonl"
    assert tracked.tuning_runs_document == REPO_ROOT / "docs/evals/tuning.md"
    assert tracked.tuning_runs == REPO_ROOT / "var" / "tune"
    assert tracked.spend.runs_records[-1] == tracked.tuning_runs_record
    assert len(tracked.spend.runs_records) == len(set(tracked.spend.runs_records))
    assert tracked.spend.runs_records[:-1] == (
        tracked.runs_record,
        tracked.lender_runs_record,
        tracked.report_runs_record,
        tracked.inspection_runs_record,
        tracked.owner_reply_runs_record,
        tracked.owner_reply_repair_runs_record,
        tracked.homeowner_assistant_runs_record,
        tracked.architectural_request_runs_record,
    )
