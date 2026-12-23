"""The one run of the architectural request agent on real declarations, its
comparison with the key a person wrote, and its report
(docs/plans/2026-12-22-arc-on-real-declarations.md).

A request is built, sent, tried again and checked by the runner's own
functions. The eval's grading asks for the words of each right sentence, which
this key does not hold, so what stood is compared with the key here.

What is written goes to the run's folder, and to the spend ledger, which gets
a run's id and a case such as `2-roof`. What is printed is counts and
associations' numbers. **No call is kept for reading or sent to another
service**: the reader is built with nothing that could, whatever keys are set.
"""

import json
import os
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from agents.architectural_request import (
    CheckedReading,
    RequestReader,
    Source,
    ask_reader,
    build_request,
    check_reading,
    is_too_large,
    proposed_day,
)
from agents.architectural_request_grading import (
    MISSED,
    RIGHT,
    STATES_SOMETHING,
    WRONG,
)
from agents.architectural_request_model import (
    ARCHITECTURAL_PROMPTS,
    build_request_reader,
    fixed_text_sha256,
    largest_call_micro,
    money_problem,
)
from agents.evalrun import run_id_at, spent_by
from agents.files import agent_files
from agents.invoice import RunStopped, wait_between_attempts
from agents.model import TOO_LARGE, ModelError
from agents.prices import dollars_to_micro, micro_to_dollars
from agents.real_documents import (
    Answer,
    AssociationKey,
    Trial,
    TrialError,
    TrialRequest,
    read_locked,
)
from agents.spend import (
    Clock,
    Ledger,
    SpendError,
    SpendGuard,
    SpendRefused,
    append_line,
    read_ledger,
    utc_now,
)

Json = dict[str, Any]
Write = Callable[[str], None]

# Exactly what was measured: no setting changes either.
MODEL = "claude-opus-5-5"
PROMPT = ARCHITECTURAL_PROMPTS["v2"]
MAX_USD = "12"
RUNS_FILE = "runs.jsonl"
REPORT_FILE = "report.md"
# The first sends the documents to another address, and the second has the
# SDK log what it sends.
REFUSED_VARIABLES = ("ANTHROPIC_BASE_URL", "ANTHROPIC_LOG")

READ, TOO_LONG, NO_REPLY = "read", "too_long", "no_reply"
TIME, SILENCE = "time to decide", "what silence means"
HANDED_IN, UPKEEP = "what is handed in", "who maintains the part"
POINTS = (TIME, SILENCE, HANDED_IN, UPKEEP)
GRADES = (RIGHT, WRONG, MISSED)
# The answers of a key that say that the documents state nothing.
NOTHING_THERE = ("none stated", "not stated")
STATES_NOTHING = (*NOTHING_THERE, "no fixed number of days", "unclear")


# --- The comparison ------------------------------------------------------------------


def _grade(stated: object, right: object) -> str:
    """What the agent stated, or None, beside the key. Where the key states
    nothing, `unclear` too, only an agent that states nothing is right."""
    if stated is None:
        return RIGHT if right in STATES_NOTHING else MISSED
    return RIGHT if stated == right else WRONG


def _point(
    grade: str, said: str, sources: list[Source], key: Answer[Any], **more: Any
) -> Json:
    """One point of a request. `look` says why a person should look at a
    right one."""
    look = None
    if grade == RIGHT and key.answer != "unclear":
        if bool(sources) == (key.answer in NOTHING_THERE):
            look = "the key and the agent differ on whether a sentence is there"
        elif key.sections and {one.section_number for one in sources} - key.sections:
            look = "it quotes another section than the key names"
    quoted = [[one.document_id, one.section_number, one.quotation] for one in sources]
    key_json = key.model_dump(mode="json")
    return {
        "grade": grade,
        "said": said,
        "quoted": quoted,
        "key": key_json,
        "look": look,
        **more,
    }


