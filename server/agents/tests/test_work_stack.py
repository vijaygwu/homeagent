"""The development stack of the work that starts by itself
(docs/specs/s2-work-on-temporal.md, "The development stack"; criteria 20
and 21): the two services and their volume in the Compose file, the make
targets that start and stop them, the three lines that every recipe that
touches the development database begins with, the gate's script and its
place, the pinned versions, and that every server a test starts comes
from the image's own binary.

Every file is read as text and nothing is run: no test here asks for a
database, starts a container or reaches a server. That the stack does
what these files say is shown by `scripts/check_work.sh`, in the gate.
"""

import ast
import os
import re
import tomllib
from pathlib import Path

from agents.tests.test_tracing import services_of

REPO_ROOT = Path(__file__).resolve().parents[3]
SERVER = REPO_ROOT / "server"

# The three lines of `make work-stop`: the worker before its server, so
# that it can end its schedule and its pass, and then both containers.
WORK_STOP = [
    "$(COMPOSE) --profile work stop worker",
    "$(COMPOSE) --profile work stop temporal",
    "$(COMPOSE) --profile work rm -f worker temporal",
]
# The make targets that write to the development database.
WRITE_TO_THE_DATABASE = [
    "load-world",
    "replay",
    "load-documents",
    "load-vendor-records",
    "load-staff-names",
    "load-inspections",
    "load-upkeep",
    "load-owner-emails",
    "check-years",
    "prepare-lender-eval",
    "prepare-report-eval",
    "eval-invoice-agent",
    "eval-lender-agent",
]
TARGET = re.compile(r"^([a-z][a-z0-9-]*):(?!=)(.*)$")


def recipes() -> dict[str, tuple[str, list[str]]]:
    """The Makefile's targets: for each, what stands after its colon and
    the lines of its recipe, without their tab. A line that sets a
    variable for a target is no target's line."""
    found: dict[str, tuple[str, list[str]]] = {}
    name: str | None = None
    for line in (REPO_ROOT / "Makefile").read_text().split("\n"):
        if line.startswith("\t"):
            if name is not None:
                found[name][1].append(line[1:])
            continue
        name = None
        match = TARGET.match(line)
        if match is None or "=" in match.group(2):
            continue
        name = match.group(1)
        found[name] = (match.group(2).strip(), [])
    return found


def test_every_recipe_that_touches_the_database_stops_a_worker_first() -> None:
    """protects=no migration, no reset, no gate and no load meets a worker
    that runs: a worker that handled what a load took in before the load
    did would make a seed fail or a gate read another world (criterion
    21; worker rule 6);
    fails_when=the recipe of `up`, `down`, `reset`, `check` or one of the
    thirteen targets that write to the development database does not
    begin with the three lines of `work-stop`, in their order, the worker
    stopped before its server; `work-stop` is not those three lines and
    no other; or the list of the targets that write is not the thirteen;
    no_claim=the Makefile is read as text; a target that comes to write
    to the database is added to the list here by whoever adds it, and a
    command run by hand stops no worker.
    """
    found = recipes()
    assert found["work-stop"] == ("", WORK_STOP)
    assert len(WRITE_TO_THE_DATABASE) == 13
    assert len(set(WRITE_TO_THE_DATABASE)) == 13
    for name in ("up", "down", "reset", "check", *WRITE_TO_THE_DATABASE):
        assert found[name][1][:3] == WORK_STOP, name
        # And something after them: the recipe's own lines.
        assert len(found[name][1]) > 3, name
    # A target that only reads, writes files or runs the tests does not.
    for name in ("build", "types", "test", "world", "work", "work-server"):
        assert found[name][1][:1] != WORK_STOP[:1], name


