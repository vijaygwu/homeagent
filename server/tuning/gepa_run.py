"""The one module of the tuning harness that imports DSPy and GEPA
(docs/specs/t2-a-tuning-harness.md, "The proposing" and "A run"): the
module GEPA runs, the metric, the engine, the proposer's wrapping, and
the one call of `compile`.

It knows no agent. It is handed a task: the starting text, the ids of the
train and the val cases, the text the proposer is given beside DSPy's
own, the run's stop and its account, and one function, `rollout(case_id,
text)`. What another agent adds later is a module like
`tuning/inspection.py` and a command.

**DSPy calls no model here.** A rollout is the task's own: the module
GEPA runs reads the candidate's text from its predictor's signature and
hands it to the task, which builds the agent's own request. DSPy's
adapters never write a request for the agent. The proposer's one request
goes to an engine of this module, which makes it with the project's own
model class, behind the spend guard. DSPy's cache and its retries are
off, and it opens no connection.

**What the two tools swallow.** DSPy catches every `Exception` a case
raises and scores the case as failed; GEPA catches whatever a proposal
raises, asks a second time, and drops the step. So every error the
harness's own code raises or catches sets the run's stop before it is
handed on, a stopper GEPA asks before each step says whether the stop is
set, and after the stop every rollout and every proposal raises at once
and sends nothing. The run's own account catches what no guard can see.

**What is written while it searches.** For the time of `compile` the
loggers `dspy` and `gepa` are set above CRITICAL: neither tool's logger
writes a proposed text, an error's text or a traceback. What the two
still write is their bars, which hold counts.
"""

import inspect
import json
import logging
import os
from types import TracebackType
from typing import Any, Literal, Self

os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "true"

import dspy
from dspy.lm15 import Message, Response, TextPart, Usage
from dspy.teleprompt.gepa.instruction_proposal import InstructionProposer
from gepa.utils import ScoreThresholdStopper

from agents.inspection import MAX_ATTEMPTS, RETRY_PAUSE_CAP, RETRY_PAUSES
from agents.invoice import RunStopped
from agents.model import ModelRetryable
from tuning.inspection import PASS_OF_THREE, NoText, Rolled, Task
from tuning.reflection import Proposed, Reflection

# Why a proposal gave no text, beside how a call says a reply ended and
# the problems of a candidate: its cleaned text is empty, or it is a text
# the run has met.
EMPTY = "empty"
MET_BEFORE = "met_before"
# How many proposals in a row may be no proposal, or empty, before the
# run stops: the proposer cannot answer.
NO_PROPOSAL_IN_A_ROW = 3
# The harness's own reasons for a stop of a proposal.
ANOTHER_SHAPE = "DSPy's proposer sent a request of another shape"
CANNOT_ANSWER = "the third proposal in a row gave no proposal"
# The loggers of the two tools.
LOGGERS = ("dspy", "gepa")
ABOVE_CRITICAL = logging.CRITICAL + 1


class Student(dspy.Module):
    """The module GEPA runs: one predictor, `read`, whose signature's
    instructions are the candidate's text, and the task, which every copy
    of the module shares. The predictor is never called: a rollout is the
    task's own."""

    def __init__(self, task: Task) -> None:
        super().__init__()
        self.task = task
        self.read = dspy.Predict(
            dspy.Signature("rules, day, picture -> reading").with_instructions(
                task.start_text
            )
        )

    def forward(self, case: str) -> Any:
        """Ask one case with the text of this copy's signature, and add
        what the optimizer is shown of it to the trace, where one is
        open. All of it stands inside the rollout's guard."""
        task = self.task
        with task.guarded():
            if task.stop.is_set:
                raise task.stop.stopped() from None
            text: str = self.read.signature.instructions
            task.account.begun(case, text)
            rolled = task.rollout(case, text)
            trace = dspy.settings.trace
            if trace is not None and dspy.settings.max_trace_size > 0:
                # As a predictor adds its own call to the trace.
                if len(trace) >= dspy.settings.max_trace_size:
                    trace.pop(0)
                trace.append(
                    (self.read, dict(rolled.inputs), dspy.Prediction(**rolled.outputs))
                )
            return dspy.Prediction(rolled=rolled)


def metric_of(task: Task) -> Any:
    """The metric of a run: it tells the run's account that a rollout's
    score was read, and returns the score and the feedback of the rollout
    the prediction holds, the same whatever predictor it is asked for.
    DSPy calls it with two arguments on the first pass and with three on
    every other, and GEPA with five."""

    def metric(
        gold: Any,
        pred: Any,
        trace: Any = None,
        pred_name: str | None = None,
        pred_trace: Any = None,
    ) -> Any:
        rolled: Rolled = pred.rolled
        task.account.read(rolled)
        return dspy.Prediction(score=rolled.score, feedback=rolled.feedback)

    return metric


