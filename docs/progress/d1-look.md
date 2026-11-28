# Design piece 1: the look of the screens, progress

Spec: `docs/specs/d1-look-of-the-screens.md`. Branch: `d1-look`, cut from `main` at `63ea868`. Built in one run by one agent, in its own worktree, `homeagent-d1`, with its own two Compose projects, `homeagent-d1` and `homeagent-d1-prod`. No other checkout was read, no website was opened, and nothing calls a model. Choices the spec left open are in `docs/decision-logs/0039-d1-look-choices.md`.

## Steps

- 2026-11-27: Read the brief, `CLAUDE.md`, the spec twice, the drawing `docs/design/look.html` as text, decision log `0038`, rules 1 to 6 and the shared conventions of `docs/specs/m0-foundations.md`, rules 7 to 12 of `docs/specs/m1-ledger.md`, the pages and print of `docs/specs/m3-2-board-packet.md`, the pages of `docs/specs/m3-1-owner-portal.md`, the part of `docs/specs/h1-demo-hosting.md` on `make check-prod`, `docs/progress/h1-hosting.md`, and the screens: every file under `web/src/` that is not a test, `web/src/test/`, `web/index.html`, the Playwright, Vite, Biome and TypeScript settings, the `Makefile` and `docker-compose.yml`, and all nine files of `web/e2e/`. Of the page tests, `App.test.tsx`, `SignIn.test.tsx`, `Associations.test.tsx`, `TrialBalance.test.tsx` and `InvoiceInbox.test.tsx` were read whole; of the others, every place that reads the markup beyond roles, names and text, found by searching each file for the ways a test walks the page, and every place that draws `<App />` or `<Root />`. See "Not verified".
- 2026-11-27: The spec's "Current State" holds on `63ea868`, with nothing to report: the six page tests and four browser tests the shell's links break are those of its table, at those lines.
- 2026-11-27: The founder's session amended the spec while the reading was under way. `docs/specs/d1-look-of-the-screens.md` was taken from `e837b8b` and committed alone as `46972f4`: on paper nothing scrolls, and D1-9 asks that a `section` of a packet has a computed `overflow-x` of `visible`.
- 2026-11-27: `web/src/look.test.tsx`, the text of `main` of five pages (D1-12), written and run against the pages as they were on `63ea868`, before anything else was changed: 5 passed. Committed alone as `940f427`.
- 2026-11-27: The shell, `web/src/shell/Shell.tsx` and `marks.tsx`, called from `signedInPage`, with `web/src/shell/Shell.test.tsx` (D1-1 to D1-4). With the shell in place and nothing else changed, exactly six existing page tests failed, each on a link the shell now has too: the six of the spec's table. Their queries were narrowed to `main`, and those of four browser tests: see "Edits to existing tests".
- 2026-11-27: The pages: class names, and an element around a table (decision log `0039`, items 17 to 25). The five tests of D1-12 pass unchanged.
- 2026-11-27: `web/src/styles.css`, written anew, with `web/src/styles.test.ts` (D1-5 to D1-7) and `web/src/pills.test.tsx`.
- 2026-11-27: The browser tests `web/e2e/zz-navigation.spec.ts`, `zz-print.spec.ts`, `zz-small-window.spec.ts` and `zz-look.spec.ts`, with the two files they share.
- 2026-11-27: The first run of the nine existing browser tests with the look: eight passed and `board-packet.spec.ts` failed, at the line that asks that `header.app-header` is hidden on paper. The rule that lays the side navigation out names two classes and outranked the rule that hides the header, which named one. The rule for paper now names each of the header's classes (decision log `0039`, item 30). The existing test was not changed.
- 2026-11-27: The photographs were looked at, one by one, with the drawing photographed in the same container beside them, and again at 390 by 844 and as whole pages, and with a row's form open, a search made, a packet's sections and the owner's sign-in pages. What was put right from them is under "What the photographs changed".

## What the photographs changed

Each was seen in a photograph and put right in the style sheet, or by a class name:

- A date and an invoice number broke at a hyphen in a narrow column: they stay on one line.
- A column heading of two words broke in two lines: a heading stays on one line.
- The bills and the owners were a column of filled buttons with a glow under each: a row's own button stands on the tint (decision log `0039`, item 22).
- In the inbox the sender took the room and the subject broke in two: the sender is smaller and quieter, as in the drawing, and the subject has its room.
- At 390 by 844 the inbox's sender was squeezed to a syllable a line: its column has a least width, and the list scrolls inside its card.
- The two tables of a packet's summary ran into one: the second stands apart.
- A table under a line of text had no rule above it: it has one.
- A subtotal could not be told from a row, because the browser of the photographs has no bold face: a subtotal has the ground of a heading.
- The owner's balance sentence broke inside its date: its lines are balanced.
- At 390 by 844 the three links of the navigation took two rows: below 480px they are set smaller and take one.
- A field inside a label took the label's size, 12px: fields are 14px.

## Not verified

- **The tests that were not read whole.** `Bills.test.tsx`, `Bank.test.tsx`, `Owners.test.tsx`, `Statements.test.tsx`, `BoardPackets.test.tsx`, `BoardPacket.test.tsx`, `Documents.test.tsx`, `AuditLog.test.tsx`, `PortalApp.test.tsx`, `client.test.tsx`, `idempotency.test.ts` and `money.test.ts` were read in part: their helpers, every line that walks the markup, and every test that draws the whole app. The brief asks for every test to be read. All of them pass unchanged, but for the lines listed below.
