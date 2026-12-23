"""`manage.py work` before it reaches Temporal
(docs/specs/s2-work-on-temporal.md, "The command"): each refusal with its
one line, what the worker says as it starts, the reading of the company's
row, and that a hosted copy and the app import nothing of `temporalio`.

Every test that asks for a database is rolled back, and most ask for
none: a test with no database mark cannot reach one, so a refusal shown
there was made before the database was asked anything. No test here
starts a server or reaches one: where the command would go on to
Temporal, a class of the test's stands in the place of the worker's
dealings with it and keeps what it was handed.
"""

import asyncio
import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar
from uuid import UUID, uuid4

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import InterfaceError, OperationalError, ProgrammingError
from temporalio.worker import Worker

from accounts.models import Company
from actions.tests.world import World
from agents import follow, follow_temporal, work_temporal
from agents.management.commands import work as command
from agents.management.commands.work import Asked, asked_for, carry_out, company_found
from agents.tests.support import Ran, manage
from agents.work import AGENT_NAMES, Work, call_agent
from tenancy.context import set_company

Json = dict[str, Any]
SERVER = Path(__file__).resolve().parents[2]
A_COMPANY = "00000000-0000-4000-8000-0000000000b2"

# The ends of the refusals' lines, each written out once.
NOT_OF_THE_TABLE = (
    "is not an agent of the table: homeowner_assistant, architectural_request, "
    "close, invoice, lender, report, inspection, owner_reply"
)
NO_MODEL_BUT_THE_STAND_IN = (
    "is not taken: a model is named by its agent's own setting, and only "
    "stand-in is said here"
)
NO_AMOUNT = "is not an amount in dollars above zero with at most two decimals"
# Texts `Decimal` reads as a number above zero, or overflows on, and
# `--max-usd-a-day` refuses: an exponent, white space before, after and as
# a line's end, an underscore, a sign, a digit that is not ASCII (a
# full-width five and an Arabic-Indic five, written by their numbers),
# eight digits, a point with nothing before or after it, and three
# decimals of zeros.
NOT_WRITTEN_AS_AN_AMOUNT = (
    "1e1",
    "1E1",
    "1e1000000",
    " 5",
    "5 ",
    "5\n",
    "1_0",
    "+5",
    chr(0xFF15),
    chr(0x0665),
    "12345678",
    "5.",
    ".5",
    "5.000",
    "1.2.3",
)
# How long a child process of a test may run, in seconds.
CHILD_LIMIT = 120
NOT_WITH_THE_STAND_IN = "it is not taken with --model stand-in, which calls no model"
# What the worker says of the four agents the stand-in does not run, and of
# the two a real model does not run while the stand-in answers in the request.
NO_ASSISTANT = "work: homeowner_assistant is not run: its command refuses the stand-in"
ANSWERED_IN_THE_REQUEST = (
    "work: homeowner_assistant is not run: HA_ASSISTANT_STAND_IN is on, and the "
    "stand-in reads each question as it is asked"
)
NO_REQUESTS = "work: architectural_request is not run: its command refuses the stand-in"
READ_IN_THE_REQUEST = (
    "work: architectural_request is not run: HA_ARCHITECTURAL_STAND_IN is on, and "
    "the stand-in reads each request as it is sent"
)
NO_INSPECTION = (
    "work: inspection is not run: the stand-in knows only a world's pictures, "
    "and no --dir was given"
)
NO_OWNER_REPLY = "work: owner_reply is not run: its command refuses the stand-in"


def options(**given: Any) -> Json:
    """The command's options as argparse hands them: every value a text
    or nothing, and `--once` a truth value."""
    return {
        "company": None,
        "dir": None,
        "once": False,
        "interval": None,
        "agents": None,
        "batch": None,
        "model": None,
        "max_usd_a_day": None,
        **given,
    }


def refusal(**given: Any) -> str:
    """The one line `asked_for` refuses these options with."""
    with pytest.raises(CommandError) as refused:
        asked_for(options(**given))
    return str(refused.value)


class NeverBuilt:
    """Stands in for the worker's dealings with Temporal where the
    command must refuse before it gets there."""

    def __init__(self, **handed: Any) -> None:
        raise AssertionError("the command went on to Temporal")


class Kept:
    """Stands in for the worker's dealings with Temporal: it keeps what
    it was handed, and its run ends at once."""

    built: ClassVar[list["Kept"]] = []

    def __init__(self, **handed: Any) -> None:
        self.handed = handed
        self.ran = False
        Kept.built.append(self)

    async def run(self) -> None:
        self.ran = True


@pytest.fixture
def no_temporal(monkeypatch: pytest.MonkeyPatch) -> None:
    """The command must refuse before it reaches Temporal."""
    monkeypatch.setattr(work_temporal, "Carrier", NeverBuilt)


@pytest.fixture
def kept(monkeypatch: pytest.MonkeyPatch) -> list[Kept]:
    """What the command hands the worker's dealings with Temporal."""
    Kept.built.clear()
    monkeypatch.setattr(work_temporal, "Carrier", Kept)
    return Kept.built


@dataclass
class Companies:
    """The companies the command's reading finds, and each id it was
    asked for."""

    there: set[UUID] = field(default_factory=set)
    asked: list[UUID] = field(default_factory=list)


@pytest.fixture
def companies(monkeypatch: pytest.MonkeyPatch) -> Companies:
    """A reading of the test's own in the place of the command's, which
    reads in a thread of its own: a rolled-back test's rows are not seen
    from another thread's connection. The real reading is asked in the
    test's own thread, by the test that needs it."""
    found = Companies()

    def reads(company_id: UUID) -> bool:
        found.asked.append(company_id)
        return company_id in found.there

    monkeypatch.setattr(command, "read_the_company", reads)
    return found


