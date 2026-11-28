# Design piece 1: the look of the screens

Shared conventions: `docs/specs/m1-ledger.md` and `docs/specs/m0-foundations.md`. Branch: `d1-look`, cut from the commit of `main` that holds this spec, the drawing `docs/design/look.html` and decision log `0038`. It needs nothing that is not on `main` today, and nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own, `HA_PROD_PORT` among them. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

## Context

The screens were built to work. Their whole look is one stylesheet of 757 lines: a bar across the top, a column of text 60rem wide, plain tables. On 2026-11-27 the product went up as a hosted demo, and the founder asked for the look that software of this kind has today: a light page, white cards with round corners, a navigation at the side, small labels for a state, and an agent's work shown as a list of what it read.

This piece gives every screen that exists that look. It changes how the screens look and how a person moves between them. It changes nothing they do: no endpoint, no command, no request, no text a person reads in a table, no rule.

The look is homeagent's own. The founder showed pictures of other products' public pages to say what feel was wanted. The drawing in `docs/design/look.html` was made from that feel and from nothing else of theirs: no mark, no name, no wording, no layout was taken. The implementing agent builds from the drawing and this spec, is not shown those pictures and does not look for them (the clean-room rule of `CLAUDE.md`).

## Current State

Verified on `main` at `b8b4947`.

- `web/src/styles.css`, 757 lines, is the only stylesheet. It is imported once and its first block, `:root`, names nine values. Pages use class names; there is no CSS module, no framework and no inline style.
- `web/src/App.tsx` holds the staff routes, thirteen of them, and `signedInPage`, which draws `<header className="app-header">` with the brand, the signed-in email and the **Sign out** button, and then `<main>` with the page.
- The staff pages are in `web/src/pages/`: `SignIn`, `Associations`, `TrialBalance`, `Bills`, `Bank`, `Owners`, `Statements` (with `statementTables.tsx`), `BoardPackets`, `BoardPacket`, `Documents`, `AuditLog`, `InvoiceInbox`. The owner's pages are in `web/src/portal/`: `PortalApp`, `PortalSignIn`, `Activate`, `PortalHome`.
- Every staff page but sign-in has `<h1>` and then `<p className="page-links">`, with links to related pages. On `Associations` they are **Audit log** and **Invoice inbox**; on the others the first is **Associations**.
- The screens hold no font file, no icon and no image, and ask no other origin for anything.
- 17 test files with 201 Vitest tests, and 9 Playwright files. What they take from the markup, beyond roles, names and text:
  - an `<h1>` whose next element is `p.page-links` (`BoardPackets.test.tsx`, `BoardPacket.test.tsx`), and `p.page-links` itself (`Documents.test.tsx`, `e2e/board-packet.spec.ts`);
  - one link named **Associations**, **Audit log** or **Invoice inbox** on the page, found by name with nothing around it (`App.test.tsx`, `TrialBalance.test.tsx`, `BoardPackets.test.tsx`, `InvoiceInbox.test.tsx`, `e2e/smoke.spec.ts`, `e2e/invoice-inbox.spec.ts`, `e2e/documents.spec.ts`, `e2e/board-packet.spec.ts`);
  - `header.app-header`, which is not shown when a packet is printed (`e2e/board-packet.spec.ts`);
  - `tbody tr`, `td`, `thead th`, `tr.chosen`, `option:checked`, `label`, `.filters`, `section`, `article`, `mark`, `dt` and `dd`, `form`, the ids `#s-<number>`, and the classes `.inbox-detail`, `.email-body`, `.document-meta`, `.document-body`, `.hit-snippet`, `.packet-note` and `.board-packet > section`.
- The print rules are at the end of the stylesheet, from line 624: a printed packet has no header, no page links, no Print button and no notice of a newer version, and each section but the note begins a page.
- Packet rule 2 of `CLAUDE.md` holds a packet of `content_version` 1 to the tables of `web/src/pages/statementTables.tsx` as they are today.
- `make check-prod` builds the screens into the production image and signs in through Chromium with `web/e2e/smoke.spec.ts`.
- Another branch, `m4-6-lender-questionnaire`, is being built. It adds one page, one `<Route>` in `App.tsx` and rules at the end of `styles.css`.

## Decisions made by the founder on 2026-11-27

1. Every page that exists gets the look of the drawing: the staff's and the owner's.
2. The look is homeagent's own, with the feel of the pictures shown.
3. New screens seen in those pictures, a dashboard with counts among them, are not part of this piece.

