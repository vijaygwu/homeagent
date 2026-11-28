# Design piece 1: the look of the screens, progress

Spec: `docs/specs/d1-look-of-the-screens.md`. Branch: `d1-look`, cut from `main` at `63ea868`. Built in one run by one agent, in its own worktree, `homeagent-d1`, with its own two Compose projects, `homeagent-d1` and `homeagent-d1-prod`. No other checkout was read, no website was opened, and nothing calls a model. Choices the spec left open are in `docs/decision-logs/0039-d1-look-choices.md`.

## Steps

- 2026-11-27: Read the brief, `CLAUDE.md`, the spec twice, the drawing `docs/design/look.html` as text, decision log `0038`, rules 1 to 6 and the shared conventions of `docs/specs/m0-foundations.md`, rules 7 to 12 of `docs/specs/m1-ledger.md`, the pages and print of `docs/specs/m3-2-board-packet.md`, the pages of `docs/specs/m3-1-owner-portal.md`, the part of `docs/specs/h1-demo-hosting.md` on `make check-prod`, `docs/progress/h1-hosting.md`, and the screens: `App.tsx`, `Root.tsx`, `main.tsx`, `session.ts`, `money.ts`, `api/client.ts`, `styles.css`, every file of `web/src/pages/` and `web/src/portal/` that is not a test, `web/src/test/`, `web/index.html`, the Playwright, Vite, Biome and TypeScript settings, the `Makefile` and `docker-compose.yml`, and all nine files of `web/e2e/`. Not read: `web/src/idempotency.ts`, `web/src/api/commands.typecheck.ts` and the generated `web/src/api/schema.d.ts`, of which only the types the new tests use were looked up; the look touches none of the three. Of the page tests, `App.test.tsx`, `SignIn.test.tsx`, `Associations.test.tsx`, `TrialBalance.test.tsx` and `InvoiceInbox.test.tsx` were read whole before the first change; of the others, every place that reads the markup beyond roles, names and text, found by searching each file for the ways a test walks the page, and every place that draws `<App />` or `<Root />`. `AuditLog.test.tsx`, `Bills.test.tsx`, `Bank.test.tsx` and `Owners.test.tsx` were read whole later, after the pages were changed. See "Deviations" and "Not verified".
- 2026-11-27: The spec's "Current State" holds on `63ea868`, with nothing to report: the six page tests and four browser tests the shell's links break are those of its table, at those lines.
- 2026-11-27: The founder's session amended the spec while the reading was under way. `docs/specs/d1-look-of-the-screens.md` was taken from `e837b8b` and committed alone as `46972f4`: on paper nothing scrolls, and D1-9 asks that a `section` of a packet has a computed `overflow-x` of `visible`.
- 2026-11-27: `web/src/look.test.tsx`, the text of `main` of five pages (D1-12), written and run against the pages as they were on `63ea868`, before anything else was changed: 5 passed. Committed alone as `940f427`.
- 2026-11-27: The shell, `web/src/shell/Shell.tsx` and `marks.tsx`, called from `signedInPage`, with `web/src/shell/Shell.test.tsx` (D1-1 to D1-4). With the shell in place and nothing else changed, exactly six existing page tests failed, each on a link the shell now has too: the six of the spec's table. Their queries were narrowed to `main`, and those of four browser tests: see "Edits to existing tests".
- 2026-11-27: The pages: class names, and an element around a table (decision log `0039`, items 17 to 25). The five tests of D1-12 pass unchanged.
- 2026-11-27: `web/src/styles.css`, written anew, with `web/src/styles.test.ts` (D1-5 to D1-7) and `web/src/pills.test.tsx`.
- 2026-11-27: The browser tests `web/e2e/zz-navigation.spec.ts`, `zz-print.spec.ts`, `zz-small-window.spec.ts` and `zz-look.spec.ts`, with the two files they share.
- 2026-11-27: The first run of the nine existing browser tests with the look: eight passed and `board-packet.spec.ts` failed, at the line that asks that `header.app-header` is hidden on paper. The rule that lays the side navigation out names two classes and outranked the rule that hides the header, which named one. The rule for paper now names each of the header's classes (decision log `0039`, item 30). The existing test was not changed.
- 2026-11-27: The photographs were looked at, one by one, with the drawing photographed in the same container beside them, and again at 390 by 844 and as whole pages, and with a row's form open, a search made, a packet's sections and the owner's sign-in pages. What was put right from them is under "What the photographs changed".
- 2026-11-27: The world was built anew by the four check scripts, and all thirteen browser files were run against it, the nine that existed first: `17 passed (19.4s)`, `board-packet.spec.ts` among them.
- 2026-11-27: The style sheet's rules were put in an order in which Biome reports no warning for the file.
- 2026-11-27: The deliberate breaks, one at a time, each put back: 30, all caught. Two showed a gap, and a test was added for each: see "Deliberate breaks".
- 2026-11-27: Decision log `0039`, and this file.
- 2026-11-27: More states of pages were photographed in scratch, each request they need answered by the scratch test itself: sign-up and its refusal, a proposal with its buttons, a refusal and the form that rejects it, a sign-up link in an owner's row, a page that could not be loaded, a replaced section. The screens were also looked at 1280, 1024 and 820 wide, and where the keyboard is.
- 2026-11-27: The merge gate from a clean state, on `9054726`: `make check` exit 0 in 2,188 seconds, with 1,664 pytest tests, 259 Vitest tests and 18 Playwright tests. See "The two gates".
- 2026-11-27: `make check-prod` from the same commit, with a clean working tree: exit 0 in 163 seconds.
- 2026-11-27: The fourteen photographs of that run were looked at, one by one: see "The photographs".
- 2026-11-27: One new test had no comment above it that says what it protects. The comment was added, as `6768889`, and both gates were run again from a clean state on that commit: `make check` exit 0 in 2,139 seconds, with the same counts, and `make check-prod` exit 0 in 176 seconds. Twelve of the fourteen photographs of this run are the same files, byte for byte in size, as those looked at; the two that differ, the owners and the audit log, hold another company's id and other times, and were looked at again. Then `make down`.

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
- At 1024 wide the inbox's list and the email stood side by side in half the room each: below 1100px they stand one above the other, and the documents' list and document with them.
- On the chosen row of the inbox a blue pill stood on its own colour and did not show: there it stands on the surface.