def a_world_folder(folder: Path, company_id: UUID | str) -> Path:
    """A folder whose id-map.json names a company, as a load writes it."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "id-map.json").write_text(
        json.dumps({"company": str(company_id), "associations": {}, "units": {}})
    )
    return folder


# --- The arguments (criterion 1) ----------------------------------------------------


@pytest.mark.usefixtures("no_temporal")
@pytest.mark.parametrize(
    ("given", "line"),
    [
        # `--company` or `--dir`, exactly one.
        ({}, "work: --company: say exactly one of --company and --dir"),
        (
            {"company": A_COMPANY, "dir": "/a/world"},
            "work: --company: say exactly one of --company and --dir",
        ),
        (
            {"company": "the first one"},
            "work: --company: 'the first one' is not a company's id",
        ),
        # `--interval`, a whole number from 1 to 3,600, and not with `--once`.
        *[
            (
                {"company": A_COMPANY, "interval": text},
                f"work: --interval: {text!r} is not a whole number from 1 to 3,600",
            )
            for text in ("0", "3601", "-1", "1.5", "soon", "", " 15", "+5")
        ],
        (
            {"company": A_COMPANY, "once": True, "interval": "15"},
            "work: --interval: it is not taken with --once, which makes one pass",
        ),
        # `--agents`: names of the table, each once, and not none.
        ({"company": A_COMPANY, "agents": ""}, "work: --agents: it names no agent"),
        ({"company": A_COMPANY, "agents": " , "}, "work: --agents: it names no agent"),
        (
            {"company": A_COMPANY, "agents": "close,mailbox"},
            f"work: --agents: 'mailbox' {NOT_OF_THE_TABLE}",
        ),
        (
            {"company": A_COMPANY, "agents": "close,,invoice"},
            f"work: --agents: '' {NOT_OF_THE_TABLE}",
        ),
        (
            {"company": A_COMPANY, "agents": "prepare_closes"},
            f"work: --agents: 'prepare_closes' {NOT_OF_THE_TABLE}",
        ),
        (
            {"company": A_COMPANY, "agents": "invoice,close,invoice"},
            "work: --agents: invoice is named twice",
        ),
        # `--batch`, a whole number from 1 to 50.
        *[
            (
                {"company": A_COMPANY, "batch": text},
                f"work: --batch: {text!r} is not a whole number from 1 to 50",
            )
            for text in ("0", "51", "many", "2.0", "")
        ],
        # `--model`: the stand-in or nothing.
        *[
            (
                {"company": A_COMPANY, "model": text, "max_usd_a_day": "5"},
                f"work: --model: {text!r} {NO_MODEL_BUT_THE_STAND_IN}",
            )
            for text in ("claude-opus-5-5", "Stand-in", "")
        ],
        # `--max-usd-a-day`: dollars above zero with at most two decimals.
        *[
            (
                {"company": A_COMPANY, "max_usd_a_day": text},
                f"work: --max-usd-a-day: {text!r} {NO_AMOUNT}",
            )
            for text in ("0", "0.00", "-1", "1.001", "0.005", "a lot", "", "inf")
        ],
        # And written in ASCII digits, at most seven before the point, and
        # nothing else: what `Decimal` would read, and what it would
        # overflow on, is refused as text.
        *[
            (
                {"company": A_COMPANY, "max_usd_a_day": text},
                f"work: --max-usd-a-day: {text!r} {NO_AMOUNT}",
            )
            for text in NOT_WRITTEN_AS_AN_AMOUNT
        ],
        (
            {"company": A_COMPANY, "model": "stand-in", "max_usd_a_day": "5"},
            f"work: --max-usd-a-day: {NOT_WITH_THE_STAND_IN}",
        ),
        # With the stand-in and no folder the Inspection agent is not run,
        # and the Owner reply agent never: asked for alone, nothing is left.
        (
            {"company": A_COMPANY, "model": "stand-in", "agents": "inspection"},
            "work: no agent is left to run",
        ),
        (
            {
                "company": A_COMPANY,
                "model": "stand-in",
                "agents": "owner_reply,inspection",
            },
            "work: no agent is left to run",
        ),
        # The homeowner assistant and the architectural request agent are run
        # with neither while the stand-in answers inside the request, as it
        # does where nothing is set.
        *[
            (
                {"company": A_COMPANY, "agents": agent, **how},
                "work: no agent is left to run",
            )
            for agent in ("homeowner_assistant", "architectural_request")
            for how in ({"model": "stand-in"}, {"max_usd_a_day": "5"})
        ],
    ],
)
def test_an_argument_that_is_not_as_the_command_takes_it_is_refused_with_one_line(
    given: Json, line: str
) -> None:
    """protects=every refusal of an argument is a `CommandError` with one
    line that begins `work:`, names the argument and says what is wrong
    with it, made before the database or Temporal is asked anything
    (criteria 1 and 11);
    fails_when=one of these options is taken, is refused with another
    line or with an exception that is no `CommandError`, or the command
    asks the database, which a test with no database mark cannot reach,
    or builds the worker's dealings with Temporal;
    no_claim=the options are handed in as argparse hands them; that the
    command hands them on so is held by the tests that call it.
    """
    assert refusal(**given) == line


@pytest.mark.usefixtures("no_temporal")
def test_a_text_too_long_for_its_number_is_refused_before_it_is_read_as_one() -> None:
    """protects=a number is refused by its text where the text is longer
    than the largest value's digits, so that no text is too long to be
    refused with the command's own line (criterion 1);
    fails_when=`--interval` or `--batch` with 4,301 digits, which Python
    refuses to read as a number with a `ValueError` of its own, ends
    otherwise than with the `CommandError` of that argument's one line;
    a text of digits with one digit more than the largest value has is
    taken; or a text with as many digits as the largest has, zeros before
    it among them, is not read;
    no_claim=the options are handed in as argparse hands them. The line
    holds the text as it came, however long.
    """
    long = "9" * 4_301
    assert refusal(company=A_COMPANY, interval=long) == (
        f"work: --interval: {long!r} is not a whole number from 1 to 3,600"
    )
    assert refusal(company=A_COMPANY, batch=long) == (
        f"work: --batch: {long!r} is not a whole number from 1 to 50"
    )
    assert refusal(company=A_COMPANY, interval="00015") == (
        "work: --interval: '00015' is not a whole number from 1 to 3,600"
    )
    assert refusal(company=A_COMPANY, batch="007") == (
        "work: --batch: '007' is not a whole number from 1 to 50"
    )
    read = asked_for(
        options(company=A_COMPANY, model="stand-in", interval="0015", batch="07")
    )
    assert (read.interval, read.batch) == (15, 7)


def test_an_amount_for_the_day_is_read_where_it_is_written_as_one(
    marker_key: str,
) -> None:
    """protects=`--max-usd-a-day` takes every amount a person would write
    for it: whole dollars and dollars with one or two decimals, up to
    seven digits before the point (criterion 5);
    fails_when=an amount of one to seven ASCII digits, with or without a
    point and one or two digits after it, and above zero, is refused, or
    is read as another number of millionths of a dollar;
    no_claim=the key is a marker's, which calls nothing; what is refused
    is the test of the arguments above.
    """
    for text, micro in (
        ("5", 5_000_000),
        ("0.01", 10_000),
        ("5.5", 5_500_000),
        ("12.50", 12_500_000),
        ("0000005", 5_000_000),
        ("9999999.99", 9_999_999_990_000),
    ):
        read = asked_for(options(company=A_COMPANY, max_usd_a_day=text))
        assert read.day_limit_micro == micro, text


@pytest.mark.usefixtures("no_temporal")
def test_a_real_model_needs_a_limit_for_the_day_its_own_setting_and_a_key(
    monkeypatch: pytest.MonkeyPatch, settings: Any
) -> None:
    """protects=work that starts by itself spends by itself only under a
    limit for the day, with a model its agent's own setting names, and
    says once as it starts that it has no key, so that no agent rests for
    it (criteria 5 and 7; worker rule 4);
    fails_when=without `--model stand-in` a worker that runs an agent that
    calls a model starts with no `--max-usd-a-day`, with a setting of an
    agent it runs at `stand-in`, or with no `ANTHROPIC_API_KEY`, or is
    refused with another line; a worker that runs the close agent alone
    is refused for any of the three; or a setting of an agent the worker
    does not run refuses it;
    no_claim=the key is the environment's, which the tests' fixture
    takes away; the settings are the test's.
    """
    assert refusal(company=A_COMPANY) == (
        "work: --max-usd-a-day: it is needed with a real model: the most the "
        "worker's calls may reserve in a day of UTC"
    )
    assert refusal(company=A_COMPANY, agents="close,owner_reply").startswith(
        "work: --max-usd-a-day: it is needed with a real model"
    )
    # No key: said once, as it starts.
    assert refusal(company=A_COMPANY, max_usd_a_day="5") == (
        "work: ANTHROPIC_API_KEY is not set"
    )
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    assert refusal(company=A_COMPANY, max_usd_a_day="5") == (
        "work: ANTHROPIC_API_KEY is not set"
    )
    # An agent's own model is the stand-in: asked before the key.
    settings.LENDER_AGENT_MODEL = "stand-in"
    assert refusal(company=A_COMPANY, max_usd_a_day="5") == (
        "work: lender's own model is the stand-in: say --model stand-in"
    )
    assert refusal(company=A_COMPANY, max_usd_a_day="5", agents="close,invoice") == (
        "work: ANTHROPIC_API_KEY is not set"
    )
    # The close agent calls no model: it needs none of the three.
    alone = asked_for(options(company=A_COMPANY, agents="close"))
    assert alone.agents == ("close",) and alone.day_limit_micro is None
    assert not alone.stand_in


def test_what_is_asked_for_is_what_the_arguments_say(
    marker_key: str, tmp_path: Path, settings: Any
) -> None:
    """protects=the worker runs what its arguments say and nothing they
    do not: the agents in the table's order, the interval and the batch
    with their defaults, and with the stand-in only the agents whose
    commands take it (criteria 1 and 11);
    fails_when=the defaults are not every agent, 15 seconds and a batch of
    1; `--agents` in another order or with spaces gives another order
    than the table's; `--once` leaves an interval; with the stand-in and
    `--company` the homeowner assistant, the architectural request agent, the
    Inspection agent and the Owner reply agent are not left out, each with its line, or with `--dir` the Inspection agent is;
    a real model leaves an agent out where the two agents' runners answer;
    an amount is not read in millionths
    of a dollar; or the line the worker starts with is another;
    no_claim=nothing is asked of a database or of Temporal here.
    """
    company = UUID(A_COMPANY)
    settings.ASSISTANT_STAND_IN = False
    settings.ARCHITECTURAL_STAND_IN = False
    real = asked_for(options(company=A_COMPANY, max_usd_a_day="12.50"))
    assert real == Asked(
        company_id=company,
        folder=None,
        interval=15,
        agents=AGENT_NAMES,
        left_out=(),
        batch=1,
        stand_in=False,
        day_limit_micro=12_500_000,
    )
    assert real.first_line() == (
        f"work: company {company}; agents homeowner_assistant, "
        "architectural_request, close, invoice, lender, report, inspection, "
        "owner_reply; model each agent's own; every 15 seconds"
    )

    stand_in = asked_for(options(company=A_COMPANY, model="stand-in", batch="50"))
    assert stand_in.agents == ("close", "invoice", "lender", "report")
    assert stand_in.left_out == (
        NO_ASSISTANT,
        NO_REQUESTS,
        NO_INSPECTION,
        NO_OWNER_REPLY,
    )
    assert (stand_in.batch, stand_in.stand_in, stand_in.day_limit_micro) == (
        50,
        True,
        None,
    )

    folder = a_world_folder(tmp_path / "world", company)
    with_folder = asked_for(
        options(
            dir=str(folder),
            model="stand-in",
            once=True,
            agents=" report , inspection,close ",
        )
    )
    assert with_folder.company_id == company and with_folder.folder == folder
    assert with_folder.agents == ("close", "report", "inspection")
    assert with_folder.left_out == () and with_folder.interval is None
    assert with_folder.first_line() == (
        f"work: company {company}; agents close, report, inspection; model "
        "stand-in; one pass"
    )
    longest = asked_for(options(company=A_COMPANY, model="stand-in", interval="3600"))
    assert longest.interval == 3_600
    assert longest.first_line().endswith("; every 3600 seconds")


@pytest.mark.usefixtures("no_temporal")
def test_a_folder_with_no_id_map_is_refused_with_the_line_the_seeds_give(
    tmp_path: Path,
) -> None:
    """protects=`--dir` names the folder of a loaded world, and a folder
    that is none does not pass in silence (the spec's "The command");
    fails_when=a folder that holds no `id-map.json`, or one that is not
    there, is taken, or is refused with another line than the seeds give
    for it;
    no_claim=the file is read and no database asked: a folder whose file
    names a company that is not there is the next test's.
    """
    empty = tmp_path / "empty"
    empty.mkdir()
    for folder in (empty, tmp_path / "nowhere"):
        assert refusal(dir=str(folder), model="stand-in") == (
            f"{folder} holds no id-map.json; run load_world first"
        )
        ran = manage("work", "--dir", str(folder), "--model", "stand-in")
        assert (ran.exit_code, ran.output) == (
            1,
            f"{folder} holds no id-map.json; run load_world first",
        )


@pytest.mark.usefixtures("no_temporal")
def test_a_folder_whose_id_map_cannot_be_read_is_refused_with_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a folder whose `id-map.json` is there and cannot be read
    is a refusal of `--dir` in one line, and no traceback (criterion 1);
    fails_when=a folder whose `id-map.json` is itself a folder, or one
    whose file this process may not open, ends the command otherwise than
    with the `CommandError` that begins `work: --dir:`, names the file and
    says by the error's class that it cannot be read;
    no_claim=the first is a folder the test makes; the second is stood in
    for by a reading of the test's own that raises what a file that may
    not be opened raises, since the tests' process may open every file.
    """
    folder = tmp_path / "world"
    (folder / "id-map.json").mkdir(parents=True)
    line = f"work: --dir: {folder}/id-map.json cannot be read (IsADirectoryError)"
    assert refusal(dir=str(folder), model="stand-in") == line
    ran = manage("work", "--dir", str(folder), "--model", "stand-in", "--once")
    assert (ran.exit_code, ran.output) == (1, line)

    def may_not_open(world_dir: Path) -> None:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(command, "company_of", may_not_open)
    assert refusal(dir="/a/world", model="stand-in") == (
        "work: --dir: /a/world/id-map.json cannot be read (PermissionError)"
    )


# --- A hosted copy (criterion 9) ----------------------------------------------------


@pytest.mark.usefixtures("no_temporal")
@pytest.mark.parametrize(
    "arguments",
    [
        ("--company", A_COMPANY, "--once"),
        ("--company", A_COMPANY, "--model", "stand-in"),
        # Arguments that would be refused: none is looked at.
        ("--interval", "soon", "--batch", "0"),
        (),
    ],
)
def test_a_hosted_copy_runs_no_work_by_itself(
    settings: Any, arguments: tuple[str, ...]
) -> None:
    """protects=a hosted copy, which holds no key and whose release
    expects to be alone, runs no pass and reaches no Temporal server
    (criterion 9; worker rule 5; hosting rule 1);
    fails_when=with `SESSION_COOKIE_SECURE` set, which is how
    `wait_for_migrations` tells a hosted copy, the command goes on, looks
    at an argument first and refuses that one, asks the database, which a
    test with no database mark cannot reach, or builds the worker's
    dealings with Temporal;
    no_claim=the setting is set by the test; that HA_HTTPS=1 sets it is
    the settings' own test's, and the production image is asked by
    `scripts/check_prod.sh`.
    """
    settings.SESSION_COOKIE_SECURE = True
    ran: Ran = manage("work", *arguments)
    assert (ran.exit_code, ran.output) == (
        1,
        "work: a hosted copy runs no work by itself",
    )


def test_a_hosted_copy_and_the_app_import_nothing_of_temporalio() -> None:
    """protects=the production image holds a package it never imports:
    neither the app nor the command that refuses there brings in a module
    of `temporalio` (criterion 20; worker rule 5);
    fails_when=an interpreter of its own that imports `homeagent.urls`
    and `homeagent.wsgi` holds a module of `temporalio`; or one that runs
    `manage.py work` under HA_HTTPS=1, with a database host and a
    Temporal address that do not resolve, does not exit 1 with the line
    of the refusal, or holds such a module afterwards;
    no_claim=two child processes with an environment of the test's own,
    the second as `scripts/check_prod.sh` gives a host's settings; no
    database and no server is there to be reached. A child that has not
    ended after two minutes fails the test.
    """
    held = (
        "print(sorted(name for name in sys.modules "
        "if name.split('.')[0] == 'temporalio'))"
    )
    app = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, django; django.setup(); "
                f"import homeagent.urls, homeagent.wsgi; {held}"
            ),
        ],
        cwd=SERVER,
        env={**os.environ, "DJANGO_SETTINGS_MODULE": "homeagent.settings"},
        capture_output=True,
        text=True,
        check=True,
        timeout=CHILD_LIMIT,
    )
    assert app.stdout == "[]\n", app.stdout

    hosted = {
        "PATH": os.environ["PATH"],
        "DJANGO_SETTINGS_MODULE": "homeagent.settings",
        "HA_HTTPS": "1",
        "HA_SECRET_KEY": "a-hosted-copy's-own-secret-for-this-test-alone",
        "HA_DB_APP_PASSWORD": "a-hosted-copy's-own-password",
        "HA_DB_HOST": "no-database.invalid",
        "HA_PUBLIC_HOSTS": "demo.example.com",
        "HA_PUBLIC_ORIGINS": "https://demo.example.com",
        "HA_TEMPORAL_ADDRESS": "no-temporal.invalid:7233",
    }
    script = (
        "import sys\n"
        "from django.core.management import execute_from_command_line\n"
        "try:\n"
        "    execute_from_command_line(\n"
        f"        ['manage.py', 'work', '--company', '{A_COMPANY}', '--once'])\n"
        "except SystemExit as ended:\n"
        "    print(ended.code)\n"
        f"{held}\n"
    )
    refused = subprocess.run(
        [sys.executable, "-c", script],
        cwd=SERVER,
        env=hosted,
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_LIMIT,
    )
    assert refused.returncode == 0, refused.stderr
    assert refused.stdout == "1\n[]\n", refused.stdout
    assert refused.stderr.strip().endswith(
        "CommandError: work: a hosted copy runs no work by itself"
    )