## Proposed Change

### The drawing

`docs/design/look.html` draws five screens: sign-in, the associations, a trial balance, the invoice inbox and an owner's home. It opens in a browser from the file, with buttons along its top to change screen. It is the reference for colour, type, spacing, corners, shadow and the parts named below. It is a drawing: its figures are samples and its markup is not the app's.

Where the drawing and this spec differ, the spec holds. Where an existing test fixes a structure, the structure holds and the look is given to it. Two differences are known and wanted:

- The drawing puts a line of crumbs above a page's title. The app keeps `<h1>` and then `p.page-links`, drawn as that line under the title.
- The drawing shows a count beside **Invoice inbox**. The app shows none: the shell asks the server nothing.

### The values

The first block of the stylesheet names these and the rest of the stylesheet uses them. A colour is written nowhere else in the file, but for `#fff` and `transparent`.

| Name | Value | Used for |
|---|---|---|
| `--page` | `#f3f6fa` | the page behind everything, under two faint washes, as in the drawing |
| `--surface` | `#ffffff` | cards, the side navigation, fields |
| `--ink` | `#13233f` | headings, names, totals |
| `--text` | `#2a3950` | everything read |
| `--muted` | `#5d6b80` | a subtitle, a column's heading, a label |
| `--faint` | `#97a3b4` | things that are not text |
| `--line` | `#e3e8ef` | a card's border, a table's heading rule |
| `--line-soft` | `#eef1f6` | the rule between two rows |
| `--primary` | `#2f5fd0` | the button that acts, a link, the current place |
| `--primary-ink` | `#234cae` | text on `--primary-tint` |
| `--primary-tint` | `#eaf0fd` | a blue label, a chosen row |
| `--green` | `#2e8b57` | a tick, a bar that is full |
| `--green-ink` | `#1f6b41` | text on `--green-tint` |
| `--green-tint` | `#e9f6ee` | done, in balance, what an agent read |
| `--amber-ink` | `#8a5a0c` | text on `--amber-tint` |
| `--amber-tint` | `#fff4dc` | needs a person |
| `--red` | `#bf3a33` | an error's text |
| `--red-tint` | `#fdecea` | an error's ground |
| `--radius` | `16px` | a card; a field and a button have `10px`, a label is a pill |
| `--shadow` | as in the drawing | a card |

The type is `Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif` at 15px. No font file is added: Inter is used where a machine has it. Figures in a table are set with `font-variant-numeric: tabular-nums`.

Every pair of text and ground the stylesheet uses for text has a contrast of at least 4.5 to 1. A test works the ratio out from the values. If a pair of this table fails it, the ink is made darker until it passes and the value is recorded in the choices.

### The shell of the staff's screens

`signedInPage` draws three things, none of which asks the server anything:

1. **The side navigation.** It is the element `header.app-header`, so that what hides the header in print hides it. It holds the brand, a mark drawn in SVG in the code beside the word `homeagent`; `<nav aria-label="Main">` with three links, **Associations** to `/associations`, **Invoice inbox** to `/invoices` and **Audit log** to `/audit`, each with a small icon drawn in SVG in the code; and, at its foot, the signed-in email and the **Sign out** button. The link of the place a person is in has `aria-current="page"` and is drawn filled: **Associations** on `/associations` and on every path under it.
2. **The tabs of an association.** On a path under `/associations/:associationId/`, `<nav aria-label="Association">` holds seven links in this order, to that association's pages: **Trial balance**, **Bills**, **Bank**, **Statements**, **Packets**, **Owners**, **Documents**. The one a person is on has `aria-current="page"`: **Packets** on one packet too, and **Documents** on one document too. It is drawn by the shell from the path alone, above `<main>`, and not by a page.
3. **`<main>`**, with the page, as wide as the window allows and no longer held to 60rem.

An icon is `aria-hidden` and a link's name is its words.

### What a page keeps and what it gets

A page's markup changes only where the stylesheet alone cannot give the look, and never in what an existing test reads. Each page keeps its `<h1>`, its `p.page-links` right after it, its headings, tables, forms, labels and text.