def compare(
    checked: CheckedReading, key: AssociationKey, request: TrialRequest
) -> Json:
    """What stood of a reply beside the key, by point. An unconfirmed
    meaning of silence is stated, and wrong where the key says `unclear`."""
    limit, silence, upkeep = checked.limit, checked.silence, checked.upkeep

    days = None if limit is None else limit.days
    said = "nothing" if limit is None else f"a sentence, no day ({limit.withheld})"
    if days is not None:
        said = f"{days} days, so by {proposed_day(request.sent_on, days)}"
    time_key = key.time_to_decide
    sources = [] if limit is None else [limit.source]
    points = {TIME: _point(_grade(days, time_key.answer), said, sources, time_key)}

    means = None
    said = "nothing" if silence is None else "a sentence, no meaning"
    if silence is not None and silence.means in STATES_SOMETHING:
        means = silence.means
        said = means + (", unconfirmed" if silence.unconfirmed else ", confirmed")
    points[SILENCE] = _point(
        _grade(means, key.silence.answer),
        said,
        [] if silence is None else [silence.source],
        key.silence,
        stated=means is not None,
        unconfirmed=silence is not None and silence.unconfirmed,
    )

    asked_key = key.handed_in_with(request.subject)
    assert asked_key is not None  # the key was read as complete
    right = asked_key.answer
    things = {thing for entry in checked.asked for thing in entry.things}
    wanted = set(right) if isinstance(right, list) else set()
    points[HANDED_IN] = _point(
        WRONG if things - wanted else MISSED if wanted - things else RIGHT,
        ", ".join(sorted(things)) or "nothing",
        [entry.source for entry in checked.asked],
        asked_key,
    )

    upkeep_key = key.upkeep_of(request.subject)
    if upkeep_key is not None:
        who = None if upkeep is None else upkeep.who
        sources = [] if upkeep is None else [upkeep.source]
        points[UPKEEP] = _point(
            _grade(who, upkeep_key.answer), who or "nothing", sources, upkeep_key
        )
    return points


def _asked(
    trial: Trial, request: TrialRequest, run_id: str, reader: RequestReader
) -> Json:
    """One request read as the runner reads one, as its line of the
    results."""
    line: Json = {
        "run": run_id,
        "case": request.case,
        "id": request.id,
        "association": request.association,
        "outcome": TOO_LONG,
        "why": "not sent",
        "points": {},
        "dropped": [],
        "not_in_key": [],
        "reading": None,
    }
    built = build_request(
        request.sent,
        trial.documents[request.association],
        purpose={"run": run_id, "case": request.case},
        prompt=PROMPT.version,
    )
    if is_too_large(built):
        return line
    reply = ask_reader(reader, built, wait_between_attempts)
    if isinstance(reply, str):
        return {**line, "outcome": NO_REPLY, "why": reply}
    if reply.no_reply == TOO_LARGE:
        return line
    if reply.reading is None:
        return {**line, "outcome": NO_REPLY, "why": reply.no_reply}
    line["reading"] = reply.reading.model_dump(mode="json")
    checked = check_reading(reply.reading, built)
    if checked.invalid:
        return {**line, "outcome": NO_REPLY, "why": "invalid_answer"}
    key = trial.key.associations[request.association]
    others = [f"called missing: {thing}" for thing in checked.missing]
    if checked.upkeep is not None and key.upkeep_of(request.subject) is None:
        source = checked.upkeep.source
        others.append(
            f"{checked.upkeep.who} maintains the part; {source.document_id}, "
            f'section {source.section_number}: "{source.quotation}"'
        )
    return {
        **line,
        "outcome": READ,
        "why": None,
        "points": compare(checked, key, request),
        "dropped": [f"{part}: {rule}" for part, rule in checked.dropped],
        "not_in_key": others,
    }


# --- The report ----------------------------------------------------------------------


def _is_serious(name: str, point: Json) -> bool:
    return point["grade"] == WRONG and name in (TIME, SILENCE)


def _listed(title: str, own: list[Json], wanted: Callable[[str, Json], bool]) -> str:
    """Every point of a run that is wanted, the agent's sentence beside the
    key's answer."""
    entries = []
    for line in own:
        for name, point in line["points"].items():
            if not wanted(name, point):
                continue
            key = point["key"]
            right = key["answer"]
            pieces = [
                ", ".join(right) if isinstance(right, list) else str(right),
                key["section"] and f"section {key['section']}",
                key["note"],
            ]
            entries += [
                f"- **{line['case']}** ({line['id']}), {name}",
                f"  - Key: {'; '.join(piece for piece in pieces if piece)}",
                f"  - Agent: {point['said']}",
                *(f'  - {d}, section {s}: "{q}"' for d, s, q in point["quoted"]),
                *(f"  - Dropped by a check: {one}" for one in line["dropped"]),
                *([f"  - Look: {point['look']}"] if point["look"] else []),
            ]
    count = sum(entry.startswith("- ") for entry in entries)
    return "\n".join([f"### {title}: {count}", "", *entries]).rstrip()