def texts_of(request: Any) -> tuple[str, str] | None:
    """The system text and the user text of a request that is what DSPy's
    proposer sends: a system text, exactly one message, of the user, whose
    parts are all text, and no tool. None for anything else."""
    system = getattr(request, "system", None)
    messages = getattr(request, "messages", None)
    if not isinstance(system, str) or not isinstance(messages, tuple):
        return None
    if len(messages) != 1 or getattr(request, "tools", None) != ():
        return None
    (message,) = messages
    parts = getattr(message, "parts", None)
    if getattr(message, "role", None) != "user" or not isinstance(parts, tuple):
        return None
    if not parts or not all(isinstance(part, TextPart) for part in parts):
        return None
    return system, "".join(part.text for part in parts)


class ProposalEngine:
    """The engine of the one `dspy.BaseLM` a run builds: DSPy's proposer
    hands it one request, and it makes that request with the project's
    own model class.

    A text it hands DSPy has passed every test of a candidate, is the
    text a rollout will send, cleaned as DSPy will clean it, and is
    handed on once. A proposal that gives no text ends its step: the
    engine notes it with its reason, sets its mark and raises `NoText`.
    GEPA asks a second time for a proposal that failed, and one proposal
    is one call: the second asking is answered with the same `NoText`,
    and nothing is called."""

    def __init__(self, task: Task, model: Reflection) -> None:
        self.task = task
        self.model = model
        # Set where the engine itself raised `NoText` for the proposal in
        # hand; the proposer's wrapping clears it before each asking.
        self.mark = False
        # How many proposals the model was asked for.
        self.asked = 0
        # The request before this one, and why it gave no text, or None
        # where it gave one.
        self._before: tuple[str, str] | None = None
        self._gave_none: str | None = None
        # How many proposals in a row were no proposal, or empty.
        self._in_a_row = 0

    def complete(self, request: Any) -> Any:
        """Answer one request of DSPy's proposer."""
        task = self.task
        if task.stop.is_set:
            raise task.stop.stopped() from None
        with task.guarded():
            texts = texts_of(request)
            if texts is not None and texts == self._before and self._gave_none:
                # GEPA's second asking for a proposal that gave no text.
                self.mark = True
                raise NoText(self._gave_none) from None
            if texts is None:
                raise RunStopped(ANOTHER_SHAPE)
            system, user = texts
            proposed = self._proposed(system, user)
            text, reason = self._cleaned(proposed)
            self._before = texts
            self._gave_none = reason
            if reason is None and text is not None:
                self._in_a_row = 0
                task.account.gave(text)
                return self._response(text, proposed)
            task.account.gave_none(reason or EMPTY, text or None)
            if text is None or reason == EMPTY:
                self._in_a_row += 1
                if self._in_a_row >= NO_PROPOSAL_IN_A_ROW:
                    raise RunStopped(CANNOT_ANSWER)
            else:
                # The proposer answered, and the step alone is lost.
                self._in_a_row = 0
            self.mark = True
            raise NoText(reason or EMPTY) from None

    def _proposed(self, system: str, user: str) -> Proposed:
        """One proposal of the model. A rate limit or a server error is
        tried again as a photograph's call is, with its count and with
        the run's pause; after the last attempt the run stops. Whatever
        else the call raises is the guard's."""
        self.asked += 1
        purpose = {"run": self.task.run_id, "proposal": str(self.asked)}
        failure = ""
        for attempt in range(MAX_ATTEMPTS):
            try:
                return self.model.propose(system, user, purpose)
            except ModelRetryable as exc:
                failure = exc.reason
                if attempt + 1 < MAX_ATTEMPTS:
                    wait = max(RETRY_PAUSES[attempt], exc.retry_after or 0.0)
                    self.task.pause(min(wait, RETRY_PAUSE_CAP))
        raise RunStopped(f"a call failed after its last attempt: {failure}")

    def _cleaned(self, proposed: Proposed) -> tuple[str | None, str | None]:
        """A proposal's text, cleaned as DSPy will clean it, and why it
        gives no text, or None where it gives one: the reply is no
        proposal; its cleaned text is empty; it has a problem; or the run
        has met it. The white space at the text's two ends is taken off,
        and then `inspect.cleandoc` is applied, as a signature reads its
        instructions: what is tested, compared, noted and handed on is
        the text a rollout reads back."""
        if proposed.text is None:
            return None, proposed.no_text or "unparsed"
        text = inspect.cleandoc(proposed.text.strip())
        if text == "":
            return text, EMPTY
        problem = self.task.candidate_problem(text)
        if problem is not None:
            return text, problem
        if self.task.account.met(text):
            return text, MET_BEFORE
        return text, None

    def _response(self, text: str, proposed: Proposed) -> Any:
        """One response as DSPy reads it, as its own stand-in engine
        builds one: the JSON object the proposer asks for, with the
        call's token counts."""
        read = (
            proposed.input_tokens
            + proposed.cache_read_tokens
            + proposed.cache_write_tokens
        )
        return Response(
            id=None,
            model=self.model.model_id,
            message=Message.assistant(
                [TextPart(json.dumps({"new_instruction": text}))]
            ),
            finish_reason="stop",
            usage=Usage(
                input_tokens=read,
                output_tokens=proposed.output_tokens,
                total_tokens=read + proposed.output_tokens,
            ),
        )