| Part | The look |
|---|---|
| Title | `<h1>` in `--ink`; `p.page-links` under it as a quiet line of links |
| A table | in a card; the headings small, upper case and `--muted`; a soft rule between rows; a row of totals in `--ink` with a rule above it; a wide table scrolls inside its card and not the page |
| A caption or a fund's name | the head of the card |
| Filters | labels above their fields, in a row |
| A state | a pill: blue for proposed and open, green for done, closed, reconciled and in balance, amber for what needs a person, grey otherwise. A pill is given only to text the page already shows as a state |
| `.status` and `.error` | `--muted` text; an error in `--red` on `--red-tint` |
| A button | the one that acts filled with `--primary`; the others white with a border |
| The invoice inbox | the list in one card, the chosen row marked; the email in a second card; the agent's coding, which stays a `dl` with its `dt` and `dd`, drawn as two columns, the field with a tick and what was read on `--green-tint`; an email that needs a person in amber |
| The documents | the list, the search and the document in cards; a replaced section still shown and still marked |
| A packet | on screen, in cards; in print, exactly as today |
| Sign-in | one card in the middle of the page, with the brand, for the staff's and the owner's sign-in and for the owner's sign-up |
| The owner's screens | no side navigation: a bar across the top with the brand, the email and **Sign out**; the balance in a card with the figure large; the activity in a card |

`web/src/pages/statementTables.tsx` is not changed: its tables get their look from the stylesheet.

### Small windows and print

- Below 900px the side navigation becomes a bar across the top with the same links, and nothing is lost. At 390px wide, sign-in, the associations and the owner's home do not scroll sideways as pages.
- The tabs of an association are not printed. Nothing else about print changes.
- Every link, button, field and select shows where the keyboard is, with an outline in `--primary`.

### Photographs of the look

`web/e2e/zz-look.spec.ts` signs in as the admin and photographs, at 1440 by 960, the associations, the trial balance, bills, bank, statements, packets, one packet, owners, documents and one document of `assoc-001`, the audit log and the invoice inbox with its first email open. It checks no more than that each shows its heading. Its name puts it last, after the files that change the world. The photographs go where the `e2e` service already writes Playwright's results, and the progress file says where that is on the laptop. No Compose file is changed for it.

### What the founder should see

After `make check`, at `http://localhost:<HA_WEB_PORT>`: sign-in as one card; then the associations in a card, with the navigation at the left and **Associations** filled; a trial balance of Taylor Homeowners Association with the seven tabs and **Trial balance** marked, each fund in a card; the invoice inbox with the agent's coding as a list with ticks. A printed packet looks as it did.

## Acceptance Criteria

- **D1-1.** Every route of `App.tsx` but `/signin` is drawn inside the shell, and every page of `web/src/portal/` under the owner's bar. `<main>` is not held to a width.
- **D1-2.** `header.app-header` holds the brand, `nav` named **Main** with the three links and their addresses, the email and **Sign out**. On `/associations`, on a page of an association, on `/invoices` and on `/audit`, exactly the right one of the three has `aria-current="page"`.
- **D1-3.** On each of the nine routes under `/associations/:associationId/`, `nav` named **Association** holds the seven links in order, with that association's addresses, and exactly the right one has `aria-current="page"`. On `/associations`, `/invoices` and `/audit` there is no such `nav`.
- **D1-4.** The shell asks the server nothing: with the page's own requests counted before and after this piece, the count on `/associations` and on a trial balance is the same.
- **D1-5.** The stylesheet's first block names the values of the table, with those values or darker inks that the choices record. Outside that block the stylesheet holds no colour but `#fff` and `transparent`.
- **D1-6.** Every pair of text and ground listed in the test has a contrast of at least 4.5 to 1, worked out from the stylesheet's own values.
- **D1-7.** `web/index.html` and the stylesheet name no other origin: no `@import`, no `url(` but a `data:` one, no `<link>` or `<script>` to another host. No font, image or icon file is added to `web/`.
- **D1-8.** `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` are as they were.
- **D1-9.** In print, a packet has no `header.app-header`, no `nav` named **Association**, and everything `e2e/board-packet.spec.ts` checks today.
- **D1-10.** At 390 by 844, sign-in, the associations and the owner's home have a document no wider than the window, and the three links of **Main** can be reached.
- **D1-11.** Every existing Vitest and Playwright test passes. An existing test is changed only as rule 3 below allows, and each change is listed.
- **D1-12.** `web/e2e/zz-look.spec.ts` passes and leaves its twelve photographs.
- **D1-13.** `make check` exits 0 from a clean state, and `make check-prod` exits 0 from the same commit with a clean working tree.
- **D1-14.** Nothing under `server/`, `db/`, `scripts/` or `docs/hosting/`, no Compose file, no `Dockerfile`, the `Makefile`, `web/openapi.json`, `web/src/api/`, `web/src/pages/statementTables.tsx` and `web/src/pages/board-packet-v1.sample.json` is changed.

