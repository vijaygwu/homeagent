"""Nothing of a run is sent to LangSmith
(docs/specs/m4-2-3-owner-reply-repair.md, "No tracing of LangChain's";
criterion 15).

LangGraph brings LangChain's tracing with it: where one of four names of
the environment switches it on, a run of a graph makes a tracer and a
client of LangSmith's, which would send the run's state, an email's text
and a model's reply among it, to a service that is not the model's
provider. `owner_reply_graph.run` invokes its graph inside
`tracing_context(enabled=False)`, which keeps a run from being traced
whatever the names hold; and the runner does not start while one of the
two names is set under which LangChain itself would raise.

This is the one test file that may import `langsmith` and `langchain_core`;
`test_owner_reply_graph_images.py` holds that no other does. Its tests put
back what they change, and clear the cache `langsmith` keeps of what it
read in the environment before and after.
"""

from collections.abc import Callable, Iterator
from typing import Any, TypedDict

import langsmith.run_trees
import langsmith.utils
import pytest
from langchain_core.tracers.langchain import LangChainTracer
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from agents.owner_reply_graph import run
from agents.tests.owner_reply_repair_support import (
    R1,
    ROOFS_PART,
    draft,
    left_out,
    scripted,
)
from agents.tests.owner_reply_runner_support import no_pause
from agents.tests.owner_reply_support import request


def forget_what_was_read() -> None:
    """Clear the cache `langsmith` keeps of what it read in the
    environment: `get_env_var` remembers a name's value once it was
    asked."""
    clear: Callable[[], None] = langsmith.utils.get_env_var.cache_clear  # type: ignore[attr-defined]
    clear()


# The four names that switch LangChain's tracing on, the first three of
# which are tried here; the fourth, LANGCHAIN_TRACING, is one of the two
# under which LangChain raises, and the runner refuses to start.
SWITCHES = ("LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING")
EVERY_NAME = (*SWITCHES, "LANGCHAIN_TRACING", "LANGCHAIN_HANDLER")

# A key that is no key, and an address on this machine that nothing
# listens on: port 9 of the loopback address.
MADE_UP_KEY = "lsv2-made-up-and-never-a-real-key"
NOWHERE = "http://127.0.0.1:9"


class Counts:
    """How often a client of LangSmith's and a tracer of LangChain's were
    made."""

    def __init__(self) -> None:
        self.clients = 0
        self.tracers = 0


@pytest.fixture
def counts(monkeypatch: pytest.MonkeyPatch) -> Iterator[Counts]:
    """An environment with none of the five names, a made-up key and an
    endpoint nothing listens on; no client kept from an earlier run; in
    the place of LangSmith's client a class that counts its makings and
    raises; and a tracer whose making is counted. The cache of what
    `langsmith` read in the environment is cleared before and after."""
    counted = Counts()
    for name in EVERY_NAME:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANGSMITH_API_KEY", MADE_UP_KEY)
    monkeypatch.setenv("LANGCHAIN_API_KEY", MADE_UP_KEY)
    monkeypatch.setenv("LANGSMITH_ENDPOINT", NOWHERE)
    monkeypatch.setenv("LANGCHAIN_ENDPOINT", NOWHERE)

    class NoClient:
        def __init__(self, *arguments: Any, **options: Any) -> None:
            counted.clients += 1
            raise RuntimeError("no client of LangSmith's is made in a test")

    monkeypatch.setattr(langsmith.run_trees, "_CLIENT", None)
    monkeypatch.setattr(langsmith.run_trees, "Client", NoClient)
    made = LangChainTracer.__init__

    def counting(self: LangChainTracer, *arguments: Any, **options: Any) -> None:
        counted.tracers += 1
        made(self, *arguments, **options)

    monkeypatch.setattr(LangChainTracer, "__init__", counting)
    forget_what_was_read()
    try:
        yield counted
    finally:
        forget_what_was_read()


class _Own(TypedDict, total=False):
    ran: bool


def a_graph_of_the_tests_own(ran: list[str]) -> Any:
    """A compiled graph of one node, which says that it ran."""

    def node(state: _Own) -> _Own:
        ran.append("ran")
        return {"ran": True}

    graph = StateGraph(_Own)
    graph.add_node("node", node)
    graph.add_edge(START, "node")
    graph.add_edge("node", END)
    return graph.compile(checkpointer=False)


@pytest.mark.parametrize("switch", SWITCHES)
def test_a_run_makes_no_tracer_and_no_client_whatever_switches_tracing_on(
    switch: str, counts: Counts, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=nothing of an email, of a reply or of an answer is sent
    to any service but the model's provider: a run of the graph is not
    traced, whichever name of the environment would switch LangChain's
    tracing on (criterion 15; owner reply rule 20 as the merge words it);
    fails_when=with `LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING_V2` or
    `LANGSMITH_TRACING` set to `true`, a run with a repair makes a tracer
    of LangChain's or a client of LangSmith's, or does not end with its
    repair mended; or the control, a compiled graph of the test's own
    invoked outside the context under the same variable, makes neither,
    which would mean that the counts cannot rise;
    no_claim=the client's class is replaced by one that raises, so
    nothing is sent either way: the test counts what is made, and does
    not listen on a port. The fourth name, `LANGCHAIN_TRACING`, is the
    next test's.
    """
    monkeypatch.setenv(switch, "true")
    forget_what_was_read()

    model = scripted(draft(left_out()), ROOFS_PART)
    done = run(model, request(), R1, no_pause)
    assert [made.ending for made in done.repairs] == ["mended"]
    assert done.checked is not None and done.checked.disposition == "drafted"
    assert (counts.tracers, counts.clients) == (0, 0)

    # The control: outside the context the same variable makes a tracer,
    # which asks for a client. The error of making it is LangChain's to
    # log, and the graph runs to its end all the same.
    ran: list[str] = []
    a_graph_of_the_tests_own(ran).invoke({})
    assert ran == ["ran"]
    assert counts.tracers >= 1 and counts.clients >= 1

    # Inside the context the same graph makes neither.
    before = (counts.tracers, counts.clients)
    with tracing_context(enabled=False):
        a_graph_of_the_tests_own(ran).invoke({})
    assert ran == ["ran", "ran"]
    assert (counts.tracers, counts.clients) == before