def test_only_work_and_work_server_start_the_two_services() -> None:
    """protects=a worker runs only where a person asked for one: `make
    up` starts none, and the gate starts one through `make work`, in its
    one script (criterion 21);
    fails_when=a recipe but those of `work` and `work-server` brings up,
    runs or starts a service under the profile `work`, or names `make
    work`; `work-server` does not start `temporal` alone and wait until
    it is healthy; `work` does not run `build` and `work-server` first
    and then start `worker` alone, handing Compose `WORK_ARGS` on that
    line as it was given on make's own command line, and empty where it
    was not; `build` does not name the profile; or `reset` does not
    discard the volumes with the profile named;
    no_claim=the Makefile is read as text; the scripts a recipe calls
    are not read here, but for the gate's own, whose place the next test
    holds.
    """
    found = recipes()
    assert found["work-server"] == (
        "",
        ["$(COMPOSE) --profile work up -d --wait temporal"],
    )
    assert found["work"] == (
        "build work-server",
        [
            (
                'SEED="$(SEED)" SCALE="$(SCALE)" '
                'WORK_ARGS="$(if $(filter command line,$(origin WORK_ARGS)),'
                '$(WORK_ARGS))" $(COMPOSE) --profile work up -d worker'
            )
        ],
    )
    assert found["build"][1] == ["$(COMPOSE) --profile tools --profile work build"]
    assert found["reset"][1][3:] == ["$(COMPOSE) --profile work down -v"]
    assert found["down"][1][3:] == ["$(COMPOSE) down"]
    starts = re.compile(r"--profile work\b.*\b(up|run|start|restart|create)\b")
    for name, (_, lines) in found.items():
        if name in ("work", "work-server"):
            continue
        for line in lines:
            assert starts.search(line) is None, (name, line)
            assert re.search(r"\b(make|\$\(MAKE\)) work\b", line) is None, (name, line)
            assert "worker" not in line or line in WORK_STOP, (name, line)
    assert ".PHONY: work work-server work-stop" in (
        (REPO_ROOT / "Makefile").read_text().split("\n")
    )


def test_the_gates_script_of_the_worker_stands_after_the_worlds_load() -> None:
    """protects=the gate shows the two services, the command in its
    container, a pass that ran and the stop, with a worker that has
    nothing to do, right after the world is loaded and before an email is
    in, so that the gate's later lines meet what they met (criterion 21;
    worker rule 6);
    fails_when=`scripts/check_work.sh` is not a line of `make check`, does
    not stand on the line after `scripts/check_full_world.sh`, stands
    there twice, cannot be executed, does not start the worker through
    `make work` with the stand-in and the invoice agent alone, or does not
    stop it with the first line of `work-stop` and remove both containers
    with the other two;
    no_claim=the Makefile and the script are read as text; that the
    script passes is the gate's own run.
    """
    check = recipes()["check"][1]
    assert check.count("scripts/check_work.sh") == 1
    at = check.index("scripts/check_full_world.sh")
    assert check[at + 1] == "scripts/check_work.sh"
    assert check[at - 1] == "$(MAKE) test"
    path = REPO_ROOT / "scripts" / "check_work.sh"
    assert os.access(path, os.X_OK)
    script = path.read_text().split("\n")
    assert script[0] == "#!/bin/sh" and "set -eu" in script
    assert script.count('make work WORK_ARGS="--model stand-in --agents invoice"') == 1
    assert 'WORK="docker compose --profile work"' in script
    stops = [
        script.index("$WORK stop worker"),
        script.index("$WORK stop temporal"),
        script.index("$WORK rm -f worker temporal"),
    ]
    assert stops == sorted(stops)
    assert (
        script.index('make work WORK_ARGS="--model stand-in --agents invoice"')
        < stops[0]
    )


