# M4 agent 6: lender questionnaire drafting, progress

Spec: `docs/specs/m4-6-lender-questionnaire.md`. Branch: `m4-6-lender-questionnaire`, cut from `main` at `ee9c3fd`. Built in its own worktree and Compose project (`homeagent-m4-6`). Choices the spec left open are in `docs/decision-logs/0037-m4-agent-6-choices.md`.

No live call was made in this run. The worktree's `.env` holds no API key, as the brief has it, and rule 14 of the spec stops the build before the live run: A6-24 is not run.

## Steps

- 2026-11-27: Read `CLAUDE.md`, the spec twice, decision log `0033`, `docs/specs/m4-1-invoice-agent.md` in full, `docs/specs/m2-1-governing-documents.md` in full, the parts of `docs/specs/m1-9-year-end.md` on the replay, the oracles and `prove_years`, the conventions and rules 7 to 12 of `docs/specs/m1-ledger.md` with its fourth slice, rules 1 to 6 and the conventions of `docs/specs/m0-foundations.md`, `docs/progress/m2.md` and `docs/progress/m1-child-9.md`, and the merged code the spec cites: all of `server/agents/`, the action layer, the documents app, the ledger's statements, the tenancy models, the portal's rule for an ownership of today, the replay, the two oracles, `prove_years`, `world/documents.py`, `world/mail.py`, the fixture, the fence test and the listing tests.
- 2026-11-27: The golden set. `server/world/params.py` gains `QUESTIONS_SEED_OFFSET` and `LENDERS` at its end. `server/world/questions.py`: the 49 kinds with their 147 wordings, taken from the spec's table by a script and not typed, the six planted lines, the draws, the figures from the two oracles and `world.json`, what is expected of each kind, and the file with its summary. `manage.py build_lender_golden_set`. On its first run for seed 1 at full scale the 160 lines of draws had the SHA-256 the spec pins, `dev` was for the ten associations the spec names in its order, `dev-01` and `dev-02` were the spec's, the counts by set were the spec's table, the questions on a fact that is none and on an amended fact were 7, 10 and 6 and 7, 5 and 6 in the measured sets and 2 and 1 in `dev`, and the 22 figures of `assoc-001` and its first home as of 2025-06-30 and the four of 2025-02-28 were those under "What the founder should see". 11 pytest tests in `world/tests/test_questions.py`, with no database.

## The golden file

For seed 1 at full scale, as `build_lender_golden_set` prints it and `server/world/questions.py` pins it:

- `lender-golden.jsonl`: `c8f9f9a75b1270d8045578be132e2d7219858ac9206a9ece51bc0e4ab5e414fe`
- The 160 lines of draws: `1ed663c53be7ac29a1692c6fa88eb7b83060b43a87abed3c2c02fc6c5299a4f1`, which is the hash the spec pins.

The hash of the file is the build's own and is not yet confirmed by the founder's session (rule 14, and "The pinned file" of the spec). No live run is made before it is.

## Deviations

(Filled in as the build goes.)

## Edits beyond the tables

(Filled in as the build goes.)
