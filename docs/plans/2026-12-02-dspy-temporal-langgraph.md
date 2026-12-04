# Plan: DSPy, Temporal and LangGraph in homeagent

Written on 2026-12-02 by the founder's session, on the founder's request, and decided by the founder that day (`docs/decision-logs/0078`). A plan, not a spec: each piece below gets its own spec, cold-reviewed to 8, before anything is built. Releases named here were read from PyPI on 2026-12-02.

## What each one is for here

| Tool | Release | Its job in this project | Where it runs |
|---|---|---|---|
| Temporal | `temporalio` 1.37.0 (2026-11-24), Python 3.11 to 3.15, MIT | Starts the work that runs by itself and carries the processes that last days or weeks: timers, retries, waiting for a person. It takes the place of the mechanism `s1` would have built. | A server and a worker beside the app, on the laptop and for a real customer. Not on the hosted demo. |
| LangGraph | `langgraph` 1.2.25 (2026-12-01), MIT | The steps inside one agent's run, where one model call is not enough: draft, check, repair, split. | Inside a Temporal workflow, through Temporal's own integration, the package `temporalio-langgraph` 1.0.0 (2026-11-17), which needs `temporalio` 1.36 or later and `langgraph` 1.2 or later, each node an activity. |
| DSPy | `dspy` 3.5.0 (2026-11-10), MIT | Writes a candidate for the next version of an agent's fixed text from made-up cases, offline. | In the `tools` image only. Never imported by the product. |

## What does not change

1. An agent proposes and a person decides. Every write goes through the action layer under its idempotency key. Where Temporal retries an activity, the key makes the retry a replay; the first piece has each activity tried once.
2. The product's tables are the record. A workflow's history and a graph's state hold ids and outcomes: no email's text, no figure, no name.
3. The hosted demo calls no model and runs no worker. The command that runs a worker refuses to start on a hosted copy, and the demo's data comes from `load_demo` as today.
4. Every model call goes through the project's own model classes and the spend ledger, under its limits. DSPy and LangGraph get a thin adapter over them. LiteLLM is not installed (it is an optional extra of DSPy 3.5) and neither tool holds a key of its own.
5. A fixed text is pinned and versioned. It is tuned on `dev` and on sets made for tuning. A measured set is spent by its first run, by a person or by an optimizer.
6. `make check` calls no model and needs no more of the network than it does today.

## The pieces, in order

**1. Work that starts by itself, on Temporal** (`docs/specs/s2-work-on-temporal.md`, which takes the place of `s1`). Compose gains `temporal`, Temporal's own server for development with its data in one SQLite file, and `worker`. One Temporal schedule starts a pass every few seconds: a short workflow whose steps call the commands of the six agents that exist, each as it is. The rest after trouble and the daily dollar limit of `s1` stay. What ran is seen in Temporal's own UI on the laptop; the product gains no page for it, as `s1` had none. Tests start a server from the CLI's binary, built into the `tools` image, so the gate needs no download. An activity is tried once: what is tried again is tried by a later pass. Of `s1`'s three choices, "no queue" becomes "Temporal"; "no worker on the hosted demo" and "a daily dollar limit" stand.
About three to four days of build and half a day of my checks. No model dollars. As first written, this paragraph said three workflows for three agents, a server on Postgres, a page of the product's and about two days; the spec settled it as above, for the reasons it gives (`docs/decision-logs/0078`).

**2. A violation from its notice to its closing, as one workflow** (`docs/specs/s3-a-violation-followed.md`). A workflow for each violation that has a notice and is not closed waits to the day after the day to cure and then has the worker look at the violation once a day, by the product's own rules. Where the condition was recorded again after that day, code proposes the next notice as the Inspection agent, and a person reads its letter in the violation's pane and approves or rejects it. The workflow ends when the violation is closed. It proves timers, the wait for a person and the change of a running workflow's code on the product's own commands.
About three to four days of build and half a day of my checks. No model dollars. As first written, this paragraph had the workflow propose a closing as well, wait for the person's decision, and take two to three days; the spec settled it as above. The Inspection agent's runner already proposes the closing; nothing can tell a workflow that a person has decided, since the app imports nothing of Temporal, so the next day's look reads it; and the block of the pane that shows the letter, with its tests and a browser file, is what the first estimate did not count.

