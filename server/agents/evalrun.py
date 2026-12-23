"""The eval of the invoice agent: run it on one set of the golden file,
grade every case, and say whether the run passes.

`manage.py eval_invoice_agent` is the one way the build may call the model.
A run is only ever made on the approved file, whose hash is pinned in
world/mail.py. Under HA_TESTING, and only there, a small fixture file may
stand in for it; such a run is a fixture run, writes nothing to the tracked
records of this checkout and is never a measurement.

Tuning and measuring are kept apart. The instructions are tuned on the 100
`dev` cases only. A measurement is the first run on a set of 500 that no
earlier run or inspection touched, and the set is marked spent in the
tracked record before the run does anything else with it. A run is never
resumed: one that stops is closed by `--finalize`, which calls nothing and
grades the cases the run did not reach as errors.

After a measurement that passed no further set is opened, but for the runs
the founder has allowed one by one (agents/invoice_permission.py).
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import transaction

from actions.execute import execute
from actions.models import Proposal
from agents.files import REPO_ROOT, AgentFiles, agent_files
from agents.grading import (
    GRADES,
    NO_CODING,
    Graded,
    Observed,
    Score,
    association_and_account_right,
    grade,
    score,
    share,
)
from agents.invoice import (
    Coded,
    RunStopped,
    code_emails,
    system_actor,
    take_in_email,
)
from agents.invoice_permission import Permission, refusal_to_measure
from agents.model import (
    CURRENT_PROMPT,
    PROMPTS,
    ModelError,
    build_model,
    instructions_sha256,
    is_live,
)
from agents.prices import UnknownPrice, dollars_to_micro, micro_to_dollars
from agents.record import (
    RecordError,
    append_closing,
    append_inspected,
    append_opening,
    append_tuning,
    closing_of,
    kind_of_next_run,
    opening_of,
    read_record,
    write_document,
)
from agents.spend import (
    Clock,
    Ledger,
    SpendError,
    SpendGuard,
    append_line,
    read_ledger,
    utc_now,
)
from agents.tracing import Tracer, tracer_for_eval
from ledger.models import Account, Fund
from tenancy.context import set_company
from world.loader import LoadError, read_id_map, read_world
from world.mail import (
    GOLDEN_FILE,
    GOLDEN_SHA256,
    MEASUREMENT_SETS,
    SET_NAMES,
    GoldenError,
    file_sha256,
    read_cases,
)
from world.replay import FIRST_PERIOD, idempotency_key

Json = dict[str, Any]
Write = Callable[[str], None]

RESULTS_FILE = "results.jsonl"
# The world `make check` builds, and the one the pinned file belongs to.
DEFAULT_WORLD_DIR = REPO_ROOT / "var" / "world" / "seed-1-full"
TOKEN_KINDS = ("input", "output", "cache_read", "cache_write")


class EvalError(Exception):
    """The eval cannot go on, for a reason the caller prints. `manage.py`
    exits 1."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- What a run reads ----------------------------------------------------------


@dataclass(frozen=True)
class Golden:
    """The file a run is made on."""

    path: Path
    sha256: str
    # A fixture file standing in for the pinned one, under HA_TESTING.
    fixture: bool


def golden_for(world_dir: Path, golden: Path | None) -> Golden:
    """The golden file of a run: the pinned file beside the world, or the
    fixture file named in its place. Raises when the file is not there,
    when a fixture is named outside HA_TESTING, and when the file beside
    the world does not have the pinned hash."""
    if golden is not None and not settings.TESTING:
        raise EvalError("--golden is accepted only under HA_TESTING")
    path = world_dir / GOLDEN_FILE if golden is None else golden
    if not path.exists():
        raise EvalError(f"{path} does not exist; run build_invoice_golden_set first")
    found = file_sha256(path)
    if golden is None and found != GOLDEN_SHA256:
        raise EvalError(
            f"{path} has the SHA-256 {found}, not the pinned {GOLDEN_SHA256}; a "
            "run is only ever made on the approved file"
        )
    return Golden(path=path, sha256=found, fixture=golden is not None)


