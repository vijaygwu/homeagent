# 0016: M1 child 1 accepted as complete, not merged

Date: 2026-11-24
Decided by: the founder's session, while the founder was away. Accepted by the founder as it stands on 2026-11-25, on the session's summary.

## Decision

1. Child 1 (`docs/specs/m1-1-world-money.md`) is accepted as complete on branch `m1-1-world-money` at `5c1f9e5`. It is not merged into `main` and not pushed. Both wait for the founder.
2. The implementing agent's 20 choices in `docs/decision-logs/0012` stand as it made them, including one test the spec does not list (a static check that the generator's arithmetic stays in whole numbers) and the reuse of `params.MAJOR_TRADES` for the reserve trades.
3. The first full-scale load took 67.3 seconds in the re-run, against about 51 seconds on `main` before this child. That is accepted as machine load, not a regression: child 2 was building in a second Compose project at the same time, the loader's code is unchanged, and the limit is 300 seconds.

## Why

The founder's standing instruction for this stretch: take the recommended option at every decision, record it here, never merge or push, never run `make reset`.

Evidence for item 1, all observed by the session on 2026-11-24:

- `make check` exited 0 in a re-run from a clean state: 442 pytest tests, 28 Vitest tests, 1 Playwright test, the full-scale load (22,294 commands executed, then 22,294 replayed) and `verify_world` with all 12 checks holding both times. The working tree was clean afterward.
- A checker written from the spec, sharing no code with the agent's tests, passed L1-1 through L1-9 on the regenerated worlds at full and small scale: the entities and the normalized event file are byte-identical to the files from before this child; all 250 association money fields follow the four draws; all 24,480 invoice amounts follow the formulas from their weights; no month's operating or reserve invoices exceed their limit; reserve net assets never reach zero.
- The trial balance the child 4 spec promises for `assoc-001` in January 2025 was recomputed from the generated events and matches the spec's table to the cent.
- A second full-scale run with a different `PYTHONHASHSEED` gave the same bytes.
- Five deliberate breaks of the generator each failed a test.

## What happened that the instruction forbids

The instruction not to run `make reset` arrived after the session's gate re-run had already started in this worktree, and that run began with `make reset`. It discarded the development database of the Compose project `homeagent-m1-1`, which holds synthetic data only. No `make reset` has been run by the session since. `make check` itself resets that database through `scripts/check_full_world.sh`; that is part of the command the founder asked to see pass.

## Tradeoffs accepted

- The second half of L1-12, `make check` on `main` after the merge, is not done and cannot be until the founder says to merge.
- Seeds other than 1 at full scale were not generated. The any-seed property test covers 20 seeds at small scale.

## Revisit

When the founder is back: merge or not, and whether any of the 20 choices in 0012 should change.
