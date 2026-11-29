# 0052: the product's model calls are traced in Braintrust, by hand

Date: 2026-11-28
Decided by: the founder, in the session, in one answer ("1"); and the founder's session, where the founder left the choice to it.

## Decision

| Question | Founder's choice | The session had recommended |
|---|---|---|
| How the product's model calls come to be traced in Braintrust, whose setup offers a wizard that edits a repository by itself | Tracing added by hand, as a small piece in its own worktree, switched on only when a Braintrust key is in `.env`, and built after the lender agent's second measurement | The same |

Not chosen: running the wizard, on the repository or on a copy of it.

Left to the founder's session, and chosen by it (`docs/specs/t1-model-call-traces.md`):

- **Off unless a key is set, never on a host, never in tests.** With no key nothing is sent. The settings refuse the key under `HA_HTTPS=1`, as they refuse a model key.
- **No package of Braintrust's.** The piece adds no dependency: it sends to Braintrust's HTTP API itself, with what the image already holds. A cold review read the package: it loads itself into every test run as a plugin of pytest, and its uploads can hold a command at its exit long after any time limit of ours.
- **The request is not changed, and a trace cannot break a call.** What is sent to Braintrust is put together from what the code already holds after a call; the model's client is neither wrapped nor patched. A traced run keeps its calls and sends them once, when its work is done, from a thread it waits on for at most thirty seconds.
- **Only an eval's run on `dev` is traced.** A run on `test`, `holdout-a` or `holdout-b` never is: a trace is a way of reading, and a set is spent by anyone reading its failures. The product's own drafting and coding commands are not traced in this piece either: on the books an eval prepares, about half the months `draft_board_reports` drafts are pairs of a measured set. Tracing them waits for a piece that can tell a held-out item from any other.
- **One paid run to see it work** is made by the founder's session and not by the build, with the founder's word at that time.

## Why

- The wizard was read and not run. It installs a program on the host that edits the repository it is run in and writes a key into its settings. Four builds were working in the repository's files, every command of this project runs in a container, and a new dependency is a decision.
- The product calls a model only in an eval and in the three drafting and coding commands, on the laptop, and the hosted demo holds no key by rule. So there are few calls to trace, and what a traced `dev` run shows is made-up data.
- What a trace must not do is known: change what was measured, slow or break a paid run, or carry a held-out set to a place where it can be read.

## Tradeoffs accepted

- A third party holds the prompts and replies of the made-up world's `dev` runs.
- The shape of what is sent is known from Braintrust's documentation alone until the one paid run shows it.
- Nothing shows in Braintrust while a run is under way, and a run that is killed sends nothing; one that is interrupted from the keyboard does send.
- Measured runs, which are the ones a person most wants to look into, are not traced, and neither is a draft the product makes with a real model. Their failures are read with the project's own commands, which record that the set was looked at.