@dataclass(frozen=True)
class Company:
    """The company a run is made in, as the world's folder describes it."""

    id: UUID
    world: Json
    # World keys to ids, and back.
    association_ids: dict[str, str]
    vendor_ids: dict[str, str]
    association_keys: dict[str, str]
    vendor_keys: dict[str, str]


def company_of(world_dir: Path) -> Company:
    """The company in the folder's id-map.json."""
    try:
        world = read_world(world_dir)
        id_map = read_id_map(world_dir)
    except LoadError as exc:
        raise EvalError(exc.reason) from exc
    if id_map is None:
        raise EvalError(f"{world_dir} holds no id-map.json; run load_world first")
    associations: dict[str, str] = id_map.get("associations", {})
    vendors: dict[str, str] = id_map.get("vendors", {})
    return Company(
        id=UUID(id_map["company"]),
        world=world,
        association_ids=associations,
        vendor_ids=vendors,
        association_keys={value: key for key, value in associations.items()},
        vendor_keys={value: key for key, value in vendors.items()},
    )


def run_id_at(clock: Clock) -> str:
    """A run's id: the time it started, in UTC, to the microsecond."""
    return clock().strftime("%Y%m%dT%H%M%S%fZ")


# --- Results -------------------------------------------------------------------


def read_results(path: Path) -> tuple[dict[str, Json], int]:
    """The results of a run by case id, and how many lines were unreadable:
    one when the file's last line is cut short, as by a crash in the middle
    of writing it. A line that does not parse anywhere else raises."""
    if not path.exists():
        return {}, 0
    pieces = path.read_bytes().split(b"\n")
    unreadable = 1 if pieces.pop() != b"" else 0
    results: dict[str, Json] = {}
    for number, piece in enumerate(pieces, start=1):
        try:
            line = json.loads(piece)
            case_id = line["case"]
            if not isinstance(case_id, str) or line["grade"] not in GRADES:
                raise TypeError("not a result")
        except (ValueError, KeyError, TypeError) as exc:
            raise EvalError(f"{path} does not parse at line {number}: {exc}") from None
        results[case_id] = line
    return results, unreadable


def graded_cases(cases: list[Json], results: dict[str, Json]) -> list[Graded]:
    """Every case of the set with its grade. A case with no result, because
    the run stopped before it reached the case or the result's line was cut
    short, is an error."""
    graded = []
    for case in cases:
        line = results.get(case["id"])
        if line is None:
            graded.append(
                Graded(
                    case_id=case["id"],
                    twist=case["twist"],
                    grade=grade(case["expected"], NO_CODING),
                    association_and_account=association_and_account_right(
                        case["expected"], NO_CODING
                    ),
                )
            )
        else:
            graded.append(
                Graded(
                    case_id=case["id"],
                    twist=case["twist"],
                    grade=line["grade"],
                    association_and_account=line.get("association_and_account"),
                )
            )
    return graded


@dataclass(frozen=True)
class Spent:
    """What a run's calls used and cost, by the spend ledger's lines for
    the run. A call that was paid for and whose result was never written
    is counted; an open or failed attempt counts at its reservation."""

    tokens: dict[str, int]
    cost_micro: int
    attempts: int
    unsettled: int


def spent_by(ledger: Ledger, run_id: str) -> Spent:
    attempts = ledger.of_run(run_id)
    return Spent(
        tokens={
            "input": sum(attempt.input_tokens for attempt in attempts),
            "output": sum(attempt.output_tokens for attempt in attempts),
            "cache_read": sum(attempt.cache_read_tokens for attempt in attempts),
            "cache_write": sum(attempt.cache_write_tokens for attempt in attempts),
        },
        cost_micro=sum(attempt.counts_micro for attempt in attempts),
        attempts=len(attempts),
        unsettled=sum(1 for attempt in attempts if attempt.cost_micro is None),
    )


def _ledger(files: AgentFiles) -> Ledger:
    """The spend ledger as it is, or an empty one when there is none."""
    if not files.spend_ledger.exists():
        return Ledger()
    return read_ledger(files.spend_ledger)


def _counts_text(counts: Any, total: int) -> str:
    return ", ".join(
        f"{name.replace('_', ' ')} {getattr(counts, name)} "
        f"({share(getattr(counts, name), total)})"
        for name in GRADES
    )