## Edits to existing tests

Every changed line of an existing test, one to a line. Each is the one change the spec's rule 3 allows: a query that found a link in the whole page, by a name or all of them, now looks in `main`, where the test meant to look, because the shell has links of the same names. What each test then checks is what it checked before. No other line of an existing test was changed, no test was weakened, skipped or deleted, and no validator, timeout, threshold, snapshot or suppression was touched. Line numbers are those of `63ea868`.

1. `web/src/App.test.tsx:1`: `within` is imported beside `screen`, for the two lines below.
2. `web/src/App.test.tsx:117`: the link **Audit log** that is pressed is found in `main`. The side navigation has a link of that name.
3. `web/src/App.test.tsx:127`: the link **Associations** that is pressed on the audit log is found in `main`. The side navigation has one too.
4. `web/src/pages/TrialBalance.test.tsx:542`: the link **Associations** whose address is read is found in `main`.
5. `web/src/pages/Owners.test.tsx:842`: the link **Associations** that is pressed is found in `main`.
6. `web/src/pages/InvoiceInbox.test.tsx:722`: the link **Invoice inbox** whose paragraph is read is found in `main`; `main` is waited for first, since the link was.
7. `web/src/pages/InvoiceInbox.test.tsx:725`: the link **Invoice inbox** that is pressed is found in that `main`.
8. `web/src/pages/InvoiceInbox.test.tsx:731`: the link **Associations** that is pressed on the inbox is found in `main`.
9. `web/src/pages/Bank.test.tsx:552`: every link of the page, compared with a list, is every link of `main`. The list is as it was.
10. `web/src/pages/Statements.test.tsx:1094`: every link of the page, compared with a list, is every link of `main`. The list is as it was.
11. `web/e2e/smoke.spec.ts:35`: the link **Audit log** that is pressed is found in `main`.
12. `web/e2e/invoice-inbox.spec.ts:65`: the link **Invoice inbox** that is pressed is found in `main`.
13. `web/e2e/invoice-inbox.spec.ts:112`: the link **Associations** that is pressed is found in `main`.
14. `web/e2e/documents.spec.ts:189`: the link **Associations** that is pressed is found in `main`.
15. `web/e2e/board-packet.spec.ts:278`: the link **Packets** that is pressed is found in `main`. The tabs have a link of that name.
16. `web/e2e/board-packet.spec.ts:289`: the same.
17. `web/e2e/board-packet.spec.ts:302`: the same.

