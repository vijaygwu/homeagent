# Clean-up piece 2: a second round of small repairs, progress

Spec: `docs/specs/c2-a-second-round-of-repairs.md`. Branch: `c2-repairs`, cut from `main` at `6963d08`, the commit that added the spec (`main` was at `925602c` when the spec was written). Built in its own worktree, `homeagent-c2`, with its own Compose project, `homeagent-c2`. No other checkout was read or changed, no website was opened, and nothing calls a model: the worktree's `.env` holds no model key and `ANTHROPIC_API_KEY` was exported empty before every command. The builder's choices are in `docs/decision-logs/0083-c2-choices.md`.

The builder did R1 to R4 and R7, the screens, and one helper agent did R5 and R6, the server, in the same working tree at the same time, under the same rules; the helper committed nothing, and the builder read its changes, ran its tests again and committed them. Logs of every run named here are under `var/c2/`, which git ignores.

## How the tests were run while building

- Vitest, Biome and `tsc`: `docker compose run --rm web sh -c "./ensure-deps.sh && npx vitest run <files>"`, as the Makefile's own recipe runs them.
- The browser files: against the development stack of `make up`, with the world loaded by the gate's own scripts in the gate's order (`make world`, `make load-world`, then `scripts/check_month_close.sh` to `scripts/check_inspections.sh`), without `make reset` before them, since the database was new, and without `scripts/check_work.sh`. A file was then run alone: `docker compose --profile e2e run --rm e2e npx playwright test <file>`.
- "The code as it is" below is the product's code of `6963d08` with the new tests beside it.

## R1. The documents page scrolls once the document and the list are both there

**What "Current State" says was read against the code** and is so: the two readings (`list`, lines 133 to 149; `chosen`, 153 to 168), the chosen id at 152, "Loading documents…" at 220 to 224, the effect at 193 to 202 with the document's data and the anchor as its only dependencies, and the stand-in for `scrollIntoView` in the test file at 266 to 277 with its four tests of exactly one scroll and one of none.

**Tests first, against the code as it is** (`var/c2/r1-vitest-main.log`, `var/c2/r1-e2e-main.log`):

| Test | On the code as it is |
|---|---|
| `Documents.test.tsx`, "with the document answered before the list, an address ending #s-4.3 scrolls to that section once" (C2-1) | Failed, with no scroll: `expected [] to deeply equal [ <section …> ]`. |
| `Documents.test.tsx`, "a list that failed and is read again after the document arrived scrolls to the section once" (R1's third case) | Failed the same way, with no scroll. |
| `Documents.test.tsx`, "a list read again with one document more scrolls nothing more" (C2-3) | Passed, as it must: it is shown by a break of its own, below. |
| `web/e2e/documents.spec.ts`, "a section's address shows the section in view when the document answers before the list" (C2-2) | Failed: `expect(locator).toBeInViewport() failed … Received: viewport ratio 0`, for the declaration's last section, `s-11.1`, which was drawn and out of view. |

The eighteen tests the Vitest file had and the browser file's one test passed beside them, unchanged.

**The code.** The effect's condition and its dependencies, as the spec says: a boolean, `listed`, says whether the list's data is there and is not null, and stands with the document's data and the anchor.

**With the code**: 21 of 21 Vitest tests and 2 of 2 browser tests pass (`var/c2/r1-vitest-new.log`, `var/c2/r1-e2e-new.log`). The four tests that hold exactly one scroll pass as they are.

**Deliberate breaks**, each made, seen to fail and put back:

| Break | What failed |
|---|---|
| The old code put back: the condition and the dependencies without the list | The two Vitest tests above, each `expected [] to deeply equal [ <section …> ]`; and the browser test of C2-2, `viewport ratio 0` (`var/c2/r1-break-a-vitest.log`, `var/c2/r1-break-a-e2e.log`). |
| The list's data as a further dependency of the effect (`[shown, listed, list.data, anchor]`) | "a list read again with one document more scrolls nothing more": two scrolls where one is wanted (`var/c2/r1-break-b-vitest.log`). |

**Not shown by a test.** That a list answered 404 scrolls nothing: no section is drawn then, so the effect finds no element under the old condition and under the new, and a test of it could fail under no break. It was read in the code.