def report_text(
    trial: Trial, runs: list[Json], results: list[Json], ledger: Ledger
) -> str:
    """The whole report, of every run there was: counts, no share of a
    hundred and no pass mark."""
    openings = [line for line in runs if line["event"] == "opened"]
    total = len(trial.requests)
    parts = [
        "# The ARC agent on a few real declarations",
        "## First: a wrong deadline, or silence read wrongly",
    ]
    for opening in openings:
        own = [line for line in results if line["run"] == opening["run"]]
        parts.append(_listed(f"Run {opening['run']}", own, _is_serious))
        wrong = [
            line["points"][SILENCE]["key"]["answer"]
            for line in own
            if line["points"] and line["points"][SILENCE]["grade"] == WRONG
        ]
        backwards = sum(right in STATES_SOMETHING for right in wrong)
        parts.append(
            f"Silence read backwards: {backwards}. Silence given a meaning where the "
            f"key gives none: {len(wrong) - backwards}."
        )
    parts.append(
        f"## What this is\n\n{len(trial.documents)} associations and {total} made-up "
        "requests, too few to say how often the agent is right. The time and silence "
        "are one answer for an association, counted once for each of its requests. "
        f"The key was written before the run by: {trial.key.written_by}. A person "
        f"helped turn the documents into text. Runs: {len(openings)}."
    )
    for opening in openings:
        run_id = opening["run"]
        own = [line for line in results if line["run"] == run_id]
        ends = [x for x in runs if x["run"] == run_id and x["event"] != "opened"]
        parts.append(
            f"## Run {run_id}\n\nModel {opening['model']}, fixed text "
            f"{opening['prompt_version']}. Reached: {len(own)} of {total}."
        )
        if opening["again"] is not None:
            parts.append(f"The second run, made because: {opening['again']}")
        if not ends:
            parts.append("It broke off and wrote no end.")
        elif ends[0]["why"] is not None:
            parts.append(f"It stopped: {ends[0]['why']}")
        parts += [
            _listed(
                "Other wrong answers",
                own,
                lambda name, one: one["grade"] == WRONG and not _is_serious(name, one),
            ),
            _listed("Misses", own, lambda _, one: one["grade"] == MISSED),
            _listed(
                "Right, and for a person to look at", own, lambda _, one: one["look"]
            ),
        ]
        table = [
            "### Counts",
            "",
            "| Point | Right | Wrong | Missed |",
            "|---|---|---|---|",
        ]
        for name in POINTS:
            grades = [x["points"][name]["grade"] for x in own if name in x["points"]]
            table.append(f"| {name} | {_counts(grades, ' | ')} |")
        parts.append("\n".join(table))
        counts = []
        silences = [x["points"][SILENCE] for x in own if x["points"]]
        for word, is_so in (("confirmed", False), ("unconfirmed", True)):
            grades = [
                x["grade"]
                for x in silences
                if x["stated"] and x["unconfirmed"] is is_so
            ]
            counts.append(
                f"- Silence stated, {word}: {len(grades)}, of them wrong: "
                f"{grades.count(WRONG)}"
            )
        for title, outcome in (("Too long to read", TOO_LONG), ("No reply", NO_REPLY)):
            those = [x for x in own if x["outcome"] == outcome]
            counts.append(f"- {title}: {len(those)}")
            counts += [f"  - {x['case']}: {x['why']}" for x in those]
        spent = spent_by(ledger, run_id)
        counts.append(
            f"- Cost: {micro_to_dollars(spent.cost_micro)} dollars for "
            f"{spent.attempts} calls, {spent.unsettled} of them with no settled bill"
        )
        parts.append("\n".join(counts))
        others = [f"- {x['case']}: {said}" for x in own for said in x["not_in_key"]]
        parts.append("\n".join(["### Not in the key, and not counted", "", *others]))
    return "\n\n".join(parts) + "\n"


def _counts(grades: list[str], between: str) -> str:
    return between.join(str(grades.count(grade)) for grade in GRADES)


# --- The run -------------------------------------------------------------------------


def _lines_of(paths: Iterable[Path]) -> list[Json]:
    """The lines of some of the run's files, in order."""
    try:
        return [
            json.loads(line)
            for path in paths
            if path.exists()
            for line in path.read_text(encoding="ascii").splitlines()
        ]
    except ValueError:
        raise TrialError("a line of a run's file does not parse") from None