These are the tests of the spec's table under "Current State", and no other. `web/e2e/board-packet.spec.ts:386`, which asks that the link **Associations** is visible on the statements page under print media, was left as it is: on paper the side navigation is not shown, so the page has one such link.

## Paths changed, against the spec's table

| Path | The table's row |
|---|---|
| `web/src/styles.css` | all of it: written anew |
| `web/src/App.tsx` | `signedInPage` and one import; the `<Routes>` block is as it was |
| `web/src/portal/PortalHome.tsx` | one class on the header, and `div.table-card` around the activity table |
| `web/src/pages/SignIn.tsx`, `Associations.tsx`, `TrialBalance.tsx`, `Bills.tsx`, `Bank.tsx`, `Owners.tsx`, `Statements.tsx`, `BoardPackets.tsx`, `Documents.tsx`, `AuditLog.tsx`, `InvoiceInbox.tsx` | class names, and markup around what a page shows |
| the six page tests and four browser tests above | only as rule 3 allows |
| new under `web/src/`: `shell/Shell.tsx`, `shell/marks.tsx`, `shell/Shell.test.tsx`, `styles.test.ts`, `look.test.tsx`, `pills.test.tsx` | the shell, its mark and icons, the new tests |
| new under `web/e2e/`: `zz-look.spec.ts`, `zz-navigation.spec.ts`, `zz-print.spec.ts`, `zz-small-window.spec.ts`, `zz-staff.ts`, `zz-portal-mock.ts` | the new tests, and two files they share |
| `docs/progress/d1-look.md`, `docs/decision-logs/0039-d1-look-choices.md` | new |

One path the table does not name: `docs/specs/d1-look-of-the-screens.md`, taken as it is from `e837b8b` on the word of the founder's session, as the brief says to.

Not changed, by `git diff --name-only 63ea868`: `web/src/pages/BoardPacket.tsx`, `web/src/pages/statementTables.tsx`, `web/src/pages/board-packet-v1.sample.json`, `web/src/pages/packetText.ts`, `web/src/portal/PortalSignIn.tsx`, `Activate.tsx` and `PortalApp.tsx`, `web/src/Root.tsx`, `web/src/main.tsx`, `web/index.html`, `web/vite.config.ts`, `web/playwright.config.ts`, `web/tsconfig.json`, `web/biome.json`, `web/package.json`, `web/package-lock.json`, `web/openapi.json`, everything under `web/src/api/`, `server/`, `db/`, `scripts/` and `docs/hosting/`, both Compose files, both `Dockerfile`s, the `Makefile` and `CLAUDE.md`.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. Proposed:

- **Under "Stack"**, the line on the screens becomes:

  ```
  - Screens: React 19, Vite 8, TypeScript 5.9, as a single-page app, with one style sheet, `web/src/styles.css`, and no font, image or icon file
  ```

- **In the paragraph that begins "The current specs are"**, after the sentence on the hosted demo: "The look of the screens is `docs/specs/d1-look-of-the-screens.md`, drawn in `docs/design/look.html`."

- **In the row of `make check`**, after the sentence that ends "And they open and search the documents of two associations as a manager.":

  ```
  Last, four files named `zz-…`, which issue no command: as the admin they follow the side navigation and the tabs of that association, read a packet under print media, open three screens at 390 by 844, and photograph fourteen screens into `var/look/`, which git ignores.
  ```

- **A new section after "Hosting rules":**

  ```
  ## Look rules

  1. Every colour has one name, in the first block of `web/src/styles.css`. No rule after that block writes a colour, and a comment writes none. A value the look needs is added to that block under a name, and to the test that lists them.
  2. Each pair of text and ground the spec lists has a contrast of at least 4.5 to 1, worked out by a test from the style sheet's own values. A new pair is added to that test.
  3. The screens ask no other origin for anything, and hold no font, image or icon file. A mark or an icon is SVG in the code, hidden from assistive technology, with no text in it.
  4. The staff's pages are drawn inside the shell of `web/src/shell/Shell.tsx`, which reads a person's place from the address and asks the server nothing. Whoever adds a page of an association adds its tab there, and whoever adds a place of the staff app its link.
  5. A state is a pill only where an element holds the state and nothing else: the classes `pill` and `blue`, `green`, `amber` or `grey`, by the table of the spec. A state inside a sentence is not a pill.
  6. A table stands in a card that scrolls sideways, `div.table-card`, and never moves the page. Inside a board packet the section scrolls, and nothing is put around a table of `web/src/pages/statementTables.tsx`.
  7. On paper the navigation is not shown, no card is a card and nothing scrolls. A rule for paper names an element as closely as the rule that lays it out on a screen, or it is outranked.
  8. The look adds no word to a page: `web/src/look.test.tsx` holds the text of five pages. A page's words change by a spec, and that test with them.
  9. A test that finds a link by its name looks in `main` or in a `nav` by its name: the shell has links of the same names as a page.
  10. The look is judged by eye, from the photographs `web/e2e/zz-look.spec.ts` writes to `var/look/`. No test compares pictures.
  ```