def proposing_lm(engine: ProposalEngine, model_id: str) -> Any:
    """The one `dspy.BaseLM` a run builds, and nothing else builds one:
    DSPy's response cache is off and it makes a call once, so that no call
    is made that the ledger does not hold and none is answered from a
    file."""
    return dspy.BaseLM(model=model_id, cache=False, num_retries=0, engine=engine)


class Watched:
    """The block DSPy's own proposer is called in. Where it raises with
    the run's stop set, or with the engine's mark set, which only the
    engine's `NoText` of this very call can have done, the error is handed
    on as it is. Where it raises with neither, the error came from DSPy's
    own code around the engine: the run's stop is set with the error's
    class before it is handed on, since GEPA would drop the step and go
    on."""

    def __init__(self, task: Task, engine: ProposalEngine) -> None:
        self.task = task
        self.engine = engine

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        raised: BaseException | None,
        trace: TracebackType | None,
    ) -> Literal[False]:
        if (
            isinstance(raised, Exception)
            and not self.task.stop.is_set
            and not self.engine.mark
        ):
            self.task.stop.set(type(raised).__name__, raised)
        return False


class Proposer(InstructionProposer):
    """DSPy's own proposer with one method wrapped and nothing else
    changed, and with no `max_chars`, so that one proposal is one call."""

    def __init__(
        self, task: Task, engine: ProposalEngine, additional_instructions: str
    ) -> None:
        super().__init__(additional_instructions=additional_instructions)
        self.task = task
        self.engine = engine

    def __call__(
        self, candidate: Any, reflective_dataset: Any, components_to_update: Any
    ) -> Any:
        """Tell the run's account that a proposal was asked for; raise at
        once where the run's stop is set; clear the engine's mark; and
        call DSPy's own."""
        self.task.account.asked()
        if self.task.stop.is_set:
            raise self.task.stop.stopped() from None
        self.engine.mark = False
        with Watched(self.task, self.engine):
            return super().__call__(
                candidate=candidate,
                reflective_dataset=reflective_dataset,
                components_to_update=components_to_update,
            )


def optimize(
    task: Task, reflection_model: Reflection, budget: int
) -> list[tuple[str, float, int]]:
    """Search for a better text: build the engine around the model that
    proposes, the one `dspy.BaseLM` around the engine, the proposer, the
    module GEPA runs and GEPA, and call `compile` once. For the time of
    it the two tools' loggers are silent.

    What it hands back is plain: for each candidate GEPA holds, in GEPA's
    order, its text, the sum of its scores for the cases of the val set,
    and how many cases it has a score for. The run holds them to its own
    account."""
    levels = {name: logging.getLogger(name).level for name in LOGGERS}
    for name in LOGGERS:
        logging.getLogger(name).setLevel(ABOVE_CRITICAL)
    try:
        dspy.configure_cache(enable_disk_cache=False, enable_memory_cache=False)
        engine = ProposalEngine(task, reflection_model)
        lm = proposing_lm(engine, reflection_model.model_id)
        student = Student(task)
        train = [dspy.Example(case=case).with_inputs("case") for case in task.train]
        val = [dspy.Example(case=case).with_inputs("case") for case in task.val]

        def stopped(state: Any) -> bool:
            """Whether the run's stop is set: GEPA asks before each step."""
            return task.stop.is_set

        compiled = dspy.GEPA(
            metric=metric_of(task),
            max_metric_calls=budget,
            reflection_minibatch_size=PASS_OF_THREE,
            candidate_selection_strategy="pareto",
            reflection_lm=lm,
            instruction_proposer=Proposer(
                task, engine, additional_instructions=task.additional
            ),
            skip_perfect_score=True,
            use_merge=False,
            num_threads=1,
            failure_score=0.0,
            perfect_score=1.0,
            log_dir=None,
            track_stats=True,
            seed=0,
            gepa_kwargs={"stop_callbacks": [ScoreThresholdStopper(1.0), stopped]},
        ).compile(student, trainset=train, valset=val)
        results = compiled.detailed_results
        return [
            (
                str(candidate.read.signature.instructions),
                float(sum(results.val_subscores[place].values())),
                len(results.val_subscores[place]),
            )
            for place, candidate in enumerate(results.candidates)
        ]
    finally:
        for name, level in levels.items():
            logging.getLogger(name).setLevel(level)