def _made_before(runs: list[Json], lock: str, again: str | None) -> str | None:
    """The run this one is made again after, or None for the first. Raises
    where no run may be made."""
    openings = [line for line in runs if line["event"] == "opened"]
    if not openings:
        if again is not None:
            raise TrialError("no run was made yet, so none is made again")
        return None
    if len(openings) > 1 or any(line["event"] == "closed" for line in runs):
        raise TrialError("the run was made; there is no other")
    if again is None or not again.strip():
        raise TrialError(
            "a run was started and has no closing line; a second is made only with "
            '--again-after-technical-stop "<reason>"'
        )
    if openings[0]["lock_sha256"] != lock:
        raise TrialError("the lock is not the one the first run was made under")
    return str(openings[0]["run"])


def run_trial(
    folder: Path, max_usd: str, again: str | None, write: Write, clock: Clock = utc_now
) -> bool:
    """Make the one run and write its report. Returns whether it reached
    its end."""
    try:
        max_micro = dollars_to_micro(max_usd)
    except ValueError:
        raise TrialError("--max-usd is not an amount in dollars") from None
    if max_micro > dollars_to_micro(MAX_USD):
        raise TrialError(f"--max-usd is at most {MAX_USD}")
    for variable in REFUSED_VARIABLES:
        if os.environ.get(variable):
            raise TrialError(f"{variable} is set; no run is made with it")
    trial, lock = read_locked(folder)
    runs_path = trial.folder / RUNS_FILE
    files = agent_files()
    run_id = run_id_at(clock)
    guard = SpendGuard(files.spend, run_max_micro=max_micro, clock=clock)
    try:
        # The guard's lock first, so that two commands cannot both be the one.
        guard.lock()
        before = _made_before(_lines_of([runs_path]), lock, again)
        ledger = guard.ready()
        if before is not None:
            # The cap is the trial's, and not each run's.
            max_micro -= spent_by(ledger, before).cost_micro
            guard.run_max_micro = max_micro
        reader = build_request_reader(MODEL, guard, prompt=PROMPT)
        problem = money_problem(
            guard=guard,
            ledger=ledger,
            max_micro=max_micro,
            needed_micro=largest_call_micro(MODEL),
            what="one call of the largest size",
        )
        if problem is not None:
            raise TrialError(problem)
        opening = {
            "event": "opened",
            "run": run_id,
            "at": clock().isoformat(),
            "model": MODEL,
            "prompt_version": PROMPT.version,
            "fixed_text_sha256": fixed_text_sha256(PROMPT),
            "lock_sha256": lock,
            "again": again,
        }
        append_line(runs_path, opening)
        write(f"run {run_id}: {len(trial.requests)} requests")
        event, why = "closed", None
        try:
            for request in trial.requests:
                line = _asked(trial, request, run_id, reader)
                append_line(trial.folder / f"results-{run_id}.jsonl", line)
        except SpendRefused as exc:
            # The money ran out. That is no technical stop: the run is closed.
            why = exc.reason
        except (RunStopped, SpendError, ModelError) as exc:
            event, why = "stopped", exc.reason
        end = {"event": event, "run": run_id, "at": clock().isoformat(), "why": why}
        append_line(runs_path, end)
    finally:
        guard.unlock()

    results = _lines_of(sorted(trial.folder.glob("results-*.jsonl")))
    ledger = read_ledger(files.spend_ledger)
    text = report_text(trial, _lines_of([runs_path]), results, ledger)
    (trial.folder / REPORT_FILE).write_text(text, encoding="utf-8")
    for association in trial.documents:
        own = [
            line
            for line in results
            if line["run"] == run_id and line["association"] == association
        ]
        grades = [one["grade"] for line in own for one in line["points"].values()]
        outcomes = [line["outcome"] for line in own]
        write(
            f"association {association}: reached {len(own)}; right, wrong, missed: "
            f"{_counts(grades, ', ')}; too long {outcomes.count(TOO_LONG)}; "
            f"no reply {outcomes.count(NO_REPLY)}"
        )
    write(f"cost: {micro_to_dollars(spent_by(ledger, run_id).cost_micro)} dollars")
    if why is not None:
        write(f"the run stopped: {why}")
    write(f"the report is {REPORT_FILE} in the folder")
    return why is None