# --- The company's row (criteria 1 and 14) ------------------------------------------


def asked(company_id: UUID, interval: int | None = 15) -> Asked:
    """What a worker of the four agents the stand-in runs was asked
    for."""
    return Asked(
        company_id=company_id,
        folder=None,
        interval=interval,
        agents=("close", "invoice", "lender", "report"),
        left_out=(),
        batch=1,
        stand_in=True,
        day_limit_micro=None,
    )


def found(
    is_there: Callable[[UUID], bool],
    interval: int | None = 15,
    stop_at_wait: int | None = None,
) -> tuple[bool, list[str], list[float]]:
    """Read the company's row with a reading of the test's own: whether
    it was found, what was said, and the waits."""
    said: list[str] = []
    waits: list[float] = []

    async def scene() -> bool:
        stop = asyncio.Event()

        async def wait(seconds: float) -> None:
            waits.append(seconds)
            if stop_at_wait == len(waits):
                stop.set()
                await asyncio.Event().wait()

        return await company_found(
            asked(uuid4(), interval), said.append, stop, wait, is_there
        )

    return asyncio.run(scene()), said, waits


def test_a_database_that_gives_no_answer_is_asked_again_and_said_once() -> None:
    """protects=a worker that is started before its database waits for
    it, says so once, and takes no other error for a database that is
    away (criterion 14);
    fails_when=the company's row is not asked again after `--interval`
    seconds while the reading raises `OperationalError` or
    `InterfaceError`, `work: the database gives no answer` is printed
    more than once or not at all, the row is read again once it was
    found, with `--once` no answer is not a refusal, another database
    error is waited out and not refused with its class and `run make up`,
    or a worker that is told to stop while it waits goes on waiting;
    no_claim=the reading is the test's own, which raises what Django
    raises, and the wait is the test's, which waits for nothing.
    """
    answers: list[Any] = [OperationalError("away"), InterfaceError("closed"), True]
    asked_times: list[UUID] = []

    def is_there(company_id: UUID) -> bool:
        asked_times.append(company_id)
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return bool(answer)

    assert found(is_there, interval=7) == (
        True,
        ["work: the database gives no answer"],
        [7, 7],
    )
    assert len(asked_times) == 3 and answers == []

    # With `--once`, no answer is a refusal.
    def away(company_id: UUID) -> bool:
        raise OperationalError("away")

    with pytest.raises(CommandError) as refused:
        found(away, interval=None)
    assert str(refused.value) == "work: the database gives no answer: run make up"

    # Any other database error is a refusal, a database that was never
    # migrated among them.
    def never_migrated(company_id: UUID) -> bool:
        raise ProgrammingError('relation "company" does not exist')

    for interval in (15, None):
        with pytest.raises(CommandError) as refused:
            found(never_migrated, interval=interval)
        assert str(refused.value) == (
            "work: the database could not be read (ProgrammingError): run make up"
        )

    # Told to stop while it waits: it is not found, and nothing is asked
    # again.
    assert found(away, stop_at_wait=2) == (
        False,
        ["work: the database gives no answer"],
        [15, 15],
    )