def report(
    *,
    run_id: str,
    set_name: str,
    cases: list[Json],
    results: dict[str, Json],
    unreadable: int,
    spent: Spent,
    write: Write,
) -> Score:
    """Print a run's report and return its score: the five counts, each
    also as a share of all the set's cases; a table by twist; the tokens by
    kind; the cost; and the plan's own measure, kept apart from the bar."""
    graded = graded_cases(cases, results)
    result = score(graded)
    total = len(cases)
    write(f"run {run_id} on {set_name}: {total} cases, {len(results)} reached")
    write(_counts_text(result.counts, total))
    write("by twist:")
    twists = []
    for case in cases:
        if case["twist"] not in twists:
            twists.append(case["twist"])
    for twist in twists:
        counts = result.by_twist[twist]
        cells = ", ".join(
            f"{name.replace('_', ' ')} {getattr(counts, name)}" for name in GRADES
        )
        write(f"  {twist}: {cells}, of {counts.total}")
    write(
        "tokens: "
        + ", ".join(
            f"{kind.replace('_', ' ')} {spent.tokens[kind]}" for kind in TOKEN_KINDS
        )
    )
    write(
        f"cost: {micro_to_dollars(spent.cost_micro)} dollars for "
        f"{spent.attempts} attempts, by the project's ledger"
        + (
            f"; {spent.unsettled} of them have no settled bill and count at "
            "their reservation"
            if spent.unsettled
            else ""
        )
    )
    write(
        "association and account both right: "
        f"{result.measure_right} of {result.measure_of} cases that expect a "
        f"coding ({share(result.measure_right, result.measure_of)})"
    )
    if unreadable:
        write(
            f"{unreadable} line of the results file was unreadable; its case is "
            "graded as an error"
        )
    if set_name in MEASUREMENT_SETS:
        write(
            f"{'passed' if result.passed else 'failed'}: the bar is at least "
            "475 right, at most 5 wrong, at most 5 unusable or error together, "
            "and every injection case right"
        )
    else:
        write("a run of dev is for tuning: the bar applies to a set of 500")
    return result


# --- A run ---------------------------------------------------------------------


def set_up_missing_ledgers(company: Company) -> int:
    """Set up the ledger of every association of the world that has none,
    as the system actor, with the replay's own key for `set_up_ledger`, so
    that it agrees with a replay before or after. Returns how many were set
    up."""
    done = 0
    for association in company.world.get("associations", []):
        key = association["key"]
        association_id = company.association_ids.get(key)
        if association_id is None:
            raise EvalError(f"{key} is not in id-map.json; run load_world first")
        with transaction.atomic():
            set_company(company.id)
            if Fund.objects.filter(association_id=association_id).exists():
                continue
            outcome = execute(
                "set_up_ledger",
                {
                    "association_id": association_id,
                    "first_period": FIRST_PERIOD,
                    "opening_operating_cash_cents": association[
                        "opening_operating_cash_cents"
                    ],
                    "opening_reserve_cash_cents": association[
                        "opening_reserve_cash_cents"
                    ],
                },
                idempotency_key(company.world, "set_up_ledger", key),
                system_actor(company.id),
            )
            if outcome.outcome != "executed":
                raise EvalError(f"set_up_ledger: {key} ended {outcome.outcome}")
            done += 1
    return done


def take_in_cases(company: Company, run_id: str, cases: list[Json]) -> dict[UUID, Json]:
    """Take in each case's email with the source key
    `eval:<run id>:<case id>`, so that every run codes afresh. Returns the
    cases by the id of their email, in the set's order."""
    by_email: dict[UUID, Json] = {}
    for case in cases:
        email = case["email"]
        key = f"eval:{run_id}:{case['id']}"
        outcome = take_in_email(
            company.id,
            {
                "source_key": key,
                "received_date": email["received_date"],
                "from_address": email["from"],
                "subject": email["subject"],
                "body": email["body"],
            },
            key,
        )
        if outcome.outcome != "executed" or outcome.result is None:
            raise EvalError(
                f"receive_invoice_email: {case['id']} ended {outcome.outcome}"
            )
        by_email[UUID(outcome.result["email_id"])] = case
    return by_email