def test_the_compose_file_holds_the_two_services_under_their_profile() -> None:
    """protects=the development stack gains Temporal's server and the
    worker, started only on request, the server's UI on the laptop's own
    address alone and its gRPC port nowhere, the worker with the app's
    variables and never a Braintrust key, stopped with ten minutes to
    finish its command and never started again by itself (criterion 21);
    fails_when=the Compose file's services are not the seven; `temporal`
    or `worker` does not stand under the profile `work`, or another
    service does; `worker` has a port or a health check, is given a
    Braintrust variable, lacks `stop_grace_period: 10m` or `restart:
    "no"`, does not wait for the database and for `temporal` to be
    healthy, is not built from `./server` with the app's working folder
    and mount, is not given the app's variables and Temporal's address,
    or does not run `manage.py work` on the loaded world with its command
    ending in `${WORK_ARGS:---model stand-in}`; `temporal` runs another
    command, publishes another port than its UI's or on another address
    than 127.0.0.1, gives its port a default, is given a variable, lacks
    its health check or its volume; or the volume is not declared;
    no_claim=the file is read as text, by the lines of each service's
    block; what Compose makes of it is the gate's script's.
    """
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    services = services_of(compose)
    assert list(services) == [
        "db",
        "server",
        "tools",
        "temporal",
        "worker",
        "web",
        "e2e",
    ]
    under_work = [
        name for name, block in services.items() if '    profiles: ["work"]' in block
    ]
    assert under_work == ["temporal", "worker"]

    worker = [line for line in services["worker"].split("\n") if line.strip()]
    assert [line for line in worker if not line.startswith("     ")] == [
        "    build:",
        '    profiles: ["work"]',
        "    working_dir: /repo/server",
        (
            "    command: uv run manage.py work --dir "
            "/repo/var/world/seed-${SEED:-1}-${SCALE:-full} "
            "${WORK_ARGS:---model stand-in}"
        ),
        "    environment:",
        "    volumes:",
        "    depends_on:",
        '    restart: "no"',
        "    stop_grace_period: 10m",
    ]
    assert "      context: ./server" in worker
    assert "      - .:/repo" in worker
    at = worker.index("    depends_on:")
    assert worker[at + 1 : at + 5] == [
        "      db:",
        "        condition: service_healthy",
        "      temporal:",
        "        condition: service_healthy",
    ]
    assert "BRAINTRUST" not in services["worker"].upper()

    def variables(block: str) -> list[str]:
        lines = block.split("\n")
        start = lines.index("    environment:") + 1
        found = []
        for line in lines[start:]:
            if not line.startswith("      "):
                break
            if not line.strip().startswith("#"):
                found.append(line.strip())
        return found

    # The app's variables without the two of Braintrust, and the address.
    of_the_app = [
        line for line in variables(services["server"]) if "BRAINTRUST" not in line
    ]
    assert variables(services["worker"]) == [
        *of_the_app,
        "HA_TEMPORAL_ADDRESS: temporal:7233",
    ]
    assert "ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:-}" in of_the_app

    temporal = [
        line
        for line in services["temporal"].split("\n")
        if line.strip() and not line.strip().startswith("#")
    ]
    assert temporal == [
        "    image: temporalio/temporal:1.10.1",
        '    profiles: ["work"]',
        (
            "    command: server start-dev --ip 0.0.0.0 --db-filename "
            "/home/temporal/temporal.db"
        ),
        "    ports:",
        '      - "127.0.0.1:${HA_TEMPORAL_UI_PORT:?copy .env.example to .env}:8233"',
        "    volumes:",
        "      - temporal_data:/home/temporal",
        "    healthcheck:",
        (
            '      test: ["CMD", "temporal", "operator", "cluster", "health", '
            '"--address", "127.0.0.1:7233"]'
        ),
        "      interval: 2s",
        "      retries: 30",
    ]
    # Declared with the other volumes, and published nowhere else.
    declared = compose[compose.index("\nvolumes:\n") :]
    assert "  temporal_data: {}" in declared.split("\n")
    assert compose.count("7233") == 2 and compose.count("8233") == 1

    example = (REPO_ROOT / ".env.example").read_text().split("\n")
    assert example.count("HA_TEMPORAL_UI_PORT=8233") == 1
    assert (
        "# A second worktree changes COMPOSE_PROJECT_NAME and the five ports."
        in example
    )


def test_the_versions_are_pinned_and_the_two_tags_are_one() -> None:
    """protects=the server the tests start and the server the stack runs
    are one version, and the SDK is the one the lock holds: a new tag is
    one change in two places, which this test holds to each other
    (criterion 20; worker rule 11);
    fails_when=`server/Dockerfile` copies the CLI's binary out of another
    image or tag than `docker-compose.yml` runs, either names the image
    more than once or with no tag of digits and dots,
    `server/pyproject.toml` does not ask for `temporalio==1.37.0`, the
    lock holds another version of it, or the binary is copied to another
    place than the tests start it from;
    no_claim=the files are read as text and as TOML; that the image holds
    the binary at that tag is what a build shows.
    """
    tag = re.compile(r"temporalio/temporal:([0-9]+(?:\.[0-9]+)+)\b")
    dockerfile = (SERVER / "Dockerfile").read_text()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    in_the_dockerfile = [
        line for line in dockerfile.split("\n") if not line.startswith("#")
    ]
    assert (
        "COPY --from=temporalio/temporal:1.10.1 /usr/local/bin/temporal "
        "/usr/local/bin/temporal"
    ) in in_the_dockerfile
    of_the_image = tag.findall("\n".join(in_the_dockerfile))
    of_the_stack = tag.findall(
        "\n".join(
            line for line in compose.split("\n") if not line.strip().startswith("#")
        )
    )
    assert of_the_image == of_the_stack == ["1.10.1"]
    assert dockerfile.count("temporalio/temporal") == 1
    assert compose.count("temporalio/temporal") == 1

    project = tomllib.loads((SERVER / "pyproject.toml").read_text())
    asked = [
        line
        for line in project["project"]["dependencies"]
        if line.startswith("temporalio")
    ]
    assert asked == ["temporalio==1.37.0"]
    lock = tomllib.loads((SERVER / "uv.lock").read_text())
    held = [
        package["version"]
        for package in lock["package"]
        if package["name"] == "temporalio"
    ]
    assert held == ["1.37.0"]