@pytest.mark.django_db
def test_the_companys_row_is_read_inside_its_fence(world: World) -> None:
    """protects=the worker finds its company by that company's own row,
    and sets the company's fence itself before it asks: the thread of
    its own that the worker reads in starts a transaction fenced to no
    company, in which no company's row is seen (the spec's "The
    command");
    fails_when=in a transaction that is fenced to no company, or to
    another one, where the tests' company's row is not seen, the reading
    does not find that company, as it would not where `company_is_there`
    did not set the company first; or it finds a company that is not
    there;
    no_claim=the reading is asked in the test's own thread and
    transaction, which the test fences to none and to another company
    before each asking, and to its own again at its end; the command
    asks it in a thread of its own, whose connection it closes, which
    the test of the command on a server shows.
    """
    here = world.company.id
    for fenced_to in (None, uuid4()):
        set_company(fenced_to)
        # The fence holds: without the company set, its row is not seen.
        assert not Company.objects.filter(pk=here).exists(), fenced_to
        assert command.company_is_there(here) is True, fenced_to
    set_company(None)
    assert command.company_is_there(uuid4()) is False
    assert command.company_is_there(here) is True
    set_company(here)


def test_a_company_that_is_not_there_is_refused_and_one_that_is_starts_the_worker(
    companies: Companies, kept: list[Kept], tmp_path: Path
) -> None:
    """protects=a worker is started only for a company the database
    holds, by `--company` and by the folder of a world alike, reads that
    company's row once, says what it runs, and hands the worker's
    dealings with Temporal what it was asked for and nothing else
    (criteria 1, 11 and 14);
    fails_when=a company that is not there, or a folder whose file names
    one a reset has taken away, passes or is refused with another line
    than `work: no company <id> in this database`; the worker's dealings
    with Temporal are built for it; a company that is there is not
    found; the lines of what is not run are not printed once, before the
    line the worker starts with; the worker is not handed the address of
    the setting, the interval, the company, the agents, the batch and the
    folder; or the row is read more than once at a start;
    no_claim=the worker's dealings with Temporal are a class of the
    test's that keeps what it is handed, and the reading of the company
    is the test's too, since the command reads in a thread of its own;
    the real reading is the test's above.
    """
    gone = uuid4()
    ran = manage("work", "--company", str(gone), "--model", "stand-in")
    assert (ran.exit_code, ran.output) == (
        1,
        f"work: no company {gone} in this database",
    )
    folder = a_world_folder(tmp_path / "reset", gone)
    ran = manage("work", "--dir", str(folder), "--model", "stand-in", "--once")
    assert (ran.exit_code, ran.output) == (
        1,
        f"work: no company {gone} in this database",
    )
    assert kept == [] and companies.asked == [gone, gone]

    company = uuid4()
    companies.there.add(company)
    ran = manage(
        "work", "--company", str(company), "--model", "stand-in", "--batch", "3"
    )
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        NO_ASSISTANT,
        NO_REQUESTS,
        NO_INSPECTION,
        NO_OWNER_REPLY,
        (
            f"work: company {company}; agents close, invoice, lender, report; "
            "model stand-in; every 15 seconds"
        ),
    ]
    (built,) = kept
    assert built.ran
    assert set(built.handed) == {
        "work",
        "address",
        "interval",
        "stop",
        "wait",
        "follower",
    }
    assert built.handed["address"] == "temporal:7233"
    assert built.handed["interval"] == 15
    handed: Work = built.handed["work"]
    assert (handed.company_id, handed.agents, handed.batch) == (
        company,
        ("close", "invoice", "lender", "report"),
        3,
    )
    assert handed.stand_in and handed.folder is None
    assert handed.day_limit_micro is None

    # By the folder of a world, with one pass: the folder is handed on.
    kept.clear()
    folder = a_world_folder(tmp_path / "world", company)
    ran = manage("work", "--dir", str(folder), "--model", "stand-in", "--once")
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        NO_ASSISTANT,
        NO_REQUESTS,
        NO_OWNER_REPLY,
        (
            f"work: company {company}; agents close, invoice, lender, report, "
            "inspection; model stand-in; one pass"
        ),
    ]
    (built,) = kept
    assert built.handed["interval"] is None
    assert built.handed["work"].folder == folder
    # The row was read once at each start.
    assert companies.asked == [gone, gone, company, company]

    # And once where the reading is handed in.
    reads: list[UUID] = []

    def is_there(company_id: UUID) -> bool:
        reads.append(company_id)
        return True

    lines: list[str] = []
    asyncio.run(
        carry_out(asked(company), lines.append, asyncio.Event(), is_there=is_there)
    )
    assert reads == [company] and len(kept) == 2
    assert lines == [asked(company).first_line()]


