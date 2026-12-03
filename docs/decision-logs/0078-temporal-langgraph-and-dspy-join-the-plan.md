# 0078: Temporal, LangGraph and DSPy join the plan, and Temporal starts the work

Date: 2026-12-02
Decided by: the founder, in the session.

## Decision

On 2026-12-02 the founder asked, one after another, whether DSPy would help the project, when LangGraph would be used and when Temporal would. The founder's session advised against each for now: no agent misses its bar, which is what DSPy is for; every agent makes one call for a thing, which leaves LangGraph nothing to order; and the product sends nothing and has no process that lasts days, which is what Temporal carries. The founder then asked for a plan to use all three. The session wrote it with its costs (`docs/plans/2026-12-02-dspy-temporal-langgraph.md`), and the founder chose, in one answer to four numbered questions:

| # | Question | Choice |
|---|---|---|
| 1 | What is built next | Work that starts by itself, on Temporal, in the place of `docs/specs/s1-work-that-starts-by-itself.md`, which passed its review and is not built. Its spec is `docs/specs/s2-work-on-temporal.md` |
| 2 | Where DSPy stands | Third, after the two Temporal pieces: a harness that writes a candidate for the next version of an agent's fixed text |
| 3 | LangGraph's first agent | The Owner reply agent with a repair loop, inside a Temporal workflow |
| 4 | Housekeeping | The build's worktree of `m4-2-2` and eight Docker volumes of finished worktrees were deleted |

Of S1's three choices that waited for the founder, "no queue" is answered by the first row: Temporal starts a pass, and still nothing is stored about work to do. "No worker on the hosted demo" and "a daily dollar limit" stand, and S2 holds them.

## What the founder was told it costs

Nine to eleven working days of builds for the four pieces, one at a time, each with its spec, its cold review and the session's checks; forty to seventy dollars of model calls, which takes the limit of the spend from 80 to about 150 when the third and fourth pieces come; five to eight minutes more for `make check`; and nothing more for the hosted demo, which runs neither a worker nor a Temporal server. Temporal is not paid for: its server and its SDK are open source and run in the development stack, and only its makers' hosted service is paid.

## What the spec of the first piece then settled

The plan as the founder saw it said of the first piece: three workflows for three agents, a Temporal server on Postgres, a page that says what ran, the SDK's time-skipping test server, and about two days of a build with half a day of checks. Its spec, written the same evening and reviewed cold, settled it otherwise, and the plan's text was brought to the spec: one pass for the six agents; Temporal's own server for development, with one SQLite file; no page of the product's, since Temporal's own UI shows the passes on the laptop and S1 had chosen none; a server for the tests started from the CLI's binary; each activity tried once; and three to four days, which makes the four pieces ten to thirteen. The founder had by then given the session leave to act on its recommendations, and is told of these differences with the summary of that night.

## What does not change

An agent proposes and a person decides, and every write goes through the action layer under its key. The product's tables are the record: a workflow's history holds names and codes, and no email's text, no figure and no person's name. A hosted copy calls no model and runs no worker. Every model call goes through the project's own model classes and the spend ledger. A fixed text is pinned and versioned, and a measured set is spent once, by a person or by an optimizer. `make check` calls no model.

## Also decided that day, and recorded here

- The limit of the model spend, `HA_MODEL_SPEND_LIMIT_USD`, was raised from 60 to 80 dollars in the one checkout that holds the key, on the founder's word.
- Part one of the Owner reply agent was merged with three gaps of its checks written down as known limits and not closed first (`docs/specs/m4-2-2-owner-reply-agent.md`, "Settled at the merge", point 8), and its live runs were made the same evening, on the founder's word for that spending.
- Before going offline for eight hours, at about 22:00 in Los Angeles, the founder told the session to commit the spec of S2 and start its build, and to act on its own recommendations in that time without asking. What the session did under that leave is in the progress file of S2.
