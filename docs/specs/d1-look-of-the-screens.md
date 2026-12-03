# Design piece 1: the look of the screens

Shared conventions: `docs/specs/m1-ledger.md` and `docs/specs/m0-foundations.md`. Branch: `d1-look`, cut from the commit of `main` that holds this spec, the drawing `docs/design/look.html` and decision log `0038`. It needs nothing that is not on `main` today, and nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own, `HA_PROD_PORT` among them. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

## Context

The screens were built to work. Their whole look is one stylesheet of 757 lines: a bar across the top, a column of text 60rem wide, plain tables. On 2026-11-27 the product went up as a hosted demo, and the founder asked for the look that software of this kind has today: a light page, white cards with round corners, a navigation at the side, small labels for a state, and an agent's work shown as a list of what it read.

This piece gives every screen that exists that look. It changes how the screens look and how a person moves between them. It changes nothing they do: no endpoint, no command, no request, no text a person reads, no rule.

The look is homeagent's own. The founder showed pictures of other products' public pages to say what feel was wanted. The drawing in `docs/design/look.html` was made from that feel and from nothing else of theirs: no mark, no name, no wording, no layout was taken. The implementing agent builds from the drawing and this spec, is not shown those pictures and does not look for them (the clean-room rule of `CLAUDE.md`).

## Current State

Verified on `main` at `b8b4947`, and again after a cold review at `8512154`.