def test_every_server_a_test_starts_comes_from_the_images_own_binary() -> None:
    """protects=the gate needs no more of the network than it did: no
    test downloads a server (criterion 20);
    fails_when=a call of `start_local` in a file of the server names no
    `dev_server_existing_path`, names another path than the binary's in
    the image, or no file of the tests calls `start_local` at all, so
    that this test would hold nothing;
    no_claim=the files are read by their syntax: a call made through
    another name is not seen. That the tests pass with the network cut is
    a run the progress file records.
    """
    calls: list[tuple[str, ast.Call]] = []
    for path in sorted(SERVER.rglob("*.py")):
        text = path.read_text()
        if "start_local" not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "start_local"
            ):
                calls.append((path.relative_to(SERVER).as_posix(), node))
    assert [name for name, _ in calls] == ["agents/tests/work_support.py"]
    for name, call in calls:
        handed = {keyword.arg: keyword.value for keyword in call.keywords}
        assert "dev_server_existing_path" in handed, name
        assert "dev_server_startup_timeout" in handed, name
        path_handed = handed["dev_server_existing_path"]
        assert isinstance(path_handed, ast.Name) and path_handed.id == "BINARY", name
    support = (SERVER / "agents" / "tests" / "work_support.py").read_text()
    assert 'BINARY = "/usr/local/bin/temporal"' in support.split("\n")


def test_a_hosted_copy_is_told_and_checked_that_it_runs_no_worker() -> None:
    """protects=the production check asks the production image, and the
    hosting's own page says, that a hosted copy runs no worker (criterion
    9; worker rule 5);
    fails_when=`scripts/check_prod.sh` no longer runs `manage.py work` in
    a container of `prod-app` under HA_HTTPS=1 with no database, or holds
    it to another line than the refusal's and an exit of 1; or
    `docs/hosting/railway.md` no longer says that a hosted copy runs no
    worker and no Temporal server; or the production stack or the top
    folder's Dockerfile names Temporal;
    no_claim=the files are read as text; the check itself is `make
    check-prod`'s run.
    """
    script = (REPO_ROOT / "scripts" / "check_prod.sh").read_text().split("\n")
    asked = [
        line for line in script if "manage.py work" in line and not line.startswith("#")
    ]
    assert asked == [
        (
            "WORK_REFUSED='python manage.py work --company "
            '00000000-0000-4000-8000-000000000000 --once 2>&1; echo "exit $?"\''
        )
    ]
    (held,) = [line for line in script if '"$WORK_REFUSED"' in line]
    assert held.startswith('[ "$($C run --rm --no-deps -T -e HA_HTTPS=1 ')
    assert " prod-app sh -c " in held and "prod-db" not in held
    assert held.endswith(
        '= "CommandError: work: a hosted copy runs no work by itself|exit 1|" ]'
    )
    hosting = (REPO_ROOT / "docs" / "hosting" / "railway.md").read_text()
    assert (
        "A hosted copy runs no worker and no Temporal server, and `manage.py "
        "work`, the command that runs a worker on the laptop, refuses to start "
        "there"
    ) in hosting
    for name in ("docker-compose.prod.yml", "Dockerfile", "db/Dockerfile"):
        assert "temporal" not in (REPO_ROOT / name).read_text().lower(), name