def test_with_a_real_model_the_owner_reply_agent_is_run_with_the_days_limit(
    companies: Companies, kept: list[Kept], marker_key: str, settings: Any
) -> None:
    """protects=with a real model the worker runs all seven agents, the
    Owner reply agent among them, each under what is left of the day
    (criterion 11; worker rule 4);
    fails_when=with `--max-usd-a-day` and a key the Owner reply agent or
    the Inspection agent is left out, the worker says that one is not
    run, the limit is not handed on, the folder of `--dir` is handed to a
    command with a real model, or the step of the Owner reply agent does
    not call `draft_owner_replies` with `--max-usd` at what is left;
    no_claim=the worker's dealings with Temporal are a class of the
    test's; the command the step calls is a recorder's, and no model is
    called.
    """
    settings.TEMPORAL_ADDRESS = "a-server-of-its-own:7233"
    settings.ASSISTANT_STAND_IN = False
    settings.ARCHITECTURAL_STAND_IN = False
    company = uuid4()
    companies.there.add(company)
    ran = manage(
        "work", "--company", str(company), "--max-usd-a-day", "5", "--interval", "60"
    )
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        (
            f"work: company {company}; agents homeowner_assistant, "
            "architectural_request, close, invoice, lender, report, inspection, "
            "owner_reply; model each agent's own; every 60 seconds"
        )
    ]
    (built,) = kept
    assert built.handed["address"] == "a-server-of-its-own:7233"
    handed: Work = built.handed["work"]
    assert handed.agents == AGENT_NAMES and not handed.stand_in
    assert handed.day_limit_micro == 5_000_000

    calls: list[tuple[str, Json]] = []

    def recorded(name: str, **handed_on: Any) -> None:
        handed_on.pop("stdout")
        handed_on.pop("stderr")
        calls.append((name, handed_on))

    handed.call = recorded
    handed.close_connections = lambda: None
    assert call_agent(handed, "owner_reply") == "returned"
    assert call_agent(handed, "inspection") == "returned"
    assert calls == [
        ("draft_owner_replies", {"company": company, "limit": 1, "max_usd": "5.00"}),
        ("read_inspection_photographs", {"company": company, "max_usd": "5.00"}),
    ]