## The two gates

Both were run twice, each time from a clean state. The run that counts is the second, on `6768889`, the last commit that changes anything but this file. The first was on `9054726`; after it one comment was added above a test of `web/src/styles.test.ts`, which had none, and both gates were run again so that they stand for the last code. The working tree was clean before and after each. The commits after `6768889` change this file alone.

**`make check`, from a clean state**, in this worktree's own Compose project, `homeagent-d1`, in this order and without `make reset`:

| Step | On `6768889` | On `9054726` |
|---|---|---|
| `make down` | exit 0, in 4 seconds | exit 0, in 3 seconds |
| `git clean -Xdf -- server web` | exit 0 | exit 0 |
| `docker compose --profile tools build --no-cache` | exit 0, in 48 seconds | exit 0, in 56 seconds |
| `make up` | exit 0, in 17 seconds | exit 0, in 18 seconds |
| `make check` | exit 0, in 2,139 seconds, which is 35 minutes 39 seconds | exit 0, in 2,188 seconds |

Another build's containers were running on the machine throughout both. What `make check` ran and counted on `6768889`, with the first run's figure where it differs:

- `make types` wrote `web/openapi.json` and `web/src/api/schema.d.ts`, and neither differed from its committed copy.
- ruff: `All checks passed!`, 354 files already formatted. mypy: `Success: no issues found in 354 source files`.
- pytest: `1664 passed in 1860.45s (0:31:00)`, as before this piece; `1910.40s` in the first run.
- Biome: `Checked 77 files in 65ms. No fixes applied.`, with no warning; on `63ea868` it reported three for the style sheet. `tsc --noEmit`: no finding. Vitest: 259 passed in 21 files; 201 in 17 before this piece.
- `scripts/check_full_world.sh`: all 12 checks hold, after the first load and after the second.
- `scripts/check_month_close.sh`: `adopt_budget ended executed` and, in the last pass, `(replayed)`; all 55 and all 37 checks hold for each month, and in the last pass all 55 and all 36.
- `scripts/check_invoice_inbox.sh` and `scripts/check_documents.sh`: the file is the pinned one; 268 documents and 3,083 sections found as written, both times.
- Playwright: `18 passed (19.7s)`: the nine files that existed, and the four of the look with nine tests; `18.6s` in the first run. No timing check failed in either run, so none was run a second time.
- The run left fourteen photographs in `var/look/`, each written at its end, and the working tree as committed.

**`make check-prod`**, from the same commit and a clean working tree, under `homeagent-d1-prod`: exit 0, in 176 seconds on `6768889` and in 163 on `9054726`. Each time the three loads gained 24,106, 4 and 0 audit entries; `verify_ledger` and `verify_statements` held for both months and `verify_documents` for 268 documents; the probe's five lines each said `probe: ok`; and `web/e2e/smoke.spec.ts`, with its one narrowed line, signed in through Chromium against the production image's built screens: `1 passed (1.1s)`. Afterwards no container and no volume of `homeagent-d1-prod` was left, and the development project's three containers were running as before.

Then `make down`.

## Test counts

No pytest test was added or changed. Vitest: 201 tests in 17 files existed on `63ea868`; 259 in 21 files exist now. Playwright: 9 tests in 9 files existed; 18 in 13 files exist now.

