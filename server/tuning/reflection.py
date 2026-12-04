"""The model that proposes a new text for a search
(docs/specs/t2-a-tuning-harness.md, "The proposing"): one class on the
class every agent's model is, its builder and its largest call.

DSPy's own proposer writes one request, a system text and a user text,
and asks for a JSON object with one field, `new_instruction`. This model
makes that request with the project's own client: one call of
`messages.parse`, reserved against the spend guard before it is sent and
settled after, as every other call of the project is. DSPy itself opens
no connection and holds no key.

It imports nothing of DSPy. No call of it is noted for a trace: it is
built with nothing to note its calls with, and a run of the harness is
never traced.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

import httpx2
from django.conf import settings
from pydantic import BaseModel

from agents import model as model_module
from agents.invoice import RunStopped
from agents.model import (
    STAND_IN_MODEL,
    AnthropicStructuredModel,
    Effort,
    ModelUnavailable,
    NoOutput,
    text_blocks,
)
from agents.prices import price_of, worst_case_micro
from agents.spend import SpendGuard
from agents.tracing import TracedAgent
from tuning.inspection import ADDITIONAL, sha256_of

# The most tokens a proposal may hold, the effort it is asked with, how
# long it is waited for, and the most bytes of a body that is sent.
REFLECTION_MAX_TOKENS = 8_000
REFLECTION_EFFORT: Effort = "high"
REFLECTION_TIMEOUT_SECONDS = 300.0
MAX_REFLECTION_BYTES = 100_000
SENDER = "the tuning harness"
# What a call would be noted under, were one ever noted.
AGENT_NAME = "tuning-proposer"
PROPOSER = "dspy-3.5.0"
# What the stand-in says in the place of a proposal.
STAND_IN_PROPOSES_NONE = "the stand-in proposes no text"


class Proposal(BaseModel):
    """What the proposer returns: the new instruction for the assistant."""

    new_instruction: str


@dataclass(frozen=True)
class Proposed:
    """The text a proposal holds, as the model returned it; or why there
    is none, as the call says it: `refused`, `truncated`, `unparsed` or
    `too_large`; and the four token counts the API reported."""

    text: str | None
    no_text: NoOutput | None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


class Reflection(Protocol):
    """What a search needs of the model that proposes."""

    model_id: str

    def propose(
        self, system: str, user: str, purpose: Mapping[str, str]
    ) -> Proposed: ...


class ReflectionModel(AnthropicStructuredModel):
    """The model that proposes, behind the SDK: one request, one call, one
    proposal. The system text is one block with no cache marker, and the
    user text is sent as it is. A request whose body is larger than
    `MAX_REFLECTION_BYTES` is not sent and not reserved for."""

    def __init__(
        self,
        model_id: str,
        guard: SpendGuard,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        super().__init__(
            model_id,
            guard,
            transport,
            timeout_seconds=REFLECTION_TIMEOUT_SECONDS,
            max_body_bytes=MAX_REFLECTION_BYTES,
            sender=SENDER,
        )

    def propose(self, system: str, user: str, purpose: Mapping[str, str]) -> Proposed:
        parsed = self._parse(
            purpose=purpose,
            max_tokens=REFLECTION_MAX_TOKENS,
            system=text_blocks([system]),
            user=user,
            effort=REFLECTION_EFFORT,
            output_format=Proposal,
            # Never called: the model is built with nothing to note its
            # calls with.
            traced=lambda: TracedAgent(AGENT_NAME, PROPOSER, sha256_of(ADDITIONAL)),
        )
        text = (
            parsed.output.new_instruction
            if isinstance(parsed.output, Proposal)
            else None
        )
        no_text = parsed.no_output
        if text is None and no_text is None:
            no_text = "unparsed"
        return Proposed(
            text=text,
            no_text=no_text,
            input_tokens=parsed.input_tokens,
            output_tokens=parsed.output_tokens,
            cache_read_tokens=parsed.cache_read_tokens,
            cache_write_tokens=parsed.cache_write_tokens,
        )


class StandInReflectionModel:
    """Calls nothing and proposes nothing: a run with the stand-in stops
    where a proposal is asked for. The stand-in for the photographs reads
    no instructions, so such a run is expected to end before one is."""

    model_id = STAND_IN_MODEL

    def propose(self, system: str, user: str, purpose: Mapping[str, str]) -> Proposed:
        raise RunStopped(STAND_IN_PROPOSES_NONE)


def build_reflection_model(model_id: str, guard: SpendGuard | None) -> Reflection:
    """The model that proposes, by its id: the stand-in for `stand-in`,
    and the real one, behind the spend guard, for anything else. Under
    HA_TESTING the real one is handed the transport a test left in
    agents/model.py, as the agents' builders hand theirs. A model with no
    row in the price table is not built."""
    if not model_module.is_live(model_id):
        return StandInReflectionModel()
    if guard is None:
        raise ModelUnavailable("a model that is paid for is called only behind a guard")
    transport = model_module.testing_transport if settings.TESTING else None
    return ReflectionModel(model_id, guard, transport)


def largest_reflection_micro(model_id: str) -> int:
    """What one proposal of the largest size can cost: the most bytes of
    a body that is sent, at the cache-write rate, and the most tokens a
    proposal may hold."""
    return worst_case_micro(
        price_of(model_id), MAX_REFLECTION_BYTES, REFLECTION_MAX_TOKENS
    )
