"""The one trial of the architectural request agent on real declarations: its
run, its comparison with a key written before it, and its report
(docs/plans/2026-12-22-arc-on-real-declarations.md).

A request is built, sent, tried again and checked by the runner's own
functions. The eval's grading asks for the words of each right sentence, which
this key does not hold, so what stood is compared with the key here.

**A run asks and stores, and does nothing else.** Each reply is on disk, in
`replies-<run>.jsonl`, before any code reads it. `make_report` then checks and
compares the stored replies and writes `results.jsonl` and `report.md` anew. It
makes no call, can be made again at any time, and changes nothing of a run.

A run is closed once every request has a reply. A call that fails, or money
that runs out, stops it, and one more run may then ask for what is left, and
for nothing that has a reply. Both share one cap. A reply that came and is no
answer is a result like another.

What is written goes to the run's folder, and to the spend ledger, which gets
a run's id and a case such as `2-roof`. What is printed is counts and
associations' numbers. **No call is kept for reading or sent to another
service**: the reader is built with nothing that could, whatever keys are set.
"""

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agents.architectural_request import (
    ArchitecturalModelRequest,
    CheckedReading,
    ReaderReply,
    RequestReading,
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
RESULTS_FILE = "results.jsonl"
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


def _built(
    trial: Trial, request: TrialRequest, run_id: str
) -> ArchitecturalModelRequest:
    return build_request(
        request.sent,
        trial.documents[request.association],
        purpose={"run": run_id, "case": request.case},
        prompt=PROMPT.version,
    )


def _result(trial: Trial, request: TrialRequest, stored: Json) -> Json:
    """What is made of one stored reply, checked as the runner checks one."""
    line: Json = {
        "run": stored["run"],
        "case": request.case,
        "id": request.id,
        "association": request.association,
        "outcome": NO_REPLY,
        "why": stored["no_reply"],
        "points": {},
        "dropped": [],
        "not_in_key": [],
    }
    if stored["no_reply"] == TOO_LARGE:
        return {**line, "outcome": TOO_LONG, "why": "not sent"}
    if stored["reading"] is None:
        return line
    built = _built(trial, request, stored["run"])
    checked = check_reading(RequestReading.model_validate(stored["reading"]), built)
    if checked.invalid:
        return {**line, "why": "invalid_answer"}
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


def _listed(
    title: str, results: list[Json], wanted: Callable[[str, Json], bool]
) -> str:
    """Every point that is wanted, the agent's sentence beside the key's
    answer."""
    entries = []
    for line in results:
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
    return "\n".join([f"{title}: {count}", "", *entries]).rstrip()


def _run_text(
    place: int, opening: Json, runs: list[Json], own: list[Json], ledger: Ledger
) -> str:
    """One run: how it ended, which requests it answered, and its cost."""
    run_id = opening["run"]
    end = next((x for x in runs if x["run"] == run_id and x["event"] != "opened"), None)
    spent = spent_by(ledger, run_id)
    stored = {line["case"] for line in own}
    lost = {
        attempt.purpose["case"]
        for attempt in ledger.of_run(run_id)
        if attempt.cost_micro is not None and attempt.purpose["case"] not in stored
    }
    again = opening["again"]
    ended = "It broke off and wrote no end." if end is None else "It reached its end."
    if end is not None and end["event"] == "stopped":
        ended = f"It stopped: {end['why']}"
    lines = [
        f"### Run {place}, {run_id}",
        "",
        f"- Model {opening['model']}, fixed text {opening['prompt_version']}",
        *([f"- It went on with the first run, because: {again}"] if again else []),
        f"- {ended}",
        f"- Requests it answered ({len(own)}): "
        + (", ".join(line["case"] for line in own) or "none"),
        (
            f"- Cost: {micro_to_dollars(spent.cost_micro)} dollars for "
            f"{spent.attempts} calls, {spent.unsettled} of them with no settled bill"
        ),
    ]
    if lost:
        lines.append(f"- Paid for, and the reply was never stored: {', '.join(lost)}")
    return "\n".join(lines)


def report_text(
    trial: Trial, runs: list[Json], results: list[Json], ledger: Ledger
) -> str:
    """The whole report, over both runs where there were two: counts, no
    share of a hundred and no pass mark."""
    total = len(trial.requests)
    silences = [line["points"][SILENCE] for line in results if line["points"]]
    wrong = [one for one in silences if one["grade"] == WRONG]
    backwards = sum(one["key"]["answer"] in STATES_SOMETHING for one in wrong)
    unconfirmed = [one for one in wrong if one["unconfirmed"]]
    unclear = sum(one["key"]["answer"] == "unclear" for one in unconfirmed)
    parts = [
        "# The ARC agent on a few real declarations",
        "## First",
        (
            "Wrong here means that the agent differs from the key, and the key can be "
            f"the one in error. It was written before the run by: {trial.key.written_by}."
        ),
        _listed("### A wrong deadline, or silence read wrongly", results, _is_serious),
        (
            f"Silence read backwards: {backwards}. Silence given a meaning where the key "
            f"gives none: {len(wrong) - backwards}. Of these {len(wrong)}, shown as "
            f"confirmed: {len(wrong) - len(unconfirmed)}, shown as unconfirmed: "
            f"{len(unconfirmed)}."
        ),
        (
            f"## What this is\n\n{len(trial.documents)} associations and {total} made-up "
            "requests, too few to say how often the agent is right. The time and silence "
            "are one answer for an association, counted once for each of its requests. "
            "The documents were turned into text outside the product, and an AI compared "
            f"that text with the scans. Answered: {len(results)} of {total}."
        ),
        "## Answers",
        _listed(
            "### Other wrong answers",
            results,
            lambda name, one: one["grade"] == WRONG and not _is_serious(name, one),
        ),
        _listed("### Misses", results, lambda _, one: one["grade"] == MISSED),
        _listed(
            "### Right, and for a person to look at",
            results,
            lambda _, one: one["look"],
        ),
    ]
    table = [
        "### Counts",
        "",
        "| Point | Right | Wrong | Missed |",
        "|---|---|---|---|",
    ]
    for name in POINTS:
        grades = [x["points"][name]["grade"] for x in results if name in x["points"]]
        table.append(f"| {name} | {_counts(grades, ' | ')} |")
    parts.append("\n".join(table))
    counts = []
    for word, is_so in (("confirmed", False), ("unconfirmed", True)):
        stated = [x for x in silences if x["stated"] and x["unconfirmed"] is is_so]
        bad = sum(x["grade"] == WRONG for x in stated)
        counts.append(f"- Silence stated, {word}: {len(stated)}, of them wrong: {bad}")
    counts.append(f"  - wrong, unconfirmed, and the key says unclear: {unclear}")
    for title, outcome in (("Too long to read", TOO_LONG), ("No reply", NO_REPLY)):
        those = [x for x in results if x["outcome"] == outcome]
        counts.append(f"- {title}: {len(those)}")
        counts += [f"  - {x['case']}: {x['why']}" for x in those]
    parts.append("\n".join(counts))
    others = [f"- {x['case']}: {said}" for x in results for said in x["not_in_key"]]
    parts.append("\n".join(["### Not in the key, and not counted", "", *others]))
    parts.append("## Runs")
    for place, opening in enumerate(_openings(runs), start=1):
        own = [line for line in results if line["run"] == opening["run"]]
        parts.append(_run_text(place, opening, runs, own, ledger))
    return "\n\n".join(parts) + "\n"


def _counts(grades: list[str], between: str) -> str:
    return between.join(str(grades.count(grade)) for grade in GRADES)


def make_report(folder: Path, write: Write) -> None:
    """Check and compare every stored reply, and write the results and the
    report anew. It makes no call and changes nothing of a run."""
    try:
        _make_report(folder, write)
    except TrialError:
        raise
    except Exception as exc:  # noqa: BLE001
        # An error's own message can hold a word of a document.
        name = type(exc).__name__
        raise TrialError(f"the report could not be made: {name}") from None


def _make_report(folder: Path, write: Write) -> None:
    trial, lock = read_locked(folder)
    runs = _runs(trial.folder)
    if not runs:
        raise TrialError("no run was made yet, so there is nothing to report")
    _same_lock(runs, lock)
    stored = {line["case"]: line for line in _replies(trial.folder, runs)}
    results = [
        _result(trial, request, stored[request.case])
        for request in trial.requests
        if request.case in stored
    ]
    path = agent_files().spend_ledger
    ledger = read_ledger(path) if path.exists() else Ledger()
    text = report_text(trial, runs, results, ledger)
    lines = "".join(json.dumps(line) + "\n" for line in results)
    (trial.folder / RESULTS_FILE).write_text(lines, encoding="ascii")
    (trial.folder / REPORT_FILE).write_text(text, encoding="utf-8")
    for association in trial.documents:
        own = [line for line in results if line["association"] == association]
        grades = [one["grade"] for line in own for one in line["points"].values()]
        outcomes = [line["outcome"] for line in own]
        write(
            f"association {association}: answered {len(own)}; right, wrong, missed: "
            f"{_counts(grades, ', ')}; too long {outcomes.count(TOO_LONG)}; "
            f"no reply {outcomes.count(NO_REPLY)}"
        )
    cost = sum(spent_by(ledger, one["run"]).cost_micro for one in _openings(runs))
    write(f"cost of the trial so far: {micro_to_dollars(cost)} dollars")
    write(f"the report is {REPORT_FILE} in the folder")


# --- The run -------------------------------------------------------------------------


def _runs(folder: Path) -> list[Json]:
    path = folder / RUNS_FILE
    try:
        lines = path.read_text(encoding="ascii").splitlines() if path.exists() else []
        return [json.loads(line) for line in lines]
    except ValueError:
        raise TrialError(f"a line of {RUNS_FILE} does not parse") from None


def _openings(runs: list[Json]) -> list[Json]:
    return [line for line in runs if line["event"] == "opened"]


def _replies_path(folder: Path, run_id: str) -> Path:
    return folder / f"replies-{run_id}.jsonl"


def _replies(folder: Path, runs: list[Json]) -> list[Json]:
    """Every stored reply. A last line that a crash cut short is none."""
    paths = [_replies_path(folder, opening["run"]) for opening in _openings(runs)]
    return [
        json.loads(line)
        for path in paths
        if path.exists()
        for line in path.read_text(encoding="ascii").split("\n")[:-1]
    ]


def _same_lock(runs: list[Json], lock: str) -> None:
    if any(opening["lock_sha256"] != lock for opening in _openings(runs)):
        raise TrialError("the lock is not the one the first run was made under")


def _check_turn(runs: list[Json], lock: str, again: str | None) -> None:
    """Raises where no run may be made now."""
    openings = _openings(runs)
    if not openings:
        if again is not None:
            raise TrialError("no run was made yet, so none is made again")
        return
    if len(openings) > 1 or any(line["event"] == "closed" for line in runs):
        raise TrialError("the run was made; there is no other")
    if again is None or not again.strip():
        raise TrialError(
            "a run was started and is not closed; a second goes on with it, only "
            'with --again-after-technical-stop "<reason>"'
        )
    _same_lock(runs, lock)


def run_trial(
    folder: Path, max_usd: str, again: str | None, write: Write, clock: Clock = utc_now
) -> bool:
    """Ask for every request that has no stored reply, and then make the
    report. Returns whether every request has a reply."""
    max_micro = dollars_to_micro(MAX_USD)
    try:
        named = dollars_to_micro(max_usd)
    except ValueError:
        named = None
    if named != max_micro:
        # A smaller one could stop the run early.
        raise TrialError(f"--max-usd is {MAX_USD}, for both runs together")
    for variable in REFUSED_VARIABLES:
        if os.environ.get(variable):
            raise TrialError(f"{variable} is set; no run is made with it")
    trial, lock = read_locked(folder)
    runs_path = trial.folder / RUNS_FILE
    run_id = run_id_at(clock)
    replies_path = _replies_path(trial.folder, run_id)
    guard = SpendGuard(agent_files().spend, run_max_micro=max_micro, clock=clock)
    try:
        # The guard's lock first, so that two commands cannot both be the one.
        guard.lock()
        runs = _runs(trial.folder)
        _check_turn(runs, lock, again)
        answered = {line["case"] for line in _replies(trial.folder, runs)}
        # Everything is built before the run is opened.
        asked = [
            (request.case, _built(trial, request, run_id))
            for request in trial.requests
            if request.case not in answered
        ]
        if not asked:
            raise TrialError("every request has a reply; make the report with --report")
        ledger = guard.ready()
        for opening in _openings(runs):
            max_micro -= spent_by(ledger, opening["run"]).cost_micro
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
        write(f"run {run_id}: {len(asked)} requests")
        event, why = "closed", None
        try:
            for case, request in asked:
                if is_too_large(request):
                    reply: ReaderReply | str = ReaderReply(None, TOO_LARGE)
                else:
                    reply = ask_reader(reader, request, wait_between_attempts)
                if isinstance(reply, str):
                    # The provider gave no reply at any attempt.
                    raise RunStopped(reply)
                # The reply is paid for: nothing stands between it and the disk.
                append_line(replies_path, _stored(run_id, case, reply))
        except (RunStopped, SpendError, ModelError) as exc:
            event, why = "stopped", exc.reason
        end = {"event": event, "run": run_id, "at": clock().isoformat(), "why": why}
        append_line(runs_path, end)
    finally:
        guard.unlock()
    if why is not None:
        write(f"the run stopped: {why}")
    try:
        make_report(trial.folder, write)
    except TrialError as exc:
        raise TrialError(
            f"{exc.reason}; the run is over and its replies are safe in the folder: "
            "make the report with --report"
        ) from None
    return why is None


def _stored(run_id: str, case: str, reply: ReaderReply) -> Json:
    """A reply as it is kept, before any check. `no_reply` says why there is
    no reading."""
    reading = reply.reading
    return {
        "run": run_id,
        "case": case,
        "no_reply": reply.no_reply,
        "reading": None if reading is None else reading.model_dump(mode="json"),
        "input_tokens": reply.input_tokens,
        "output_tokens": reply.output_tokens,
        "cache_read_tokens": reply.cache_read_tokens,
        "cache_write_tokens": reply.cache_write_tokens,
    }