| Layer | New | Where |
|---|---|---|
| The shell at every route, the links of both navigations, no request (D1-1 to D1-4) | 16 | `web/src/shell/Shell.test.tsx` |
| The style sheet read as text: the values, no colour after the first block, the sixteen pairs, no other origin, the parts' look, `main`, paper (D1-5 to D1-7, and D1-1 and D1-9 as text) | 23 | `web/src/styles.test.ts` |
| The text of `main` of five pages (D1-12) | 5 | `web/src/look.test.tsx` |
| The pills' classes, the owner's header, the mark on sign-in, the three cards of the owner's pages | 14 | `web/src/pills.test.tsx` |
| The navigation through the whole app (D1-1 to D1-3) | 1 | `web/e2e/zz-navigation.spec.ts` |
| A packet on paper (D1-9) | 1 | `web/e2e/zz-print.spec.ts` |
| 390 by 844, and the sign-in card at 1440 (D1-10) | 3 | `web/e2e/zz-small-window.spec.ts` |
| The fourteen photographs (D1-13) | 4 | `web/e2e/zz-look.spec.ts` |

Each new test states its card in a comment above it: what it protects, when it fails, and what its passing does not show.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose in 30 places, one at a time, and each was put back. Each break is one exact replacement in one committed file, or one new file, made by a script that stops unless its text matches exactly once and that writes the file's own bytes back. After each, all of Vitest and the four browser files of the look were run, and the working tree was compared with the commit before the next. All 30 were caught. The eleven the spec names are 1 to 11.

| # | The break | Caught by |
|---|---|---|
| 1 | A tab with a wrong address: `bill` for `bills` | `Shell.test.tsx`, the nine routes of an association; `zz-navigation.spec.ts` |
| 2 | The wrong tab on a packet: the mark follows the last part of the address | `Shell.test.tsx`, the routes of a packet and of a document, and "the tabs are read from the address alone"; `zz-navigation.spec.ts` |
| 3 | Two links marked in Main | `Shell.test.tsx`, eleven of the twelve routes; `zz-navigation.spec.ts` |
| 4 | A colour written outside the first block | `styles.test.ts`, "nothing after the first block writes a colour" and two more |
| 5 | A contrast below 4.5: `--muted` made lighter | `styles.test.ts`, the four pairs of `--muted`, and the values of the table |
| 6 | An `@import` of a font | `styles.test.ts`, "the style sheet and index.html name no other origin" |
| 7 | The tabs shown in print | `styles.test.ts`, "on paper nothing of the navigation shows"; `zz-print.spec.ts` |
| 8 | A request made by the shell, for the association's months | `Shell.test.tsx`, "the shell asks the server nothing" |
| 9 | A word added to a page: a line under the title of the associations | `look.test.tsx`, the associations |
| 10 | The tabs put inside `main` | `Shell.test.tsx`, every route of an association; `look.test.tsx`, the trial balance and the bills; the page tests of the bank and the statements; `zz-navigation.spec.ts`, `zz-print.spec.ts` |
| 11 | `main` held to a width again, 60rem | `styles.test.ts`, "main is held to no width"; `zz-navigation.spec.ts`, `zz-print.spec.ts` |
| 12 | A pill of the wrong colour: a paid bill blue | `pills.test.tsx`, the bills |
| 13 | A value of the table changed by one digit | `styles.test.ts`, the values of the table |
| 14 | The side navigation shown in print: the rule for paper names one class of the header | `zz-print.spec.ts`. Vitest passed: see below |
| 15 | A section of a packet still scrolls in print | `styles.test.ts`, on paper; `zz-print.spec.ts` |
| 16 | The three links not shown below 900px | `zz-small-window.spec.ts` |
| 17 | A card does not scroll, so a wide table pushes the page sideways | `styles.test.ts`, twice; `zz-small-window.spec.ts`, both tests at 390 by 844; `zz-print.spec.ts` |
| 18 | The mark taken off the staff's sign-in | `pills.test.tsx`, the sign-in; `zz-small-window.spec.ts`, the card at 1440 |
| 19 | The owner's header not marked as the bar across the top | `pills.test.tsx`, the owner's header; `zz-small-window.spec.ts`, the owner's home |
| 20 | An icon not hidden from assistive technology | `Shell.test.tsx`, every route |
| 21 | A font file added to `web/` | `styles.test.ts`, no other origin |
| 22 | `index.html` links a style sheet of another host | `styles.test.ts`, no other origin |
| 23 | One photograph not taken, the audit log's | `zz-look.spec.ts`, "leaves the fourteen photographs in var/look". See below |
| 24 | The kind of an association put in upper case by the page, not the style sheet | `look.test.tsx`, `Associations.test.tsx`, `pills.test.tsx` |
| 25 | The sign-in card as wide as the window | `styles.test.ts`; `zz-small-window.spec.ts`, the card at 1440 |
| 26 | The tick of the agent's coding gone | `styles.test.ts`, twice: the rule, and `--green` no longer used |
| 27 | The state of the month wrapped in another element | `Statements.test.tsx`, which is an existing test; `pills.test.tsx` |
| 28 | Sign out dropped from the side navigation | `App.test.tsx`, twice; `Shell.test.tsx`, every route; `zz-navigation.spec.ts`, `zz-small-window.spec.ts` |
| 29 | A navigation drawn inside sign-in | `Shell.test.tsx`, "sign-in is not drawn by the shell"; `pills.test.tsx` |
| 30 | The washes kept on paper | `styles.test.ts`, on paper; `zz-print.spec.ts` |