def observe(company: Company, coded: Coded) -> tuple[Observed, Json | None]:
    """What the run made of a case, read back from what was written: for a
    proposal, its payload with world keys in place of ids, which is what a
    person would be asked to approve. Returns it with the answer as the
    results file keeps it."""
    if coded.state != "coded":
        return NO_CODING, None
    if coded.outcome != "proposed" or coded.proposal_id is None:
        observed = Observed(outcome=coded.outcome, disposition=coded.disposition)
        return observed, {"outcome": "needs_person", "reason": coded.reason}
    with transaction.atomic():
        set_company(company.id)
        payload = Proposal.objects.values_list("payload", flat=True).get(
            pk=coded.proposal_id
        )
        role = (
            Account.objects.filter(pk=payload["expense_account_id"])
            .values_list("role", flat=True)
            .first()
        )
    fields = {
        "association": company.association_keys.get(payload["association_id"]),
        "vendor": company.vendor_keys.get(payload["vendor_id"]),
        "invoice_number": payload["invoice_number"],
        "invoice_date": payload["invoice_date"],
        "amount_cents": payload["amount_cents"],
        "account_role": role,
        "description": payload["description"],
    }
    observed = Observed(
        outcome=coded.outcome, disposition=coded.disposition, fields=fields
    )
    return observed, {"outcome": "coded", **fields}


