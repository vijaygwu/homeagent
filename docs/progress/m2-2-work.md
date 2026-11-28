# M2 piece 2: the work in view, progress

Spec: `docs/specs/m2-2-work-in-view.md`. Branch: `m2-2-work-in-view`, cut from `main` at `1424933`. Built in one run by one agent, in its own worktree, `homeagent-m2-2`, with its own two Compose projects, `homeagent-m2-2` and `homeagent-m2-2-prod`. No other checkout was read, no website was opened, and nothing calls a model. Choices the spec left open are in `docs/decision-logs/0041-m2-2-choices.md`.

## Steps

- 2026-11-27: Read the brief, `CLAUDE.md`, the spec twice, decision log `0040`, rules 1 to 6 and the shared conventions of `docs/specs/m0-foundations.md`, rules 7 to 12 of `docs/specs/m1-ledger.md` with its conventions and its three later slices, `docs/specs/d1-look-of-the-screens.md`, `docs/progress/d1-look.md`, `docs/specs/m4-1-invoice-agent.md`, and the code the spec names. See "What was read" under "Not verified" for what was read whole and what in part.
- 2026-11-27: `make up` in this worktree's own project: the three images built, the stack healthy.
- 2026-11-27: The three statuses and the actor's label lifted, each into one function, with nothing else changed: `server/ledger/status.py`, `email_status` and `emails_with_status` in `server/agents/api.py`, `actor_labels` in `server/audit/api.py`. The 42 existing tests of the bills, the bank, the inbox and the audit log were run on that alone and passed unchanged. Commit `bbf7ea0`.
- 2026-11-27: The app `work`: `server/work/items.py`, `server/work/api.py`, mounted and listed, with its tests. Commit `3a7ddf8`.
- 2026-11-27: The two endpoints for runs in `server/agents/api.py`, with `server/agents/tests/test_runs_api.py`. Commit `efb2def`.
- 2026-11-27: `make types`: `web/openapi.json` and `web/src/api/schema.d.ts` regenerated. The second gained 441 lines and lost none. Commit `50b871f`.
- 2026-11-28: The three pages, the four routes, the three links and their icons, the style sheet's rules, and the Vitest tests. With the three links in the shell and no test changed, exactly twelve existing tests failed, all in `web/src/shell/Shell.test.tsx`, each on the list of the three links; the other 247 passed. Commits `f22c136` and `f04dcc7`.

The rest of this file is written as the build goes on.