def test_two_agents_are_left_out_while_the_stand_in_answers_in_the_request(
    companies: Companies, kept: list[Kept], marker_key: str, settings: Any
) -> None:
    """protects="Which way it runs" of
    docs/specs/m4-3-homeowner-assistant.md, and the same for the requests to
    change a home: with a real model and HA_ASSISTANT_STAND_IN on, the worker
    leaves the homeowner assistant out, and with HA_ARCHITECTURAL_STAND_IN on
    the architectural request agent, says each once and runs the others, so
    that no owner who was told that the staff have their question is answered
    by a runner, and no request the stand-in read is read again;
    fails_when=one of the two is among the agents the worker runs, a line is
    missing, said twice or another, another agent is left out, or the model of
    one of them stands in the way of a worker that does not run it;
    no_claim=the worker's dealings with Temporal are a class of the test's.
    """
    settings.ASSISTANT_STAND_IN = True
    settings.HOMEOWNER_ASSISTANT_MODEL = "stand-in"
    settings.ARCHITECTURAL_STAND_IN = True
    settings.ARCHITECTURAL_AGENT_MODEL = "stand-in"
    company = uuid4()
    companies.there.add(company)
    ran = manage("work", "--company", str(company), "--max-usd-a-day", "5")
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        ANSWERED_IN_THE_REQUEST,
        READ_IN_THE_REQUEST,
        (
            f"work: company {company}; agents close, invoice, lender, report, "
            "inspection, owner_reply; model each agent's own; every 15 seconds"
        ),
    ]
    (built,) = kept
    assert built.handed["work"].agents == AGENT_NAMES[2:]
    # The stand-in's own worker says the other lines and not these.
    stand_in = asked_for(options(company=A_COMPANY, model="stand-in"))
    assert ANSWERED_IN_THE_REQUEST not in stand_in.left_out
    assert READ_IN_THE_REQUEST not in stand_in.left_out
    # One setting off is the other's agent left out alone.
    settings.ASSISTANT_STAND_IN = False
    settings.HOMEOWNER_ASSISTANT_MODEL = "claude-opus-5-5"
    one = asked_for(options(company=A_COMPANY, max_usd_a_day="5"))
    assert one.left_out == (READ_IN_THE_REQUEST,)