**Two that showed a gap, and what was added.**

- Break 14 was caught in the browser and by no Vitest test: the test of the style sheet asked only that `header.app-header` is hidden on paper, which it still was. That break is the fault the first run of `board-packet.spec.ts` had found for real. `styles.test.ts` now reads from the style sheet which classes lay the header out on a screen and holds the rule for paper to each. The break was made again: the Vitest test fails.
- Break 23 would have passed every test as the photographs test was first written: nothing counted the photographs. The last test of `zz-look.spec.ts` was added before the break was made, so the break was never seen uncaught.

Not broken on purpose, because they are held by a command and not by a test: a dependency added (D1-8) and a path outside the table changed (D1-15). Both are shown by `git diff --name-only 63ea868`, under "Paths changed".

## Deviations

- **Not every existing test was read whole before the first change.** The brief asks for all of `web/src/` and `web/e2e/`. Every page, the app's own files named under "Steps", every browser test, and five page tests were read whole before it (`App`, `SignIn`, `Associations`, `TrialBalance`, `InvoiceInbox`), and four more after the pages were changed (`AuditLog`, `Bills`, `Bank`, `Owners`). The other test files were read where they walk the markup or draw the whole app, found by searching each file. See "Not verified".
- **No run of the whole suite on `63ea868` before the first change.** `main` at that commit was gated by the founder's session. The five new tests of D1-12 were run on the unchanged pages; the 201 existing tests were first run with the shell in place, when exactly the six of the spec's table failed.
- **One Python command was run on the host**, against the brief: a script of ten exact replacements, which narrowed the queries of the six page tests. Every later script of replacements ran in the `tools` container, and every other Python and Node command ran in a Compose service. The ten replacements are the lines listed under "Edits to existing tests", and were read in `git diff` afterwards.
- **One line of `.env` was printed**, against the brief: the line that names the Compose project, `homeagent-d1`, which the brief itself states. It was read to make sure every command would act on this project, and the number of the file's lines was printed with it. No other part of the file was read or printed, and no environment and no output of `docker compose config`.
- **The trailer of the commits** is the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`, as the brief and rule 10 of `docs/specs/m1-ledger.md` say. The harness the agent ran in suggested a trailer that names a model; the project's rule was followed.
- **Commands run on the host.** The brief allows git, docker, make and a shell. `grep`, `sed`, `awk`, `cut`, `sort`, `uniq`, `wc`, `paste`, `head`, `tail`, `cat`, `ls`, `rm`, `mkdir`, `chmod`, `date`, `tee`, `timeout` and `nohup` were used there to read files and command output, to copy a browser test into scratch copies, to run the gates apart from the session and to wait.
- **Scratch files** are in `var/scratch/` of this worktree, which git ignores: logs, the scripts of replacements and of the breaks, photographs of the drawing, of whole pages, at 390 by 844 and at three widths between, and close looks at parts of screens.
- **Temporary files were written under `web/` and removed, never committed**: six browser files named `zz-scratch-…`, which took those photographs and issued no command, and one Vitest file that showed what a test is given for a style sheet. One of the scratch browser files tried a sign-in with a made-up email to photograph the message, which left one failed attempt in the development database of that moment, and opened a sign-up link with a made-up token, which the server refused; the gate builds the database anew.
- **The development database was built twice outside the gate**, by the four check scripts of `make check`, to have a world to photograph and to run the browser tests against. Both times every check held.
- **A break beyond the spec's 900px**: the inbox and the documents go to one column below 1100px (decision log `0039`, item 29).

## Not verified

- **The tests that were not read whole.** `Statements.test.tsx`, `BoardPackets.test.tsx`, `BoardPacket.test.tsx`, `Documents.test.tsx`, `PortalApp.test.tsx`, `client.test.tsx`, `idempotency.test.ts` and `money.test.ts` were read in part: their helpers, every line that walks the markup, and every test that draws the whole app. All of them pass unchanged, but for the one line of `Statements.test.tsx` listed above.
- **Three files of `web/src/` that are not tests**: `idempotency.ts`, `api/commands.typecheck.ts` and the generated `api/schema.d.ts` were not read. None is changed.
- **Paper.** Print is checked by the styles a browser computes under print media, and by reading the style sheet. Nothing was printed, and no print preview was looked at.
- **Another browser than Chromium**, and Chromium older than the Playwright image's. `:where()` and `text-wrap: balance` are the two rules a browser may lack (decision log `0039`, item 14).
- **The look with a font that has weights.** The browser of the photographs has no Inter, and its own sans-serif, WenQuanYi Zen Hei, has one weight: a heading, a total and a name are set at 600 to 700 and are drawn like any other text there. The drawing photographed in the same container looks the same. On a machine with Inter, or with a system font of several weights, they are heavier than in the photographs; that was not seen.
- **Windows other than 1440 by 960 and 390 by 844 in a test.** Five screens were looked at in scratch photographs at 1280, 1024 and 820 wide; no test holds those.
- **The keyboard's outline in a browser.** The rule is read as text by a test, and was seen in three scratch photographs: a side link, a link of a page and a button in a row.
- **A screen reader.** The names of the two navigations, `aria-current` and the hidden mark and icons are held by tests; none was listened to.
- **Every state of every page in a photograph.** Looked at: the fourteen, and in scratch a row's two forms on the bills, the bank with no statement, three of the four statements, a packet's eight sections and its notice of a newer version, a search and a hit in a replaced section, a replaced section, an email that needs a person, a proposal with its two buttons, a refusal under them and the form that rejects it, a sign-up link in an owner's row, a trial balance that could not be loaded, the owner's two sign-in pages, sign-up with its two fields and with the server's two reasons, a dead sign-up link and a wrong password. The requests those states need were answered by the scratch test itself, so no command reached the server. Not looked at: a page while it loads, a page with nothing to list, a bank account that is not reconciled or needs reconciling again, books out of balance, and the packets' form when a result is not known.
- **The lender questionnaire's page**, which is on another branch and was not read, and the merge with that branch.
- **`make check` on `main` after the merge**, which is the founder's session's to run.

## For the founder to decide

1. **The text for `CLAUDE.md`** above.
2. **A row's own button.** On the bills and the owners it stands on the tint and is not filled with `--primary` (decision log `0039`, item 22). Photographs `04` and `09` show it. If it is to be filled, one rule of the style sheet goes: `td button.primary`.
3. **How the look reads with a real font.** The photographs are taken in a browser whose font has one weight, so nothing in them is bold. The founder's own browser draws headings, totals and names heavier. `make up` and `http://localhost:<HA_WEB_PORT>` show it.
4. **The photographs are of the window**, 1440 by 960, and a long page is cut at its foot (decision log `0039`, item 31).
5. **Which words are pills beyond the spec's list**: an audit entry's outcome and "Replaced" on a search hit (item 24). And that a state in a sentence is a line on the amber tint: "Needs a person: …", "Replaced by …" and the notice of a newer packet (item 25).
6. **The merge with the lender questionnaire's branch.** Four things meet there. Its link on the associations page changes the text that `web/src/look.test.tsx` holds for that page, which the spec leaves to whoever merges. Its change to `InvoiceInbox.test.tsx:724-726` stands beside lines 722 to 731, which this piece narrowed. Its page takes the look then: a table of it wants `div.table-card` around it, and if it is a page of an association it wants a tab in `web/src/shell/Shell.tsx` and a row in the lists of `Shell.test.tsx` and `zz-navigation.spec.ts`. And its rules at the end of the style sheet will stand after the block for paper, and must write no colour, or `styles.test.ts` fails.
7. **A page's own links stay under its title**, beside the navigation and the tabs that now lead to the same places. The spec keeps them; a later piece may take them away, and the tests that follow them with them.
8. **`make check` now writes fourteen files into `var/look/`** each time it runs, on `main` too after the merge. The folder is ignored by git.