- `web/src/styles.css`, 757 lines, is the only stylesheet. It is imported once and its first block, `:root`, names seven values. Pages use class names; there is no CSS module, no framework and no inline style.
- `web/src/App.tsx` holds the staff's fourteen routes, thirteen of which draw a page, and `signedInPage`, which draws `<header className="app-header">` with `span.brand` ("homeagent"), `span.who` (the signed-in email) and the **Sign out** button, and then `<main>` with the page. `main` is held to 60rem.
- The staff pages are in `web/src/pages/`: `SignIn`, `Associations`, `TrialBalance`, `Bills`, `Bank`, `Owners`, `Statements` (with `statementTables.tsx`), `BoardPackets`, `BoardPacket`, `Documents`, `AuditLog`, `InvoiceInbox`.
- Every staff page but sign-in and one packet has `<h1>` and then `<p className="page-links">`, with links to related pages. On `Associations` they are **Audit log** and **Invoice inbox**; on the others the first is **Associations**. A loaded packet has `section.board-packet`, in which come `p.page-links`, then the **Print** button, then the cover with its `<h1>`.
- The owner's pages are in `web/src/portal/`. `PortalHome` draws its own `header.app-header`, with `span.brand` holding the management company's name, `span.who` holding the owner's full name, and **Sign out**, and then `<main>`. `PortalSignIn`, the page shown when a sign-in address names no company, and `Activate` draw no header.
- The screens hold no font file, no icon and no image, and ask no other origin for anything. An `<img>` whose source is a photograph's own address on this server is data the product was given and no file of the screens: it has its stored width and height and an alternative text that names the home and the day, and one file writes it, `web/src/pages/inspections/Picture.tsx` (amended 2026-11-30 by `docs/specs/m4-7-1-inspections.md`).
- 17 test files with 201 Vitest tests, and 9 Playwright files. Page tests draw a page alone inside routes of their own; nine files also draw `<App />`. Every test that draws `<App />` fails on a request it did not list (`web/src/test/helpers.tsx`, `stubFetch`). What the tests take from the markup, beyond roles, names and text:
  - `p.page-links` right after the `<h1>`, with exactly that class (`BoardPackets.test.tsx:237`, `BoardPacket.test.tsx:142`, `Documents.test.tsx:296`, `e2e/board-packet.spec.ts`), and `section.board-packet` with exactly that class (`BoardPacket.test.tsx:139`);
  - `header.app-header`, which is not shown when a packet is printed (`e2e/board-packet.spec.ts`), and on the owner's home the company's name and the owner's name in it (`PortalApp.test.tsx`, `e2e/portal.spec.ts`);
  - on the owner's pages, exactly the page's own headings, and `main` holding exactly the page's own text (`PortalApp.test.tsx:1073` and `:1075` on the owner's home, `:1285`);
  - inside a packet, a table as the direct child of its `section` or `header` (`BoardPacket.test.tsx:78-97`), and in `.filters` the month's state as a direct child (`Statements.test.tsx:550-553`);
  - `white-space: pre-wrap` on a packet's note and a document's text (`e2e/board-packet.spec.ts:191-193`, `e2e/documents.spec.ts:152-154`);
  - a state's words inside a sentence, found as the element's own text (`InvoiceInbox.test.tsx:384`; the owner's balance sentence, `PortalApp.test.tsx:268` and five more);
  - the row links of the associations with ` · ` between them (`e2e/statements.spec.ts:125`);
  - `tbody tr`, `td`, `thead th`, `tfoot`, `tr.chosen`, `option:checked`, `label`, `.filters`, `section`, `article`, `mark`, `dt` and `dd`, `form`, the ids `#s-<number>`, `.board-packet > section`, and the classes `.inbox-detail`, `.email-body`, `.emails`, `.document-meta`, `.document-body`, `.hit-snippet`, `.packet-note`, `.packet-cover`, `.reconciliation-summary`, `.owners-address`, `.portal-balance` and `.portal-address`.
- The tests that find links in the whole page, which the shell's links would make find more:

  | Test | What it finds |
  |---|---|
  | `App.test.tsx:117`, `:127` | the link **Audit log**; **Associations** |
  | `TrialBalance.test.tsx:542`, `Owners.test.tsx:842` | the link **Associations** |
  | `InvoiceInbox.test.tsx:722`, `:725`, `:731` | the link **Invoice inbox**; **Associations** |
  | `Bank.test.tsx:551`, `Statements.test.tsx:1093` | every link of the page, compared with a list |
  | `e2e/smoke.spec.ts:35` | the link **Audit log** |
  | `e2e/invoice-inbox.spec.ts:65`, `:112` | the link **Invoice inbox**; **Associations** |
  | `e2e/documents.spec.ts:189` | the link **Associations** |
  | `e2e/board-packet.spec.ts:278`, `:289`, `:302` | the link **Packets** |

- The print rules are lines 624 to 642 of the stylesheet: a printed packet has no header, no page links, no Print button and no notice of a newer version, and each section but the note begins a page. In print `main` is still held to 60rem.
- The states the pages show as text: a bill is Open, Approved or Paid; an invoice email is New, Proposed, Needs a person, Approved or Rejected; a month is open or closed; a bank account is Reconciled, Not reconciled or Needs reconciling again, and a trial balance, a statement and a packet say In balance, or Agrees with the books, in `p.in-balance`; an owner's access is Active, Disabled, No login, or a sentence that begins "Invited".
- Packet rule 2 of `CLAUDE.md` holds a packet of `content_version` 1 to the tables of `web/src/pages/statementTables.tsx` as they are today. They can be given a look through `section.statement-fund`, `table.statement` and `p.in-balance`.
- `make check` runs the Playwright files one after another in the order of their names, with one worker. `make check-prod` builds the screens into the production image and runs `web/e2e/smoke.spec.ts` alone. The `e2e` service has the repository at `/repo`, so it can write under `var/`. Playwright empties its own results folder at each start.
- Another branch, `m4-6-lender-questionnaire`, adds one page, two `<Route>`s in `App.tsx`, the link **Lender questionnaires** under the title of `Associations`, and rules at the end of `styles.css`. It changes `InvoiceInbox.test.tsx:724-726`, beside lines rule 3 narrows.

## Decisions made by the founder on 2026-11-27

1. Every page that exists gets the look of the drawing: the staff's and the owner's.
2. The look is homeagent's own, with the feel of the pictures shown.
3. New screens seen in those pictures, a dashboard with counts among them, are not part of this piece.

## Proposed Change

### The drawing

`docs/design/look.html` draws five screens: sign-in, the associations, a trial balance, the invoice inbox and an owner's home. It opens in a browser from the file, with buttons along its top to change screen. It is the reference for colour, type, spacing, corners, shadow and the parts named below. It is a drawing: its figures are samples and its markup is not the app's.

Where the drawing and this spec differ, the spec holds. Where an existing test fixes a structure, the structure holds and the look is given to it.

**No text is added.** The app shows no word it does not show today, but for the links of the two `nav` elements below. Since `docs/specs/u5-rows-that-name-the-thing.md` three links of the side navigation hold a count of what waits there (amended 2026-11-29). So these things of the drawing are not built: the labels over groups of links in the side navigation; the round badge with a person's or an association's initials; a line of explanation under a title; the labels "Made-up data" and "Balance" and the small print under sign-in; filters for kind and state on the associations; counts ("3", "12 accounts", "1 proposed", "8/8"); the box that says what the agent did and the line beside Approve; the association's name as a page's title; the crumbs above a title; "Owed today" and the list under the owner's balance; the row links of the associations as pills, which stay links with ` · ` between them. They belong to the screens that come after this piece.

### The values

The first block of the stylesheet names these and the rest of the stylesheet uses them.

| Name | Value | Used for |
|---|---|---|
| `--page` | `#f3f6fa` | the page behind everything |
| `--wash-a`, `--wash-b` | `#e8f4f1`, `#e9effb` | two faint washes over the page's corners, as in the drawing |
| `--surface` | `#ffffff` | cards, the side navigation, fields |
| `--head` | `#fafbfd` | the ground of a table's headings and of a row of totals |
| `--ink` | `#13233f` | headings, names, totals |
| `--text` | `#2a3950` | everything read |
| `--muted` | `#5d6b80` | a column's heading, a label, a quiet link's surroundings |
| `--faint` | `#97a3b4` | things that are not text, and the shade at an edge of the row of links |
| `--line` | `#e3e8ef` | a card's border, a table's heading rule |
| `--line-soft` | `#eef1f6` | the rule between two rows, a grey pill's ground |
| `--primary` | `#2f5fd0` | the button that acts, a link, the current place |
| `--on-primary` | `#ffffff` | text on `--primary` |
| `--primary-ink` | `#234cae` | text on `--primary-tint` |
| `--primary-tint` | `#eaf0fd` | a blue pill, a chosen row |
| `--primary-glow` | `rgba(47, 95, 208, 0.25)` | the soft shadow under a filled link or button |
| `--green` | `#2e8b57` | a tick, which is a sign and not text |
| `--green-ink` | `#1f6b41` | text on `--green-tint` |
| `--green-tint` | `#e9f6ee` | done, in balance, what an agent read |
| `--amber-ink` | `#8a5a0c` | text on `--amber-tint` |
| `--amber-tint` | `#fff4dc` | needs a person |
| `--red` | `#bf3a33` | an error's text, and the words of a red pill |
| `--red-tint` | `#fdecea` | an error's ground, and the ground of a red pill |
| `--highlight` | the value `mark` has today | a word found by a search |
| `--radius` | `16px` | a card; a field and a button have `10px`, a pill is fully round |
| `--shadow` | as in the drawing | a card |

Outside the first block the stylesheet writes no colour: no `#` followed by hexadecimal digits, no `rgb(`, `rgba(`, `hsl(` or `hsla(`, and none of the words `white`, `black`, `gray` and `grey` as a value. The property `white-space` is not one of them and stays where it is. `transparent`, `currentColor` and `inherit` are not colours for this rule. A value the look needs and the table lacks is added to the first block under a name and recorded in the choices.

The type is `Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif` at 15px. No font file is added: Inter is used where a machine has it. Figures in a table are set with `font-variant-numeric: tabular-nums`.

These pairs of text and ground each have a contrast of at least 4.5 to 1, worked out by a test from the stylesheet's own values: `--text`, `--ink`, `--muted` and `--primary` each on `--surface` and on `--page`; `--muted` on `--head` and on `--line-soft`; `--on-primary` on `--primary`; `--primary-ink` on `--primary-tint`; `--green-ink` on `--green-tint`; `--amber-ink` on `--amber-tint`; `--muted` on `--primary-tint`, a reason in the chosen row of the inbox, and `--primary` on `--amber-tint`, the link in the line of a draft that waits (amended 2026-11-29 by `docs/specs/u5-rows-that-name-the-thing.md`); `--red` on `--red-tint` and on `--surface`; and `--text` on `--faint`, where a link's words stand over the shade at an edge of the row of links (amended 2026-11-28 by `docs/specs/c1-agents-in-view-and-small-repairs.md`). If one fails, its ink is made darker until it passes and the value is recorded in the choices.

### The shell of the staff's screens

`signedInPage` draws four things. Three ask the server nothing; the fourth, the header of an association, asks one reading (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`):

1. **The side navigation.** It is the element `<header className="app-header side">`, so that what hides the header in print hides it. It holds, in this order: `span.brand`, with a mark drawn in SVG in the code before the word `homeagent`; `<nav aria-label="Main">` with three links, **Associations** to `/associations`, **Invoice inbox** to `/invoices` and **Audit log** to `/audit`, each with a small icon drawn in SVG in the code; after the label of **Work**, **Invoice inbox** and **Lender questionnaires**, a `span.place-count` with the number of things that wait there, which is hidden from the link's name and is its description, and which is not drawn for zero (amended 2026-11-29 by `docs/specs/u5-rows-that-name-the-thing.md`); `span.who` with the signed-in email; and the **Sign out** button. The link of the place a person is in has `aria-current="page"` and is drawn filled: **Associations** on `/associations` and on every path under it, **Invoice inbox** on `/invoices`, **Audit log** on `/audit`. The other two have no `aria-current`. `span.who` holds the signed-in person's label, the name where one is set and the email where none is, and the side navigation has a ninth link, **Staff**, to `/staff`, after **Audit log**, with no count (amended 2026-11-30 by `docs/specs/n1-names-and-records.md`).
2. **The tabs of an association.** On a path under `/associations/:associationId/`, `<nav aria-label="Association">` holds eight links in this order, to that association's pages: **Trial balance** (`trial-balance`), **Bills** (`bills`), **Bank** (`bank`), **Close** (`close`), **Statements** (`statements`), **Board packets** (`board-packets`), **Owners** (`owners`), **Documents** (`documents`). Exactly one has `aria-current="page"`: the one whose page it is, with **Board packets** on `board-packets/:packetId` and **Documents** on `documents/:documentId`. It is drawn by the shell from the path alone, above `<main>` and outside it, and not by a page. On `/associations`, `/invoices` and `/audit` there is no such `nav`.
3. **`<main>`**, with the page, as wide as the window allows. A sign-in or sign-up page is not drawn by the shell: its own `main.signin` is the card.

A mark and an icon are `aria-hidden` and hold no text. A link's name is its words.

**The header of an association** stands above the tabs, on the same paths, outside `<main>`, in a labelled `section`: the association's name as a heading of level 2, its kind as a grey pill, the number of its units, the latest closed month and the earliest open month of its books, in words, and the link **Change association**, which leads to the associations with the tab a person is on in the address. It is `web/src/shell/AssociationHeader.tsx` and asks `GET /api/work/associations/{id}` once for an association. While it waits and when its request fails it says so, and the tabs and the page do not wait for it (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`).

### What a page keeps and what it gets

A page's markup changes only where the stylesheet alone cannot give the look, and never in what an existing test reads. Each page keeps its headings, its `p.page-links` where it is and with that class alone, its tables, forms, labels and every word. Since `u1` and `u2` a page has that line only where the row **Title** below gives it one (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`).

| Part | The look |
|---|---|
| Title | `<h1>` in `--ink`; `p.page-links` under it as a quiet line of links. Since `u1` and `u2` the associations and the pages of an association have that line only for a link that neither the tabs nor the side navigation has, and a packet for its one link back to **Board packets**. Since `u4` the same holds for every page of the staff: none has that line for a link the side navigation has, but for a link back to the list the page is a part of, a vendor's to **Vendors** and Work's **All work** (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md` and 2026-11-29 by `docs/specs/u4-what-waits-first.md`) |
| A table | in a card; the headings small, upper case by the stylesheet and `--muted` on `--head`; a soft rule between rows; a row of totals in `--ink` on `--head` with a rule above it. Where a table holds groups of rows, as a trial balance holds assets, liabilities, fund balance, income and expenses, each group begins with a heading row, its words in `--ink`, and ends with a row of its subtotals in `--ink` on `--head`, as the sections of a balance sheet are drawn. The table's own row of totals stays its last (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`). On the Bank page and the Statements page a figure is written by `web/src/money.ts`: a negative in parentheses, a zero as a dash in a table and as `0.00` in the reconciliation's sum. A single rule, 2px wide, stands above a subtotal and above a final total, and a double rule, 3px wide, under a final total, over the figures alone, in `--ink`. Each of the two pages states the currency once, and no cell holds a sign (amended by `docs/specs/u6-money-pages.md`). A table that can be taken away as a file has one button, "Download CSV", in a row of its own, `div.table-tools`, between the row of the month and the table. The row is not printed (amended by `docs/specs/b1-the-boards-monthly-list.md`). A wide table scrolls sideways inside its card and never the page. A wrapper may be put around a table for that, but nowhere inside `.board-packet`, where the section itself scrolls, and not where a test walks from a cell to its row or table |
| A caption or a fund's name | the head of the card |
| Filters | labels above their fields, in a row |
| A card of counts | the head is a name; under it one line and a list of counts, each a label in `--muted` and a whole number in `--ink`. It holds no pill, no rate and no colour of its own (amended 2026-11-30 by `docs/specs/n1-names-and-records.md`) |
| An address under a label | in the Audit log's column **Actor** alone: the staff member's label, and under it the email address on one line, 12px in `--muted`, as a command's name stands under its phrase. A person with no name is shown by the address once. No other page shows an address beside a label (amended 2026-11-30 by `docs/specs/n1-names-and-records.md`) |
| The tabs of the statements | `nav` named **Statement**, inside `<main>`: six links side by side on `--surface` in a border, the one in use filled with `--primary`, its words in `--on-primary`, as **Mine** and **All** are drawn on the Today page. They wrap where the window is narrow. The check register and the general ledger are the fifth and the sixth (amended by `docs/specs/b1-the-boards-monthly-list.md`) |
| A state | a pill, by the table below, and only where an element holds the state and nothing else, whatever the element is: a cell, a paragraph, a `dd`, a `span`. That element is given a class that names the colour; where a cell holds only the state, a `span` may be put around it for that. Where a test needs the element to stay where it is, as `span.period-status` in `.filters`, the class goes on that element and nothing is wrapped. A state inside a sentence gets no pill. The colour says who must act: amber where a person must act, blue where nothing is for a person yet, green where a thing is done or in good order, grey where there is nothing to do, a proposal a person rejected among them, and red where a call failed or was refused. A state's words and its class are in `web/src/states.ts` and in no page. A step of a run is no pill: its result stands on the tint of its state's colour, by the same table (amended 2026-11-29 by `docs/specs/u3-one-set-of-words.md`) |
| The kind of an association | a grey pill, in upper case by the stylesheet, in the list and in the header of an association (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`). Its text is not changed |
| `.status` and `.error` | `--muted` text; an error in `--red` on `--red-tint` |
| A button | the one that acts filled with `--primary`; the others on `--surface` with a border. A button that acts in a row of a table is smaller and casts no shadow. It stands on `--surface` with a border and words in `--primary` and corners of 10px, and is filled with `--primary`, its words in `--on-primary`, under the pointer. It never stands on a tint: a tint is the ground of a pill, and a pill has no border and is fully round (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`) |
| The invoice inbox | the list in one card, the chosen row (`tr.chosen`) on `--primary-tint`; the email in a second card, which stands only while an email is open at its own address, beside the list and below 1100px before it; with none open the list has the full width, and the lender questionnaires do the same (amended 2026-11-29 by `docs/specs/u4-what-waits-first.md`); the list has seven columns, and a reason stands under its email's subject in `--muted` (amended 2026-11-29 by `docs/specs/u5-rows-that-name-the-thing.md`); while a bill is recorded by hand the list gives way: the email keeps its card and the form stands in a second card, `div.inbox-record`, beside it, and under it below 1100px; a possible duplicate is named under the subject, in a block of its own; a bill a person recorded is a `dl.recorded-bill`, drawn as `dl.email-head` is, with no ticks (amended 2026-11-29 by `docs/specs/i2-a-next-step-in-the-inbox.md`); the agent's coding, which stays `dl.coding` with its `dt` and `dd`, drawn as two columns, each `dt` with a tick from `dl.coding dt::before` and each `dd` on `--green-tint`. `dl.email-head` gets no ticks. No text is put in a `dt` |
| The documents | the list, the search and the document in cards; a replaced section still shown and still marked |
| A packet | on screen, in cards |
| The staff's sign-in | one card in the middle of the page, at most 380px wide and never wider than the window, with the mark above the heading and no word added |
| The owner's sign-in, the page for an address with no company, and sign-up | the same card, with no bar, no mark and nothing added inside `main` |
| The owner's home | `PortalHome`'s header stays `header.app-header`, with the company's name, the owner's name and **Sign out** as today, and is given the class `top` beside it and drawn as a bar across the top. The sentence of the balance (`.portal-balance`) is set large, whole, in a card; the activity is a table in a card |

`web/src/pages/statementTables.tsx` is not changed: its tables get their look from the stylesheet. Since `u6` the Statements page draws tables of its own, of the class `sheet`, from `web/src/pages/statementSheets.tsx`. The tables of `statementTables.tsx` and the rules that name `.statement` are those a board packet of version 1 is drawn with, and are as they were.

| Where | The state's text | Pill |
|---|---|---|
| Bills, a vendor's page | To approve, To pay | amber |
| Bills | Paid | green |
| Invoice inbox | New | blue |
| Invoice inbox | To decide | amber |
| Invoice inbox | Needs a person | amber |
| Invoice inbox | Approved | green |
| Invoice inbox | Rejected | grey |
| Invoice inbox | Recorded by hand | green |
| Invoice inbox | Set aside | grey |
| A month | open | blue |
| A month | closed | green |
| Bank | Reconciled | green |
| Trial balance, bank, statements, a packet, the close desk | In balance, Agrees with the books | green, by the stylesheet on `p.in-balance`, with no class added |
| Bank | Not reconciled, Needs reconciling again | amber |
| Owners | Active | green |
| Owners | Disabled, No login | grey |
| Owners | a sentence that begins "Invited" | none |
| Lender questionnaires | New | blue |
| Lender questionnaires | To decide | amber |
| Lender questionnaires | Needs a person | amber |
| Lender questionnaires | Finalized | green |
| Lender questionnaires | an answer's label: Supported | green |
| Lender questionnaires | an answer's label: Needs confirmation | amber |
| Lender questionnaires | an answer's label: Not found | grey |
| Drafted reports | To decide, Needs a person | amber |
| Drafted reports | Made as drafted | green |
| Drafted reports | Not used | grey |
| Agents | a run's state | the pill the table of states gives it |
| Close desk | a condition: Holds | green |
| Close desk | a condition: Stops the close | amber |
| Close desk | To decide, Out of date, Needs a person | amber |
| Close desk | Closed | green |
| Close desk | Not used | grey |
| Close desk | a step: To decide | amber |
| Close desk | a step: Approved | green |
| Close desk | a step: Rejected | grey |
| Associations, the header of an association | No books yet, No month closed, No month open | grey |
| Bills | the sentence "You approved it, so another person pays." | none |
| Audit log, a run's trail | Done, Proposed, Held: over the spend cap | grey |
| Audit log, a run's trail | Refused: turned off for agents, Refused: not allowed, Refused: not valid, Failed | red |
| Today | associations with work waiting | amber |
| Today | associations with nothing waiting | green |
| Today | associations with no books yet | grey |
| Today | a count of associations that is zero | not drawn |
| Today | a count of a kind of work, which is a link | none |
| Work | Not reconciled, Needs reconciling again | amber |
| Lender questionnaires | a source: Source replaced, Changed since the draft | amber |
| Documents | Replaced | grey |
| Vendors, a vendor's page, Bills, the form that records a bill in the invoice inbox | a vendor's standing: No tax form on file, Insurance expired, License expired, Insurance expires within 30 days, License expires within 30 days | amber |
| A vendor's page | In good standing | none: plain words |
| A vendor's page | a certificate or a license: Expired, Expires within 30 days | amber |
| A vendor's page | a certificate, a license or a tax form: In force, Replaced, On file | none: plain words |
| A vendor's page | a year's payments of an association: Reached, Not reached | none: a verdict in plain words, and no state |
| Vendors, a vendor's page | Inactive | grey |
| The side navigation | a count of what waits, which is no state | none: `--primary-ink` on `--primary-tint` |
| Board packets | the line of a draft that waits, which is a sentence | none: `--amber-ink` on `--amber-tint` |
| Board packets | "In the packet", "In part" and "Not in the packet", in the list of what boards commonly review | none: plain words |
| Invoice inbox | the mark of a possible duplicate, which is two words and a sentence | none: `--amber-ink` on `--amber-tint` while its email waits, `--muted` once it is finished |
| Bills, Lender questionnaires, Work | a bill that waits past its due day, a questionnaire that is not finished past its return-by day: Overdue | amber |
| Bills | a bill's terms: Net 15, Due on receipt, and for a day nobody gave, Net 30, the default | none: plain words |
| Agents, an agent's card | a count's label: To decide, Carried out as proposed, Carried out after a change, Rejected, Stopped: a person was needed, Then recorded by hand, Then set aside | none: the words of a count, and no state of one thing |
| Staff | a role: Admin, Manager, Accountant, Read only; and No name set | none: plain words |
| Bank reconciliation | a reconciliation's review: Not reviewed, or Reviewed by a person on a day | none: plain words and a sentence |
| Board packets | a version given to the board or not, ratified or not: a day with its facts, Not given, Not ratified | none: plain words |
| Lender questionnaires | an answer sheet sent or not: a day with its facts, Not sent | none: plain words |
| Board packets, Lender questionnaires | Earlier record | none: plain words at the head of a quiet line |
| Anywhere | any other state | grey |

Blue is `--primary-ink` on `--primary-tint`, green `--green-ink` on `--green-tint`, amber `--amber-ink` on `--amber-tint`, grey `--muted` on `--line-soft`, red `--red` on `--red-tint`. Where a page shows one of these words in another case, the table means that page's own text, which is not changed. Where a page shows the word inside a sentence, there is no pill.

### Small windows and print

- Below 900px the side navigation becomes a bar across the top with the brand, the same links, the email and **Sign out**, and nothing is lost. The tabs of an association scroll sideways in their own row. The header of an association wraps and does not scroll (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`).
- Below 900px the links of **Main** stand in one row that scrolls sideways and shows no scrollbar. The row opens with the marked link wholly in view and moves to it when the address changes; only the row moves, never the page. Where the row goes on past one of its edges, a shade stands at that edge behind the links: `--faint` at the edge, fading to nothing over 12px. At an end of the row there is no shade (amended 2026-11-28 by `docs/specs/c1-agents-in-view-and-small-repairs.md`).
- At 390 by 844, the staff's sign-in, the associations and the owner's home have a document no wider than the window.
- At 390 by 844 the Bills page and the Trial balance page have a document no wider than the window, also with a confirmation open and with an account's entries open, and their tables scroll inside their cards (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`).
- At 390 by 844 the Audit log, the Agents page and Today have a document no wider than the window, and the Audit log's table scrolls inside its card.
- At 390 by 844 the Bank page and the Statements page have a document no wider than the window. The balance sheet with its funds side by side scrolls inside its card, and the tabs of the statements wrap and do not scroll.
- At 390 by 844 Today in its groups, Work, the invoice inbox with an email open, the lender questionnaires with their form open and the Board packets page with its form open have a document no wider than the window (amended 2026-11-29 by `docs/specs/u4-what-waits-first.md`).
- At 390 by 844 the list of the vendors and a vendor's page have a document no wider than the window, also with a form open, and the tables of a vendor's records scroll inside their cards (amended 2026-11-29 by `docs/specs/v2-vendor-records.md`).
- At 390 by 844 the Audit log with its column **What**, the inbox with its seven columns and the Agents page with its column **Detail** have a document no wider than the window, and their tables scroll inside their cards. The row of the side links holds the marked link in view with the counts drawn (amended 2026-11-29 by `docs/specs/u5-rows-that-name-the-thing.md`).
- At 390 by 844 the check register, the general ledger and the Board packets page with its list have a document no wider than the window. A table of the two reports scrolls inside its fund's section, the list's table stands in a card, and the six tabs of the statements wrap (amended by `docs/specs/b1-the-boards-monthly-list.md`).
- At 390 by 844 the invoice inbox with the form that records a bill open has a document no wider than the window, and the email stands above the form (amended 2026-11-29 by `docs/specs/i2-a-next-step-in-the-inbox.md`).
- At 1440 by 960 the Bills table with a due day and a mark in each row is no wider than its card, and at 390 by 844 the Bills page, the Lender questionnaires page and Work have a document no wider than the window (amended 2026-11-29 by `docs/specs/w1-when-it-is-due.md`).
- At 390 by 844 the Staff page, also with its form open, the Audit log with its five filters and the Agents page with its cards, which stand one under another, have a document no wider than the window, and the row of the side links holds nine links (amended 2026-11-30 by `docs/specs/n1-names-and-records.md`).
- At 390 by 844 the Bank page with its confirmation open, the Board packets page with a form of a record open and a finalized questionnaire with the form of its record open have a document no wider than the window, which a browser test holds, and at 1440 by 960 the table of the packets is no wider than its card. An answer sheet prints with its preparer's block and without the record that it was sent, and a packet prints as it did (amended 2026-11-30 by `docs/specs/r1-who-checked-and-what-was-sent.md`).
- At 390 by 844 the Inspections page, as a round with a photograph open, as the violations with one open and its notice form open, and as the rules, has a document no wider than the window, and the last of the nine tabs can be brought wholly into view: one pixel stands after the last tab. At 1440 by 960 a list's table stays inside its card beside the photograph or the violation that is open. A notice's letter prints with its picture and without the page's title, its views and its Print button. A browser test holds each (amended 2026-11-30 by `docs/specs/m4-7-1-inspections.md`).
- Every link, button, field and select shows where the keyboard is, with an outline in `--primary`. A tab that was pressed with a pointer gives the keyboard's place up, so no outline stays on it; a tab reached with the keyboard keeps its outline.
- In print: `header.app-header` and `nav` named **Association** are not shown; of the header of an association the name alone is printed, and on a board packet's page nothing of it; `main` is as wide as the paper; a card has no shadow, no ground, no border and no round corners; the page has no washes; and nothing scrolls: every element that scrolls sideways on screen, a packet's `section` among them, has `overflow: visible`, so that a wide table is not cut off (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`). The rules that hide the page links, the Print button and the notice of a newer version, and that begin a section on a page of its own, do what they do today. A printed packet differs from today's only in its type, its colours and its width.
- A trial balance on paper holds its groups, their subtotals and each fund's totals. An account's entries are not printed, nor the links to the month before and after; the month's field is drawn as its words; and an account's name is drawn as words, not as a button (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`).
- A statement on paper is the association's name, the statement's heading with its lines, and its tables with their rules. The page's title, the tabs of the statements, the links to the month before and after, the month's field and the month's pill are not printed. A table's heading row is printed on each page it runs over, and its row of totals once, at its end.
- A check register and a general ledger on paper are a statement on paper. The row of the button "Download CSV" is printed on no page (amended by `docs/specs/b1-the-boards-monthly-list.md`).

### Photographs of the look

`web/e2e/zz-look.spec.ts` photographs, at 1440 by 960, fourteen screens into `var/look/` at the top of the repository, as `01-…png` to `14-…png`, overwriting what is there:

1. the staff's sign-in, signed out;
2. to 13., signed in as the admin: the associations; of `assoc-001` the trial balance, bills, bank, statements, packets, the packet of the list's first row, owners, documents and the document of the list's first row; the audit log; and the invoice inbox with the email whose status is **Approved** open, so that the agent's coding shows;
14. the owner's home, with every request to `/api/portal/` answered by the test itself (`page.route`), with made-up values written in the test.

It checks no more than that each shows its heading. Its name puts it after the files that change the world, and it issues no command. Every other new Playwright file of this piece is named `zz-…` too and issues no command. One later file is the exception: the close desk's own browser file, `web/e2e-close/close-desk.spec.ts`, is not named `zz-…`, runs alone after all the others, issues commands, and writes two photographs, `28-close-desk-waiting` and `29-close-desk-closed`. No Compose file is changed.

More photographs came with later pieces. On `main`, `zz-look.spec.ts` writes twenty-three, `01` to `23`; the repairs piece adds `24` to `27`; and the close desk's own file writes `28` and `29` (amended 2026-11-28 by `docs/specs/m4-5-1-close-desk.md`, as are the eight tabs and the eleven routes above). The association in view has `zz-look.spec.ts` write `30` to `33`, and `02`, `05` to `11` and `23` show its changes (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`). The Bills and Trial balance piece has `zz-look.spec.ts` write `34` to `37`, and `03`, `04` and `09` show its changes (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`). The shared words piece has `zz-look.spec.ts` write `38` to `41` and take its photographs in the zone of Los Angeles, and `04`, `07`, `09` to `13` and `15` to `25` show its changes. The money pages have `zz-look.spec.ts` write `42` to `47`, and `05`, `06`, `32` and `33` show their changes. What waits first has `zz-look.spec.ts` write `51` to `55`, and `07`, `12`, `13`, `15`, `16`, `19`, `20`, `26`, `27` and `38` to `41` show its changes (amended 2026-11-29 by `docs/specs/u4-what-waits-first.md`). The vendor records have `zz-look.spec.ts` write `48` to `50`, and `04`, `21` and `22` show their changes (amended 2026-11-29 by `docs/specs/v2-vendor-records.md`). Rows that name the thing has `zz-look.spec.ts` write `56` to `61`, and `07`, `12`, `13`, `16`, `17`, `38` to `41` and `52` show its changes (amended 2026-11-29 by `docs/specs/u5-rows-that-name-the-thing.md`). The board's monthly list has `zz-look.spec.ts` write `62` to `67`, and `03`, `06` and `07` show its changes (amended by `docs/specs/b1-the-boards-monthly-list.md`). A next step in the inbox has `zz-look.spec.ts` write `68` to `71`, and `13`, `40`, `52`, `55` and `57` show its changes (amended 2026-11-29 by `docs/specs/i2-a-next-step-in-the-inbox.md`). The due days have `zz-look.spec.ts` write `72` to `79`, with the browser's clock set (amended 2026-11-29 by `docs/specs/w1-when-it-is-due.md`). Names and records has `zz-look.spec.ts` write `80` to `85`, and every photograph of a staff page shows the person's name in the side navigation and the link **Staff** (amended 2026-11-30 by `docs/specs/n1-names-and-records.md`). Who checked and what was sent has `zz-look.spec.ts` write `86` to `92`, and `05`, `07`, `20`, `42`, `46`, `54`, `59`, `65` and `67` show its changes (amended 2026-11-30 by `docs/specs/r1-who-checked-and-what-was-sent.md`). Inspections by hand has `zz-look.spec.ts` write `93` to `101`, and every photograph of a page of an association shows the ninth tab, **Inspections** (amended 2026-11-30 by `docs/specs/m4-7-1-inspections.md`). The agent that reads the photographs has its own browser file, `web/e2e-inspections/photograph-reading.spec.ts`, write `102` to `105`, after the readings of its round are in, and `93`, `94`, `97` and `101` show its changes (amended 2026-12-01 by `docs/specs/m4-7-2-photograph-reading.md`). Owners' emails answered by hand has its own browser file, `web/e2e-owner-emails/owner-emails.spec.ts`, write `106` to `108`, after the world's owners' emails are loaded, and every photograph of a staff page shows the tenth link of the side navigation, **Owner emails** (amended 2026-12-01 by `docs/specs/m4-2-1-owner-emails.md`). The look's file writes a hundredth photograph, `109`, the owner's page of where the assessments go, drawn from made-up values, and `14`, the owner's home, shows its one link to that page (amended 2026-12-01 by `docs/specs/m3-4-where-the-assessments-go.md`). The look's file writes two more, `110`, a vendor's page of its invoices, drawn from made-up values, and `111`, the staff's page of a vendor with its card **Portal access** (amended 2026-12-02 by `docs/specs/m3-5-a-vendors-own-view.md`). Three more kinds' own file, `web/e2e-kinds/three-more-kinds.spec.ts`, writes four, `112`, the Rules view with its six kinds, `113`, the round of May, `114`, a photograph with two proposed findings, and `115`, a notice about mildew (amended 2026-12-02 by `docs/specs/m4-7-3-three-more-kinds.md`). The Owner reply agent's own file, `web/e2e-owner-replies/owner-reply-drafts.spec.ts`, writes three, `116`, the owners' emails once the agent has drafted, `117`, a drafted reply in an open email with its form, and `118`, the Agents page with the agent's card and its runs (amended 2026-12-02 by `docs/specs/m4-2-2-owner-reply-agent.md`). A violation that is followed has its own browser file, `web/e2e-violations/proposed-notice.spec.ts`, write one, `119`, a violation's pane with its proposed notice, the letter as it would be made and the picture last seen, after a worker has followed the violations of the loaded world (amended 2026-12-03 by `docs/specs/s3-a-violation-followed.md`).

### What the founder should see

After `make check`, at `http://localhost:<HA_WEB_PORT>`: sign-in as one card; then the associations in a card, with the navigation at the left and **Associations** filled; a trial balance of Taylor Homeowners Association with the eight tabs and **Trial balance** marked, each fund in a card; the invoice inbox with the agent's coding as a list with ticks. The photographs are in `var/look/`.

## Acceptance Criteria

- **D1-1.** Each of the thirteen staff routes that draws a page but `/signin` is drawn inside the shell. The `main` the shell draws is held to no width on screen or in print; `main.signin` is the card.
- **D1-2.** `header.app-header` of the staff's shell holds `span.brand`, `nav` named **Main** with the three links and their addresses, `span.who` and **Sign out**. On `/associations`, on each of the eleven routes of an association, on `/invoices` and on `/audit`, exactly one of the three links has `aria-current="page"`, and it is the one this spec names.
- **D1-3.** On each of the eleven routes under `/associations/:associationId/`, `nav` named **Association** holds the eight links in order with that association's addresses, exactly one has `aria-current="page"`, and it is the one this spec names. On `/associations`, `/invoices` and `/audit` there is no such `nav`. It is outside `main`.
- **D1-4.** The shell asks the server two things and no other: on a page of an association the header's one request, and the count of what waits, once when it is drawn and once more after a command, or a run of commands, of a page that changes what waits (amended 2026-11-29 by `docs/specs/u5-rows-that-name-the-thing.md`). A test draws `<App />` at `/associations` and at a trial balance, and the requests made are exactly those the same test lists from the commit the branch was cut from: for the session and its token, for the page's own data and, at a trial balance, for the header (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`).
- **D1-5.** The stylesheet's first block names the values of the table, with those values or darker inks that the choices record. Outside that block the stylesheet writes no colour, as "The values" defines one.
- **D1-6.** Each pair listed under "The values" has a contrast of at least 4.5 to 1, worked out from the stylesheet's own values.
- **D1-7.** `web/index.html` and the stylesheet name no other origin: no `@import`, no `url(` but a `data:` one, no `<link>` or `<script>` to another host. No font, image or icon file is added to `web/`.
- **D1-8.** `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` are as they were.
- **D1-9.** In print, a packet shows no `header.app-header` and no `nav` named **Association**, `main` is as wide as the page, a `section` of the packet has a computed `overflow-x` of `visible`, and everything `e2e/board-packet.spec.ts` checks today still holds.
- **D1-10.** At 390 by 844, the staff's sign-in, the associations and the owner's home (its requests answered by the test) have `document.documentElement.scrollWidth` no greater than the window's width, and on the associations the three links of **Main** are visible.
- **D1-11.** Every existing Vitest and Playwright test passes. An existing test is changed only as rule 3 allows, and each change is listed.
- **D1-12.** No word is added: for each of the five pages `Associations`, `TrialBalance`, `Bills`, `InvoiceInbox` and `PortalHome`, a test draws the app at the page's address, as the tests that draw `<App />` do, and the owner's home as `PortalApp.test.tsx` draws it, and finds the text of `main` equal to what it is on the commit the branch was cut from, written out in the test. The lender questionnaire's branch adds a link to the associations; whoever merges the two brings that test's text up to date. The words of `Associations` are since those `docs/specs/u1-the-association-in-view.md` gives them (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`). The words of `TrialBalance` and `Bills` are since those `docs/specs/u2-bills-and-trial-balance.md` gives them (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`). The words of `Bills` and `InvoiceInbox` are since those `docs/specs/u3-one-set-of-words.md` gives them. Since `u6` the same test holds the words of `Bank` and `Statements`, as `docs/specs/u6-money-pages.md` gives them. The words of `InvoiceInbox` are since those `docs/specs/u4-what-waits-first.md` gives them (amended 2026-11-29 by `docs/specs/u4-what-waits-first.md`). They are since those `docs/specs/u5-rows-that-name-the-thing.md` gives them. And since those `docs/specs/i2-a-next-step-in-the-inbox.md` gives them. The words of `TrialBalance` and of `Statements` gain those `docs/specs/b1-the-boards-monthly-list.md` gives them, and a test of its own holds the two new tabs (amended by `docs/specs/b1-the-boards-monthly-list.md`). The words of `Bills` are since those `docs/specs/w1-when-it-is-due.md` gives them.
- **D1-13.** `web/e2e/zz-look.spec.ts` passes and leaves its photographs in `var/look/`: fourteen when this piece was built, twenty-three on `main` today, and twenty-seven with the repairs piece. The close desk's own browser file leaves `28` and `29`. `u1` adds `30` to `33` (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`).
- **D1-14.** `make check` exits 0 from a clean state, and `make check-prod` exits 0 from the same commit with a clean working tree.
- **D1-15.** Nothing under `server/`, `db/`, `scripts/` or `docs/hosting/`, no Compose file, no `Dockerfile`, the `Makefile`, `web/openapi.json`, `web/src/api/`, `web/src/pages/statementTables.tsx` and `web/src/pages/board-packet-v1.sample.json` is changed.

## Testing Plan

- Vitest, in new files: the shell at every route (D1-2, D1-3, D1-4); the stylesheet read as text (D1-5, D1-7), with the values taken from it for the contrast test (D1-6); the text of `main` (D1-12); the owner's header and the pills' classes.
- Playwright, in new files named `zz-…`: the navigation by the side links and by the tabs, through the whole app; print (D1-9); the small window (D1-10); the photographs (D1-13).
- The existing tests, unchanged but for rule 3.
- Deliberate breaks, at least twelve, one at a time, each caught by a test and put back: among them a tab with a wrong address, the wrong tab marked on one packet, two links marked in **Main**, a colour written outside the first block, a contrast below 4.5, an `@import` of a font, the tabs shown in print, a request made by the shell, a word added to a page, the tabs put inside `main`, and `<main>` held to a width again.

## Shared files this piece may change

| Path | What may change |
|---|---|
| `web/src/styles.css` | all of it |
| `web/src/App.tsx` | `signedInPage` and its imports. The `<Routes>` block keeps every `<Route>` as it is and in its order, so that a route another branch adds merges without a conflict |
| the files of `web/src/portal/` | class names, and markup around what a page shows |
| `web/src/pages/*.tsx` but `statementTables.tsx` | class names, and markup around what a page shows |
| the test files that exist under `web/e2e/` and `web/src/` | only as rule 3 allows |
| new files under `web/src/` and `web/e2e/` | the shell, its mark and icons, the new tests |
| `docs/progress/d1-look.md`, `docs/decision-logs/0039-d1-look-choices.md` | new |

Nothing else. `CLAUDE.md` is not the agent's to change: the text proposed for it goes in the progress file.

## Rules for this piece, on top of the parent's

1. Nothing a screen does changes. No endpoint, request, command, route address, heading, label, button name or other word is added, removed or reworded, but for the two `nav` elements and their links.
2. The stylesheet first. A page's markup changes only where the stylesheet cannot give the look. A class name, an element or an order that an existing test reads is kept, and `p.page-links` and `section.board-packet` keep those classes alone.
3. An existing test is changed in one way only: where it finds links in the whole page, by a name or all of them, and the shell now has links there too, the query is narrowed to where the test meant to look: to `main`, or to a `nav` by its name. What the test then checks is what it checked before. The tests of the table under "Current State" are the ones expected; each change is listed with its file, its line and its reason. Any other change to an existing test is a reason to stop and report.
4. No dependency is added, in Node or Python. No font, image or icon file. Icons and the mark are SVG written in the code, drawn for this product.
5. Nothing the server sends is set as HTML.
6. Nothing is copied from another product: not a mark, a name, a sentence, a picture or a stylesheet. The agent does not open another product's pages for this piece.
7. A choice the spec leaves open about how something looks is made as the drawing shows it, within "No text is added", and recorded in `docs/decision-logs/0039-d1-look-choices.md`.

## Known limits accepted for this piece

- The app is plainer than the drawing wherever the drawing shows words or counts the app does not have. They are listed under "No text is added".
- The page of the lender questionnaire is on another branch and is not restyled here. The founder's session gives it the look when the two are merged.
- Until `u1` the association's name stood nowhere above the tabs. It now stands in the header of an association, which asks the server for it (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`).
- Until `u1` and `u2` a page of an association had its own links under its title beside the tabs, and the associations page its links beside the side navigation. A packet keeps its link back to **Board packets**, and a vendor's page keeps its link back to **Vendors**. Until `u4` the audit log, the invoice inbox and the lender questionnaires each had a link to the associations under their title (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md` and 2026-11-29 by `docs/specs/u4-what-waits-first.md`).
- A state inside a sentence has no pill, and the owner's balance is a sentence set large, not a figure set apart.
- A packet of `content_version` 1 on screen takes its new look from the stylesheet. Its content and its tables are as they were.
- There is still no icon for the browser's tab.
- The look is judged by eye, from the photographs against the drawing, by the founder's session and the founder. No test compares pictures.

## Rollback Plan

The piece is one merge of files under `web/` and `docs/`. Reverting the merge commit brings the old look back; no data and no migration is involved.

## Out of Scope

A dashboard, counts, charts, a page of an agent's activity, a board of all associations, search across the product, a dark look, a setting for the look, an icon for the browser's tab, any new text and any new screen.

## Related

`docs/design/look.html`, `docs/decision-logs/0038-the-look-of-the-screens.md`, `CLAUDE.md` (the clean-room rule, packet rule 2, hosting rule 7), `docs/specs/m3-2-board-packet.md` (print), `docs/specs/m3-1-owner-portal.md`, `docs/specs/h1-demo-hosting.md` (`make check-prod`).
