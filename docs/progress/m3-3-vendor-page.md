# M3 piece 3: a vendor's page for staff, progress

Spec: `docs/specs/m3-3-vendor-page.md`. Branch: `m3-3-vendor-page`, cut from `main` at `c720c8c`. Built in one run by one agent, in its own worktree, `homeagent-m3-3`, with its own two Compose projects, `homeagent-m3-3` and `homeagent-m3-3-prod`. No other checkout was read, no website was opened, and nothing calls a model. Choices the spec left open are in `docs/decision-logs/0045-m3-3-choices.md`.

## Steps

- 2026-11-27: Read the brief, `CLAUDE.md`, the spec twice, decision log `0044`, rules 1 to 6 and the shared conventions of `docs/specs/m0-foundations.md`, the conventions and rules 7 to 12 of `docs/specs/m1-ledger.md`, `docs/specs/m1-6-vendor-payments.md`, `docs/specs/d1-look-of-the-screens.md` and `docs/progress/d1-look.md`. What was read of the code before the first change is under "What was read".
- 2026-11-27: The spec's "Current State" holds on `c720c8c`. Two things to report are under "Where the code differed from the spec's Current State".
- 2026-11-27: `make up`, then the world of `make check` built by its four scripts, so that there was something to read and to photograph: every check held.
- 2026-11-28: The three endpoints, `server/ledger/vendors_api.py`, with `bill_status` lifted out of `server/ledger/api.py` and the router mounted, and `server/ledger/tests/test_vendors_api.py` (VP-1 to VP-5): 16 tests. `make types` regenerated the schema and its types. Committed as `763738d`.
- 2026-11-28: The two pages, `web/src/pages/Vendors.tsx` and `Vendor.tsx`, the link and its icon in the shell, the two routes, the vendor's name as a link on the bills page, the rules of the style sheet, and their tests (VP-6 to VP-9).
- 2026-11-28: The browser tests: `web/e2e/zz-vendor-choice.ts`, `web/e2e/zz-vendors.spec.ts` (VP-10), and the two photographs in `web/e2e/zz-look.spec.ts` (VP-11). The whole browser suite ran against the world the four scripts built: `21 passed (22.9s)`.
- 2026-11-28: The two pages were photographed in scratch at 1440, 1024 and 390 wide, and looked at. What was put right from them is under "What the photographs changed".

## Where the code differed from the spec's Current State

To be filled in.

## What was read

To be filled in.

## What the photographs changed

To be filled in.

## Edits to existing tests

To be filled in.

## Paths changed, against the spec's table

To be filled in.

## Deliberate breaks

To be filled in.

## The two gates

To be filled in.

## Proposed text for `CLAUDE.md`

To be filled in.

## Deviations

To be filled in.

## Not verified

To be filled in.

## For the founder to decide

To be filled in.