## The photographs

The fourteen are in `var/look/`, which git ignores, written by the last gate's own run of `web/e2e/zz-look.spec.ts`, on `6768889`. Each is the window, 1440 by 960, from the top of the page. All fourteen were looked at after the first gate's run, and the two that the second run wrote otherwise were looked at again. The browser that takes them has no Inter and one weight of its own font, so nothing in them is bold, neither in the drawing photographed in the same container.

Five are screens the drawing has. How each differs from it, and why:

1. `01-sign-in.png`. The mark stands alone above "Sign in", without the word "homeagent" beside it, and there is no line under the heading and no small print under the button: the page says none of those words. The fields are empty and 14px.
2. `02-associations.png`. No line under the title, no "Made-up data", no filters for kind and state, no labels over the links of the side navigation, no count beside "Invoice inbox" and no round badge beside the email: words and counts the app does not have. The page's two links stand under the title. The row links are links with a dot between them and not pills, and the kind is in upper case, both as the spec says. There are fifty rows where the drawing has ten.
3. `03-trial-balance.png`. The tabs stand above the title, where the shell draws them, and the title is "Trial balance" with the association's name as a smaller heading under the page's link: the drawing has the association's name as the title, with a badge, a line of its kind, state and units, and crumbs above. "In balance" is under the tables, below the window's foot, and not at the top right. The month is "2025-02" under "Month", as the page writes it. "Closed" is a green pill, by the spec's table, where the drawing's is the quiet one. A fund's head has no count of accounts, an opening balance reads "253,077.34 Dr", and the row of totals says "Total": the page's own words.
4. `13-invoice-inbox.png`. The list is a table of four columns in its card, as the tests hold it, and not a stack of blocks; it is wider than the drawing's, and the sender is small and quiet. There is no line under the title, no counts at the top right, no blue box that says what the agent did and no ring that says "8/8". The email has its head, From, Received and Status, and its body, which the drawing leaves out. "Coding" stands where the drawing's table has the two headings "Field" and "What the agent read". The email shown is the approved one, as the spec asks, so there are no buttons under the list of ticks.
5. `14-owner-home.png`. The bar runs across the whole window and holds the company's name, with no mark, the owner's name where the drawing has an email, and Sign out. The heading is the home's label and street, with the association under it. The balance is the page's whole sentence, set large in its card, with no label "Balance", no "Owed today" and no list under it. The address to sign in again stands at the foot.