## Testing Plan

- Vitest, in new files: the shell (D1-2, D1-3, D1-4, with the app drawn at each route and the requests counted); the stylesheet read as text (D1-5, D1-7), with the values taken from it for the contrast test (D1-6); the owner's bar.
- Playwright, in new files: the navigation by the side links and by the tabs, through the whole app; print (D1-9); the small window (D1-10); the photographs (D1-12).
- The existing tests, unchanged but for rule 3.
- Deliberate breaks, at least twelve, one at a time, each caught by a test and put back: among them a tab with a wrong address, the wrong tab marked on one packet, a colour written outside the first block, a contrast below 4.5, an `@import` of a font, the tabs shown in print, a request made by the shell, and `<main>` held to a width again.

## Shared files this piece may change

| Path | What may change |
|---|---|
| `web/src/styles.css` | all of it, with the print rules kept in what they do |
| `web/src/App.tsx` | `signedInPage` and its imports. The `<Routes>` block keeps every `<Route>` as it is and in its order, so that a route another branch adds merges without a conflict |
| `web/src/portal/PortalApp.tsx` and the other files of `web/src/portal/` | the bar and the markup around what a page shows |
| `web/src/pages/*.tsx` but `statementTables.tsx` | markup around what a page shows, and class names |
| `web/e2e/*.spec.ts`, `web/src/**/*.test.tsx` that exist | only as rule 3 allows |
| new files under `web/src/` and `web/e2e/` | the shell, its icons, the new tests |
| `docs/progress/d1-look.md`, `docs/decision-logs/0039-d1-look-choices.md` | new |

Nothing else. `CLAUDE.md` is not the agent's to change: the text proposed for it goes in the progress file.

## Rules for this piece, on top of the parent's

1. Nothing a screen does changes. No endpoint, request, command, route address, heading, label, button name or text of a table is added, removed or reworded, but for the two `nav` elements and their links.
2. The stylesheet first. A page's markup changes only where the stylesheet cannot give the look, and a class name an existing test reads is kept.
3. An existing test is changed in one way only: where it finds a link by its name and the shell now has a link of that name too, the query is narrowed to where the test meant to look, to `main` or to the `nav` by its name. What the test then checks is what it checked before. Each such change is listed with its file, its line and its reason. Any other change to an existing test is a reason to stop and report.
4. No dependency is added, in Node or Python. No font, image or icon file. Icons and the mark are SVG written in the code, drawn for this product.
5. Nothing the server sends is set as HTML.
6. Nothing is copied from another product: not a mark, a name, a sentence, a picture or a stylesheet. The agent does not open another product's pages for this piece.
7. A choice the spec leaves open is made as the drawing shows it, and recorded in `docs/decision-logs/0039-d1-look-choices.md`.

## Known limits accepted for this piece

- The page of the lender questionnaire is on another branch and is not restyled here. The founder's session gives it the look when the two are merged.
- The association's name is not in the tabs: the shell asks the server nothing, and a page shows the name where it shows it today.
- The associations page still has its own links to the audit log and the invoice inbox under its title, beside the side navigation.
- A packet of `content_version` 1 on screen takes its new look from the stylesheet. Its content, its tables and its print are as they were.
- There is still no icon for the browser's tab.
- The look is judged by eye, from the photographs against the drawing, by the founder's session and the founder. No test compares pictures.

## Rollback Plan

The piece is one merge of files under `web/` and `docs/`. Reverting the merge commit brings the old look back; no data and no migration is involved.

## Out of Scope

A dashboard, counts, charts, a page of an agent's activity, a grid of all associations by state, search across the product, a dark look, a setting for the look, an icon for the browser's tab, and any new screen.

## Related

`docs/design/look.html`, `docs/decision-logs/0038-the-look-of-the-screens.md`, `CLAUDE.md` (the clean-room rule, packet rule 2, hosting rule 7), `docs/specs/m3-2-board-packet.md` (print), `docs/specs/h1-demo-hosting.md` (`make check-prod`).