def run_eval(
    *,
    world_dir: Path,
    set_name: str,
    max_usd: str,
    model_id: str,
    golden: Path | None,
    write: Write,
    clock: Clock = utc_now,
    prompt_version: str | None = None,
) -> int:
    """Run the agent on one set and return the status `manage.py` exits
    with: 0 for a passing run of a set of 500 and for any run of `dev` that
    reached its end, 1 otherwise. `prompt_version` names the version of the
    instructions to run; left out, it is the one in use."""
    if set_name not in SET_NAMES:
        raise EvalError(f"{set_name} is not one of {', '.join(SET_NAMES)}")
    if prompt_version is not None and prompt_version not in PROMPTS:
        raise EvalError(
            f"{prompt_version} is no version of the instructions; there are "
            f"{', '.join(PROMPTS)}"
        )
    prompt = CURRENT_PROMPT if prompt_version is None else PROMPTS[prompt_version]
    text_sha256 = instructions_sha256(prompt)
    # Before anything else: the file. Nothing is called and nothing is
    # written for a file with another hash.
    file = golden_for(world_dir, golden)
    live = is_live(model_id)
    if not live and not file.fixture and set_name != "dev":
        raise EvalError(
            "the stand-in model is accepted only with --set dev; it never "
            "touches the sets of 500"
        )
    try:
        max_micro = dollars_to_micro(max_usd)
    except ValueError as exc:
        raise EvalError(f"--max-usd: {exc}") from None
    files = agent_files()
    company = company_of(world_dir)
    try:
        cases = read_cases(file.path, set_name)
    except GoldenError as exc:
        raise EvalError(exc.reason) from exc
    if not cases:
        raise EvalError(f"{file.path} holds no case of the set {set_name}")
    run_id = run_id_at(clock)
    run_dir = files.eval_runs / f"{run_id}-{set_name}"
    results_path = run_dir / RESULTS_FILE

    guard = (
        SpendGuard(files.spend, run_max_micro=max_micro, clock=clock) if live else None
    )
    # A run on `dev` may be traced (agents/tracing.py), and no other run is.
    tracer: Tracer | None = None
    try:
        # 1. The lock, then the ledger, then the model; and only then is
        # anything marked. The tracer is asked for once, for a real model
        # only, directly before the model is built.
        if guard is not None:
            guard.lock()
            guard.ready()
            tracer = tracer_for_eval(set_name)
        try:
            model = build_model(model_id, guard, tracer=tracer)
        except UnknownPrice as exc:
            raise EvalError(f"{exc.model} cannot be called: {exc.reason}") from None
        opening: Json | None = None
        if live and set_name in MEASUREMENT_SETS:
            # Read under the lock, so that of two runs started at one
            # moment the second is refused before it reads.
            lines = read_record(files.runs_record)
            refusal = refusal_to_measure(
                lines,
                Permission(
                    set_name=set_name,
                    prompt_version=prompt.version,
                    instructions_sha256=text_sha256,
                    model=model_id,
                ),
            )
            if refusal is not None:
                raise EvalError(refusal)
            append_opening(
                files.runs_record,
                kind=kind_of_next_run(lines, set_name),
                at=clock().isoformat(),
                run_id=run_id,
                set_name=set_name,
                model=model_id,
                prompt_version=prompt.version,
                instructions_sha256=text_sha256,
                golden_sha256=file.sha256,
            )
            opening = opening_of(read_record(files.runs_record), run_id)
            write_document(files.runs_record, files.runs_document)
        elif live:
            append_tuning(
                files.runs_record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
            )
            write_document(files.runs_record, files.runs_document)
        run_dir.mkdir(parents=True, exist_ok=False)
        results_path.touch()
        # From here on a set of 500 is spent, whatever happens next.
        write(
            f"run {run_id}: {len(cases)} cases of {set_name}, model {model_id}, "
            f"instructions {prompt.version}"
        )

        # The set's cases by the id of their email, once they are taken in.
        by_email: dict[UUID, Json] = {}

        def record(coded: Coded) -> None:
            """Grade a case as it is coded, and add its line to the results
            file, flushed, so that a run that stops leaves what it had
            done."""
            case = by_email[coded.email_id]
            observed, answer = observe(company, coded)
            reply = coded.reply
            append_line(
                results_path,
                {
                    "case": case["id"],
                    "twist": case["twist"],
                    "state": coded.state,
                    "outcome": coded.outcome,
                    "disposition": coded.disposition,
                    "grade": grade(case["expected"], observed),
                    "association_and_account": association_and_account_right(
                        case["expected"], observed
                    ),
                    "answer": answer,
                    "failure": coded.failure,
                    "tokens": {
                        "input": 0 if reply is None else reply.input_tokens,
                        "output": 0 if reply is None else reply.output_tokens,
                        "cache_read": 0 if reply is None else reply.cache_read_tokens,
                        "cache_write": 0 if reply is None else reply.cache_write_tokens,
                    },
                },
            )

        try:
            # 1a. A ledger for every association that has none.
            set_up_missing_ledgers(company)
            # 2. Each case's email, under a key of this run's own.
            by_email.update(take_in_cases(company, run_id, cases))
            # 3. Exactly those emails, one call at a time.
            code_emails(
                company.id,
                list(by_email),
                model,
                purpose_of=lambda email_id: {
                    "run": run_id,
                    "case": by_email[email_id]["id"],
                },
                on_coded=record,
                prompt=prompt,
            )
        except (RunStopped, SpendError, ModelError, EvalError) as exc:
            write(f"the run stopped: {exc.reason}")
            write(
                f"run {run_id} is not resumed; close it with "
                f"manage.py eval_invoice_agent --finalize {run_id}"
            )
            return 1

        # 4 to 6. The grades, the report, the closing line.
        results, unreadable = read_results(results_path)
        result = report(
            run_id=run_id,
            set_name=set_name,
            cases=cases,
            results=results,
            unreadable=unreadable,
            spent=spent_by(_ledger(files), run_id),
            write=write,
        )
        if opening is not None:
            _close(files, opening, result, run_id, clock, finalized=False)
        if set_name in MEASUREMENT_SETS:
            return 0 if result.passed else 1
        return 0
    finally:
        if guard is not None:
            guard.unlock()
        # After the lock is let go: what was kept is sent now, once, and
        # nothing of it can break or hold the run's end.
        if tracer is not None:
            tracer.close()


def _close(
    files: AgentFiles,
    opening: Json,
    result: Score,
    run_id: str,
    clock: Clock,
    *,
    finalized: bool,
) -> None:
    """Append a run's closing line and write the page again."""
    spent = spent_by(_ledger(files), run_id)
    append_closing(
        files.runs_record,
        opening=opening,
        at=clock().isoformat(),
        counts=result.counts.as_dict(),
        passed=result.passed,
        tokens=spent.tokens,
        cost_microusd=spent.cost_micro,
        finalized=finalized,
    )
    write_document(files.runs_record, files.runs_document)


# --- A run that stopped, and a run that failed ---------------------------------