Nine are screens the drawing does not have. Each is built from the drawing's parts, and differs from it only in that:

6. `04-bills.png`. The tabs, a filter, one table in a card, a pill for each status, and a row's own button on the tint, where the drawing has no button in a row.
7. `05-bank.png`. Two filters and the month's pill, the four figures of the reconciliation in a card with "Reconciled" and "In balance" as pills under them, and the statement in a card with its caption as the head.
8. `06-statements.png`. Each fund is a card with its name as the head; "Assets", "Liabilities" and "Fund balance" are bands inside the table, and a subtotal has the ground of a heading.
9. `07-packets.png`. The list in a card, and the form that makes a packet in a card of its own, with its filled button.
10. `08-packet.png`. The page's links first, then Print, then the cover as a card with the association's name as the page's one title, and each section as a card under it.
11. `09-owners.png`. The address owners sign in at, then one table in a card, with a pill where the access is a state and plain text where it is the sentence that begins "Invited".
12. `10-documents.png`. The search in a card, the list in a card with the shown document marked, and the document in a card.
13. `11-document.png`. The same page at a document's own address: the first of the list, so it reads as the one before.
14. `12-audit-log.png`. Two filters, and one table in a card with each outcome as a quiet pill.

## Merged

- 2026-11-28: merged to `main` as `e28e7fc`, with hosting piece 2 as `d8bd90a` and the text proposed above in `CLAUDE.md` as `1424933`. Before the merge the founder's session ran its own gate on `f703af3` from a clean state (exit 0 in 2,081 s; 1,664 pytest, 259 Vitest, 18 Playwright), `make check-prod` (exit 0 in 180 s) and ten breaks of its own, each caught, and looked at the fourteen photographs. On `1424933`, with both pieces: the gate from a clean state exit 0 in 2,482 s (1,705 pytest, 259 Vitest, 18 Playwright) and `make check-prod` exit 0 in 222 s.