def test_the_command_takes_every_value_as_text() -> None:
    """protects=each refusal is the command's own, with its line: argparse
    refuses no value, since it is handed none to check (the spec's "The
    command");
    fails_when=an argument of the command has a type, a list of choices
    or a default of its own, is required, or the command gains or loses
    an argument;
    no_claim=the parser is read as it is built; argparse still refuses an
    argument the command does not have.
    """
    parser = command.Command().create_parser("manage.py", "work")
    own = {
        action.dest: action
        for action in parser._actions
        if action.dest
        in {
            "company",
            "dir",
            "once",
            "interval",
            "agents",
            "batch",
            "model",
            "max_usd_a_day",
        }
    }
    assert len(own) == 8
    for name, action in own.items():
        assert action.type is None and action.choices is None, name
        assert not action.required, name
        assert action.default is (False if name == "once" else None), name
    with pytest.raises(CommandError):
        call_command("work", "--no-such-argument")


# --- A worker that follows (docs/specs/s3-a-violation-followed.md) ------------------

LOOK_EVERY_NOT_WITH_ONCE = (
    "work: --look-every: it is not taken with --once, which follows no violation"
)


@pytest.mark.usefixtures("no_temporal")
def test_look_every_is_a_whole_number_of_seconds_and_is_not_taken_with_once() -> None:
    """protects=`--look-every`, for a demonstration and for the gate, is
    a whole number of seconds from 1 to 86,400, checked by the command
    itself, and a worker that makes one pass, which follows no
    violation, refuses it (S3's criterion 13; the spec's "The worker");
    fails_when=a value that is no whole number from 1 to 86,400, written
    in ASCII digits and no more of them than five, is taken, or is
    refused with another line than the one that begins
    `work: --look-every:`; the argument is taken with `--once`; a good
    value is not what the command asks for; the argument left out is
    anything but none; or the options as they were before the argument
    existed, which hold no such name, are refused;
    no_claim=`asked_for` alone, and the command's exit for two of the
    refusals; nothing is asked of the database or of Temporal.
    """
    for text in ("0", "86401", "-1", "1.5", "soon", "", " 5", "+5", "5" * 4_301):
        assert refusal(company=A_COMPANY, look_every=text) == (
            f"work: --look-every: {text!r} is not a whole number from 1 to 86,400"
        )
    assert (
        refusal(company=A_COMPANY, once=True, look_every="5")
        == LOOK_EVERY_NOT_WITH_ONCE
    )
    # With `--once` it is refused whatever it holds.
    assert (
        refusal(company=A_COMPANY, once=True, look_every="soon")
        == LOOK_EVERY_NOT_WITH_ONCE
    )
    ran = manage("work", "--company", A_COMPANY, "--once", "--look-every", "5")
    assert (ran.exit_code, ran.output) == (1, LOOK_EVERY_NOT_WITH_ONCE)
    ran = manage("work", "--company", A_COMPANY, "--look-every", "0")
    assert (ran.exit_code, ran.output) == (
        1,
        "work: --look-every: '0' is not a whole number from 1 to 86,400",
    )

    for text, seconds in (("1", 1), ("5", 5), ("86400", 86_400)):
        asked = asked_for(options(company=A_COMPANY, model="stand-in", look_every=text))
        assert asked.look_every == seconds
        # The line the worker starts with is not changed by it.
        assert asked.first_line() == (
            f"work: company {A_COMPANY}; agents close, invoice, lender, report; "
            "model stand-in; every 15 seconds"
        )
    assert asked_for(options(company=A_COMPANY, model="stand-in")).look_every is None
    assert (
        asked_for(
            options(company=A_COMPANY, model="stand-in", look_every=None)
        ).look_every
        is None
    )
    # The options as S2's callers hand them hold no such name.
    assert "look_every" not in options()
    # And `Asked` built without it, as before the piece, has none.
    assert (
        Asked(
            company_id=UUID(A_COMPANY),
            folder=None,
            interval=15,
            agents=("close",),
            left_out=(),
            batch=1,
            stand_in=True,
            day_limit_micro=None,
        ).look_every
        is None
    )