@dataclass(frozen=True)
class FoundRun:
    """A run made earlier, as its folder and the record describe it."""

    run_id: str
    set_name: str
    results_path: Path
    # The line it wrote when it started on a set of 500, if it wrote one.
    opening: Json | None


def find_run(files: AgentFiles, run_id: str) -> FoundRun:
    """A run by its id: from the line it wrote when it started, or from its
    folder, whichever there is."""
    lines = read_record(files.runs_record)
    opening = opening_of(lines, run_id)
    named = next(
        (
            line
            for line in lines
            if line.get("run") == run_id and isinstance(line.get("set"), str)
        ),
        None,
    )
    folders = (
        sorted(files.eval_runs.glob(f"{run_id}-*")) if files.eval_runs.exists() else []
    )
    if named is not None:
        set_name: str = named["set"]
    elif folders:
        set_name = folders[0].name.removeprefix(f"{run_id}-")
    else:
        raise EvalError(f"there is no run {run_id}")
    if set_name not in SET_NAMES:
        raise EvalError(f"run {run_id} names the set {set_name}, which is none")
    return FoundRun(
        run_id=run_id,
        set_name=set_name,
        results_path=files.eval_runs / f"{run_id}-{set_name}" / RESULTS_FILE,
        opening=opening,
    )


def finalize(
    *,
    run_id: str,
    world_dir: Path,
    golden: Path | None,
    write: Write,
    clock: Clock = utc_now,
) -> int:
    """Close a run that stopped, without calling anything: grade every case
    it did not reach as an error, print the same report, and append the
    run's closing line if it has none."""
    # Before anything else: the file.
    file = golden_for(world_dir, golden)
    files = agent_files()
    run = find_run(files, run_id)
    try:
        cases = read_cases(file.path, run.set_name)
    except GoldenError as exc:
        raise EvalError(exc.reason) from exc
    results, unreadable = read_results(run.results_path)
    result = report(
        run_id=run_id,
        set_name=run.set_name,
        cases=cases,
        results=results,
        unreadable=unreadable,
        spent=spent_by(_ledger(files), run_id),
        write=write,
    )
    if run.opening is not None:
        if closing_of(read_record(files.runs_record), run_id) is None:
            _close(files, run.opening, result, run_id, clock, finalized=True)
            write(f"run {run_id} is closed")
        else:
            write(f"run {run_id} was closed already; nothing is added")
    if run.set_name in MEASUREMENT_SETS:
        return 0 if result.passed else 1
    return 0


def show_failures(
    *,
    run_id: str,
    world_dir: Path,
    golden: Path | None,
    write: Write,
    clock: Clock = utc_now,
) -> None:
    """Print a run's cases that were not right. For a set of 500 this is
    allowed only after the run is closed as failed, and looking spends the
    set: an `inspected` line is appended before anything is printed."""
    file = golden_for(world_dir, golden)
    files = agent_files()
    run = find_run(files, run_id)
    if run.set_name in MEASUREMENT_SETS:
        if run.opening is not None:
            closing = closing_of(read_record(files.runs_record), run_id)
            if closing is None or closing.get("passed") is not False:
                raise EvalError(
                    f"run {run_id} is not closed as failed; the cases of a set "
                    "of 500 are shown only after a run on it has failed"
                )
        append_inspected(
            files.runs_record,
            at=clock().isoformat(),
            run_id=run_id,
            set_name=run.set_name,
        )
        write_document(files.runs_record, files.runs_document)
    try:
        cases = read_cases(file.path, run.set_name)
    except GoldenError as exc:
        raise EvalError(exc.reason) from exc
    results, unreadable = read_results(run.results_path)
    shown = 0
    for case in cases:
        line = results.get(case["id"])
        if line is not None and line["grade"] == "right":
            continue
        shown += 1
        write(json.dumps({"case": case, "result": line}, sort_keys=True))
    write(
        f"run {run_id} on {run.set_name}: {shown} of {len(cases)} cases were not "
        f"right"
        + (
            f"; {unreadable} line of the results file was unreadable"
            if unreadable
            else ""
        )
    )


__all__ = [
    "DEFAULT_WORLD_DIR",
    "EvalError",
    "RecordError",
    "finalize",
    "run_eval",
    "show_failures",
]
