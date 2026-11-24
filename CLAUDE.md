# homeagent

Agent-first management software for US community associations (HOAs and condos), sold to management companies. It covers fund accounting, workflows and portals, and is designed so that AI agents do the work inside it.

The approved plan is `docs/plans/2026-11-23-agent-first-hoa-platform.md`. Read it before starting any milestone. Decisions and their reasons are in `docs/decision-logs/`.

## Stack

- Server: Python 3.13 managed by uv, Django 6.1, Django Ninja 1.8, psycopg 3
- Screens: React 19, Vite 8, TypeScript 5.9, as a single-page app
- Database: Postgres 18 in Docker Compose

There is no job queue and no hosting yet. Do not add either inside a task. See `docs/decision-logs/0003` through `0005` for the reasons behind these choices.

The current spec is `docs/specs/m0-foundations.md`. Build, test and run commands are the Makefile targets it defines. They get listed here when child 1 of that spec creates the Makefile; until then there are none, so do not invent them.

## Design rules

1. **One action layer.** Every change to data is a typed, permissioned, audited command. Screens, API and product agents all call the same commands. Nothing writes to the database around them.
2. **Autonomy levels.** Each command is Off, Suggest or Auto per association. Any command that moves money starts at Suggest. Spend caps are enforced in the action layer, never in a prompt.
3. **Evals before autonomy.** A product agent moves to Auto only after it clears its pass bar on its golden set.
4. **Synthetic world only.** There is no real customer data. All tests, evals and demos run on the generated management company. Never add real names, addresses or account numbers.
5. **Never hold funds.** Payments go through a processor.

## Ledger rules

These are the starting list. They get checked against a real association's published statements during `/spec`, and any change is recorded in a decision log.

1. Every journal entry balances: total debits equal total credits.
2. Each fund (operating, reserve) balances on its own. Transfers between funds go through due-to and due-from accounts.
3. Owner balances sum to the receivables control account. Vendor balances sum to the payables control account.
4. Posted entries are never edited or deleted. A correction is a reversing entry.
5. Nothing posts into a closed period.
6. Money is stored as integer cents. No floating point.
7. Every entry records who or what posted it, through which command, and when.
8. An entry never touches another association's accounts, and no query crosses management companies.
9. A reconciled bank balance equals the ledger's cash balance after outstanding items.

A test that fails on any of these blocks the merge. Do not weaken or skip such a test to get a change through.

## How work is split

- One job per agent, stated in one sentence, with one proof of done.
- Each agent edits only the folders named in its task.
- `server/actions/`, `server/tenancy/`, `db/init/` and every `migrations/` folder are shared and owned by the founder. If a task needs a change there, stop and ask. The one exception is M0, where the agent building the foundations creates them because nothing exists yet.
- Each agent works in its own git worktree with its own database. Keep worktrees outside `/tmp`.
- Long tasks keep a progress file in the repo and update it as they go.
- A non-obvious choice gets a short entry in `docs/decision-logs/`, in the same change as the code.

## Clean-room rule

Build from public descriptions of what this kind of software does. Do not copy any competitor's code, screens, text, help content or name, and do not use anyone's login to study a competitor's product.