**3. A tuning harness on DSPy** (`docs/specs/t2-a-tuning-harness.md`). `make tune-inspection-agent` runs GEPA over the Inspection agent's own request with a candidate text in the place of its instructions. The agent's call is made by the agent's own code, so that a rollout sends the request the eval sends, byte for byte; a `dspy.BaseLM` with an engine over the project's model class serves the proposer alone, and the ledger counts every call. The metric is the agent's own grader, and its reasons are the feedback GEPA reads. The data are `dev`, which the optimizer is shown, and two new sets of made-up cases from the same generator under offsets of their own: `tune`, which candidates are scored on, and `check`, which is held back for a comparison of the starting text and the candidate by a second command. What comes out is a candidate text in a file, for a person to read; nothing in the product changes. DSPy is installed in the image of `tools` alone.
About two to two and a half days of build and half a day of my checks. About 2 to 10 dollars for the live runs, 15 at most. As first written, this paragraph had two sets, the model as a `dspy.BaseLM` over the model class, a candidate that becomes `vN` in the code and is measured by the existing eval on a holdout set, the Owner reply agent or the agent with the least margin as the first target, and 15 to 30 dollars for a tuning run with 5 to 10 for a measured run; the spec settled it as above. DSPy 3.5 took the calls of a custom model out of the model's own hands; a text chosen on a set is not judged on it; no agent misses its bar and two stand nearest theirs, of which the Inspection agent has a first version on record that failed and that a person mended; and adopting a candidate, with the opening of a set of 200 after a pass, is left to the piece that has a candidate worth it.

**4. The first agent of several steps, on LangGraph.** Recommended: the Owner reply agent with a repair loop. Draft; `check_reply`; for each answer code left out, one more call that is told the rule it broke; check again; and a split where an association's documents do not fit one request. It runs as a graph inside a Temporal workflow, each node an activity, with no checkpointer of LangGraph's. It ships only if it beats the one-call agent on the bar, measured on a holdout set. The other candidate is an assistant for the staff that answers a question about an association with read-only tools: larger, and a new page.
About 3 days and 20 to 30 dollars.

Temporal comes first because `s1` is next in the queue anyway and piece 4 runs on it. DSPy is independent of the others: it can move ahead of piece 2 once part two of `m4-2-2` says how `v1` stands.

## Cost

- **Time:** 10 to 13 working days of builds at the present pace, one at a time, each with its spec, its cold review and my checks.
- **Model dollars:** 40 to 70 in all. The spend limit goes from 80 to about 150.
- **The gate:** `make check` grows by about 5 to 8 minutes. The `tools` image gains DSPy and its needs; the `server` image gains `temporalio` and `langgraph`.
- **Hosting:** the demo is unchanged and costs nothing more. For a real customer later: a self-hosted Temporal server (free, one more service and one more database) or Temporal Cloud, reported as pay-as-you-go from about 50 dollars per million actions with no minimum since September 2026. That figure is from third-party pages and is confirmed before anyone pays.

## What each spec settles first

- Temporal's workflow sandbox and Django: a workflow imports no Django; activities do.
- The tests' server is a binary: it is built into the image so the gate stays offline. The first piece takes the CLI's own dev server, out of the pinned image.
- Temporal's LangGraph integration is a package of its own, young at its first release. Exact versions are pinned. The fallback is the whole graph inside one plain activity.
- A test reads the history of a finished workflow and finds no text of an email and no figure in it.
- Changing a running workflow: a rule for patch markers, and a replay test in the gate.
- An optimizer can write a text that names a fact of the world or a planted line. A person reads the candidate, and the tests that hold a fixed text to name nothing of the world run on it.
- `dev` holds 40 to 60 cases, which is little for an optimizer: hence the set `tune`, and the measurement on a holdout set.

## Decided by the founder on 2026-12-02

1. Piece 1 takes the place of `s1` as specified: work that starts by itself is built on Temporal.
2. DSPy stands third, after the two Temporal pieces.
3. LangGraph's first agent is the Owner reply agent with a repair loop.

Temporal is not paid for: its server and its SDK are open source and run in the development stack. Only Temporal Cloud, its makers' hosted service, is paid, and no piece of this plan uses it.

## Sources

- PyPI, read 2026-12-02: `dspy` 3.5.0, `temporalio` 1.37.0, `langgraph` 1.2.25, `langgraph-checkpoint-postgres` 3.2.1.
- Temporal's LangGraph integration: https://docs.temporal.io/develop/python/integrations/langgraph and https://temporal.io/blog/temporal-langgraph-plugin-durable-execution
- Temporal Cloud pricing: https://temporal.io/pricing and https://docs.temporal.io/cloud/pricing
- DSPy's GEPA optimizer: https://dspy.ai/api/optimizers/GEPA/overview/
