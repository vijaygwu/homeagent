# Screens piece 2: the Bills page and the Trial balance page, progress

Spec: `docs/specs/u2-bills-and-trial-balance.md`. Branch: `u2-bills-and-trial-balance`, cut from `main` at `37eb566`. Built by one agent in its own worktree, `homeagent-u2`, with its own two Compose projects, `homeagent-u2` and `homeagent-u2-prod`. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` is empty in `.env` and was exported empty in every shell. Choices the spec left open are in `docs/decision-logs/0057-u2-choices.md`.

This file is kept up to date as the work goes, so that the work can be picked up from it.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec twice, decision log `0055`, the sibling spec `u1`, the look spec, `m3-3-vendor-page.md` and its progress file, the parts of `m1-6-vendor-payments.md` on the two commands and the page, rules 1 to 6 and the conventions of `m0-foundations.md`, and the rules of `m1-ledger.md`. What was read of the code is under "What was read".
- 2026-11-28: The server. `BILL_WAITING_SQL` in `server/ledger/status.py`; `balance_and_spare` in `server/ledger/cash.py`; in `server/ledger/api.py` the list's own parameters and `account`, the summary, the cash, the groups of the trial balance, the one name for a line's month and an account's entries; the type of `actor_labels`' parameter in `server/audit/api.py`. Seventeen new server tests in three new files and in `test_api.py`. Committed as `5f2b02f`.
- 2026-11-28: `make types`: `web/openapi.json` and `web/src/api/schema.d.ts`, committed alone as `9eff961`.

## What is left

Written here before each stretch of work, and struck when done.

- The screens: `web/src/dates.ts`, the Trial balance page, the Bills page, the style sheet, and their tests.
- The browser files: the edits to six, the new file, the four photographs.
- The deliberate breaks, the photographs looked at, the two gates, decision log `0057`, and the rest of this file.

## Deviations

- **One empty Python call on the host.** An empty heredoc was piped to `python3` on the host by mistake while the server's code was being written. It ran no code and read nothing. Every other Python and Node command ran in a Compose service.
- **One file was added to by a shell command.** The cash and the entries were appended to `server/ledger/api.py` with a shell redirection, against the brief, which asks for edits by the agent's own file tools. Every other edit was made with those tools. The two formatters, `ruff format` and Biome, were run in their Compose services and rewrote files there.
- **The trailer of the commits** is the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`, as the brief and rule 10 of `docs/specs/m1-ledger.md` say. The harness the agent ran in suggested a trailer that names a model; the project's rule was followed.