def test_a_worker_on_a_schedule_is_handed_a_follower_and_one_pass_is_handed_none(
    companies: Companies, kept: list[Kept]
) -> None:
    """protects=every worker that runs on a schedule follows its
    company's violations, whatever agents it runs, with the product's
    own functions, and a worker with `--once` follows none (S3's
    criterion 13; the spec's decision 3);
    fails_when=the command hands the worker's dealings with Temporal no
    follower where it has an interval, or one where it has none; the
    follower's worker is not the worker's own, its `--look-every` not
    the argument's, its rounds of starting not ten minutes apart, or its
    three functions and what builds its SDK worker are not
    `agents/follow.py`'s and the SDK's; or the line the worker starts
    with changed;
    no_claim=the worker's dealings with Temporal are a class of the
    test's that keeps what it is handed: no follower is begun here.
    """
    company = uuid4()
    companies.there.add(company)
    ran = manage(
        "work",
        "--company",
        str(company),
        "--model",
        "stand-in",
        "--agents",
        "invoice",
        "--look-every",
        "5",
    )
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        f"work: company {company}; agents invoice; model stand-in; every 15 seconds"
    ]
    (built,) = kept
    follower = built.handed["follower"]
    assert type(follower) is follow_temporal.Follower
    assert follower.work is built.handed["work"]
    assert follower.look_every == 5
    assert follower.every == follow_temporal.ROUND_EVERY == 600
    assert follower.to_follow is follow.to_follow
    assert follower.look is follow.look
    assert follower.propose is follow.propose_notice
    assert follower.new_worker is Worker
    assert follower.task_queue == f"work-{company}-violations"

    # Without the argument a look is made once a day.
    kept.clear()
    ran = manage("work", "--company", str(company), "--model", "stand-in")
    assert ran.exit_code == 0, ran.output
    (built,) = kept
    assert type(built.handed["follower"]) is follow_temporal.Follower
    assert built.handed["follower"].look_every is None

    # One pass: no follower at all.
    kept.clear()
    ran = manage("work", "--company", str(company), "--model", "stand-in", "--once")
    assert ran.exit_code == 0, ran.output
    (built,) = kept
    assert built.handed["interval"] is None
    assert "follower" in built.handed and built.handed["follower"] is None


def test_the_command_takes_look_every_as_text() -> None:
    """protects=the refusal of `--look-every` is the command's own, with
    its line: argparse is handed nothing to check (the spec's "The
    worker");
    fails_when=the command has no argument `--look-every`, or it has a
    type, a list of choices or a default of its own, or is required;
    no_claim=the parser is read as it is built. S2's test of the eight
    arguments before it stands as it was.
    """
    parser = command.Command().create_parser("manage.py", "work")
    (action,) = [found for found in parser._actions if found.dest == "look_every"]
    assert action.option_strings == ["--look-every"]
    assert action.type is None and action.choices is None
    assert not action.required and action.default is None


def test_a_hosted_copy_and_the_app_import_nothing_of_a_violations_course() -> None:
    """protects=a hosted copy runs no workflow: neither the app nor the
    command that refuses there brings in the module that speaks to
    Temporal for a violation that is followed, or the workflow's file
    (S3's criterion 14; worker rule 5);
    fails_when=an interpreter of its own that imports `homeagent.urls`
    and `homeagent.wsgi` holds `agents.follow_temporal`,
    `agents.violation_course` or a module of `temporalio`; or one that
    runs `manage.py work --look-every 5` under HA_HTTPS=1, with a
    database host and a Temporal address that do not resolve, does not
    exit 1 with the line of the refusal, or holds one of them
    afterwards;
    no_claim=two child processes with an environment of the test's own,
    as S2's test of the same has them; no database and no server is
    there to be reached. A child that has not ended after two minutes
    fails the test.
    """
    held = (
        "print(sorted(name for name in sys.modules "
        "if name.split('.')[0] == 'temporalio' or name in "
        "('agents.follow_temporal', 'agents.violation_course', "
        "'agents.work_temporal', 'agents.work_pass')))"
    )
    app = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, django; django.setup(); "
                f"import homeagent.urls, homeagent.wsgi; {held}"
            ),
        ],
        cwd=SERVER,
        env={**os.environ, "DJANGO_SETTINGS_MODULE": "homeagent.settings"},
        capture_output=True,
        text=True,
        check=True,
        timeout=CHILD_LIMIT,
    )
    assert app.stdout == "[]\n", app.stdout

    hosted = {
        "PATH": os.environ["PATH"],
        "DJANGO_SETTINGS_MODULE": "homeagent.settings",
        "HA_HTTPS": "1",
        "HA_SECRET_KEY": "a-hosted-copy's-own-secret-for-this-test-alone",
        "HA_DB_APP_PASSWORD": "a-hosted-copy's-own-password",
        "HA_DB_HOST": "no-database.invalid",
        "HA_PUBLIC_HOSTS": "demo.example.com",
        "HA_PUBLIC_ORIGINS": "https://demo.example.com",
        "HA_TEMPORAL_ADDRESS": "no-temporal.invalid:7233",
    }
    script = (
        "import sys\n"
        "from django.core.management import execute_from_command_line\n"
        "try:\n"
        "    execute_from_command_line(\n"
        f"        ['manage.py', 'work', '--company', '{A_COMPANY}',\n"
        "         '--look-every', '5'])\n"
        "except SystemExit as ended:\n"
        "    print(ended.code)\n"
        f"{held}\n"
    )
    refused = subprocess.run(
        [sys.executable, "-c", script],
        cwd=SERVER,
        env=hosted,
        capture_output=True,
        text=True,
        check=False,
        timeout=CHILD_LIMIT,
    )
    assert refused.returncode == 0, refused.stderr
    assert refused.stdout == "1\n[]\n", refused.stdout
    assert refused.stderr.strip().endswith(
        "CommandError: work: a hosted copy runs no work by itself"
    )
