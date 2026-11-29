# Screens piece 1: the association in view

Every page of an association says which association it is, in one header above the tabs, with a way to change to another and stay on the same tab. The list of associations says what waits and how the books stand, in place of the same seven links on every row, and can be searched and sorted. A tab keeps no box around it after a click, and the lines of links that repeat the tabs or the side navigation go, but for a packet's way back to its list. The server gains two readings. The piece reads: it adds no table, no column, no command, no migration and no audit entry.

Shared conventions: `docs/specs/m1-ledger.md`, `docs/specs/m0-foundations.md`, `docs/specs/d1-look-of-the-screens.md` and `docs/specs/m2-2-work-in-view.md`. Branch: `u1-the-association-in-view`, cut from the commit of `main` that holds this spec, decision log `0055` and the repairs piece (`docs/specs/c1-agents-in-view-and-small-repairs.md`), which merges first. The look rules and the work rules of `CLAUDE.md` bind this piece. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own and no API key. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

A sibling piece, `docs/specs/u2-bills-and-trial-balance.md`, is built at the same time on its own branch and owns the bodies of the Bills page and the Trial balance page. The close desk (`docs/specs/m4-5-1-close-desk.md`) merges later. "Where this piece meets the others" says what each leaves alone and who joins what.

## Context

On 2026-11-28 the founder looked at three screens of the hosted demo, the list of associations, a trial balance and the bills of an association, and chose five improvements, built as two pieces side by side (`docs/decision-logs/0055`). This is the first piece.

What a person meets today. On a page of an association nothing above the page says which association it is: the Bills page names it nowhere, and the trial balance in a small line under its title. The list of associations is fifty rows of the same seven links, which the tabs give once inside. Its names are not links, nothing says what needs attention, it cannot be searched or sorted, and a line under its title repeats three links of the side navigation. A box stays around a tab after it was clicked with a mouse.

Who it is for: a manager who looks after many associations, and who must see at once where they are and where to go next. The design comes from what these screens lack, and from nothing of another product (the clean-room rule).

## Current State

Read on `main` at `beb450b`; `c2e8c77`, which is `main` today, changes text only since. Line numbers are of `beb450b`. The repairs piece moves lines in the files "What `c1` will have changed" names; the builder finds each place by what it holds. Where the code differs, the code wins and the builder reports the difference.

- **The shell.** `Shell` (`web/src/shell/Shell.tsx:78-140`) draws the side navigation and, in `div.shell-content`, the tabs and then `main` (`:119-137`). It reads the association and its page from the address with `associationPlace` (`:68-76`) and asks the server nothing; its head comment says the name is "not in the tabs" (`:1-5`). `TABS` holds seven tabs and is not exported (`:48-56`). Ten routes are under `/associations/:associationId/` (`web/src/App.tsx:75-115`). A packet, the drafted reports and a document have the tab of their list, because the tab is read from the third part of the address.
- **The list.** `web/src/pages/Associations.tsx` asks `GET /api/associations` fifty at a time, with "Load more" (`:5`, `:12-14`, `:138-147`). Under its title stand three links, **Audit log**, **Invoice inbox** and **Lender questionnaires** (`:26-32`), which the side navigation has (`Shell.tsx:27-40`). Its columns are Name, Kind, State, Units, Ledger, People and Records (`:61-69`). The name is text (`:75`), and the last three cells hold seven links, one to each tab's page (`:81-132`). The endpoint gives `id`, `name`, `kind`, `state` and `unit_count`, by name and then id, with a cursor (`server/tenancy/api.py:60-84`); `server/tenancy/` is the founder's. The lender questionnaires' form asks the same endpoint for its associations (`web/src/pages/Questionnaires.tsx:1115`).
- **What waits is already worked out.** `tally(scope)` counts every association's work items by kind and gives its latest closed month (`server/work/items.py:532-559`). An invoice email has no association (`:236`), so an association's items are of six of the seven kinds. `GET /api/work/board` sends them (`server/work/api.py:151-181`), and the Today page words them "25 waiting", "No books yet" and "Closed through 2025-02", each square a link to `/work?association_id=<id>` (`web/src/pages/Today.tsx:51-59`, `:141`, `:148-150`). An association's earliest open month and latest closed month have one rule, `_one_month_each` (`items.py:353-362`), which `_books` calls (`:403-404`). The earliest open month is sent only as the `period` of a `month_to_close` item, when the month looks ready to close (`:454-477`). A bill's status and whether a reconciliation is current come from `server/ledger/status.py`. No count and no month of `tally` comes from a `created_at`, an audit entry or a date of today. `server/work/tests/test_access.py:180` holds the board to a number of queries that does not grow with the associations.
- **Cash.** A ledger has one account with the role `operating_cash` and one with `reserve_cash` (`CASH_ROLES`, `server/ledger/cash.py:17`). The close stores every account's closing balance of the month in `period_balance` (`server/ledger/models.py:403-447`, written at `server/ledger/commands/close_period.py:207`), and nothing posts into a closed month. Only two verify commands read that table. The trial balance works a month's closing balance out from the journal (`server/ledger/api.py:164-186`). A figure above `MAX_SAFE_CENTS` is not sent (`:36`, `:293-296`).
- **Reading needs a staff session and no role**: `auth=StaffSessionAuth()` sets the company and the fence does the rest. The board answers each of the four roles.
- **The outline.** One rule draws an outline on a link, a button, a field and a select, and only under `:focus-visible` (`web/src/styles.css:105-112`, held by `web/src/styles.test.ts:407`). No rule draws one on a tab under `:focus`. A tab is a link (`Shell.tsx:124-132`) and keeps the keyboard's place after a click. By these rules a click alone draws no outline in a browser that follows `:focus-visible`, and the outline appears on the clicked tab once a key is pressed. The founder's own screenshot shows the box, and a screenshot is taken with keys, so the box is taken to be this outline. That was read, not tried in a browser. A link of the side navigation is a link under the same rule.
- **A line of links and a line with the name, page by page.**

  | Page | Links under the title | The name as a line of its own |
  |---|---|---|
  | Bank | Associations, Trial balance, Bills (`Bank.tsx:296-304`) | `h2.association-name` (`:337`) |
  | Statements | Associations (`Statements.tsx:141-143`) | `h2.association-name` (`:165`) |
  | Packets | Associations, Drafted reports (`BoardPackets.tsx:327-333`) | `h2.association-name` (`:371`) |
  | Drafted reports | Associations, Packets (`BoardReports.tsx:573-577`) | `h2.association-name` (`:605`) |
  | A packet | Associations, Packets (`BoardPacket.tsx:328-332`) | none; the cover's `h1` is the name the packet saved (`:67`) |
  | Owners | Associations (`Owners.tsx:401-403`) | none |
  | Documents, and a document | Associations (`Documents.tsx:214-216`) | `h2.association-name` (`:241`) |
  | Trial balance, Bills | the sibling's (`TrialBalance.tsx:161-163`, `Bills.tsx:418-424`) | the trial balance has one (`:187`); the bills have none |

  **Drafted reports** is the one link that neither the tabs nor the side navigation has.
- **A month in words.** `monthInWords` writes `2025-02` as "February 2025" (`web/src/pages/packetText.ts:34`). The packets and the drafted reports use it, and the sibling's two pages will. The Today page writes a month as it is stored.
- **Paper.** In the block for paper `header.app-header` and `nav.tabs` are not shown on any page (`styles.css:2305`), and of a board packet its links are hidden (`:2399`).
- **What the tests hold.** `web/src/look.test.tsx:41-96` holds the list's whole text. Fifteen Vitest files answer `GET /api/associations` for the list, and the test files of six pages read a row's links. Ten browser files enter an association by a link of its row, and four more through `associationPath`, which reads the address from the row's **Trial balance** link (`web/e2e/zz-staff.ts:35-46`). `web/e2e/smoke.spec.ts:35`, which `make check-prod` runs, follows the list's link **Audit log**. Seven browser lines find a month's state by the exact text "Closed" or "Open" anywhere in the page: `bank.spec.ts:84` and `:115`, `statements.spec.ts:138`, `board-report.spec.ts:98`, and `trial-balance.spec.ts:49`, `:71` and `:72`.
- **The photographs.** `web/e2e/zz-look.spec.ts` writes twenty-three, by its list `NAMES` (`:24-48`), and its last test holds the list (`:326-331`).
- **What `c1` will have changed.** `Shell.tsx` gains `rowPositionFor` and moves the row of **Main** to the marked link, and a test (C1-14) reads its source for the words `scrollIntoView` and `focus`, which it may not hold. `Shell.test.tsx` holds twenty-one rows in `ROUTES` and a test that holds them to the routes of `App.tsx`. `zz-look.spec.ts` writes `24` to `27`. `styles.css` gains the row's backgrounds in the block for windows under 900px, and `styles.test.ts` one pair. `server/work/` gains two targets.
- **What `make check` leaves.** Fifty associations. `assoc-001`, Taylor Homeowners Association, an HOA of 272 units, alone has books: January and February 2025 closed, March open, and 25 items waiting, 1 bill to approve and 24 to pay (`web/e2e/zz-work.spec.ts:80`, `:119-120`).

## Proposed Change

### 1. Two readings

Both are in `server/work/api.py`, on the router it has. Each needs a staff session and no role, runs inside the company's fence and filters by nothing of its own to keep companies apart. Each reads. Neither writes a row or an audit entry or takes a lock.

**`GET /api/work/associations/{association_id}`**, for the header: 200 `AssociationInViewOut`, with `id`, `name`, `kind`, `unit_count`, `closed_through` and `open_from`. 404 with `{"detail": "not found"}` for an id that is no association of the company, 422 for an id that is no id, 401 with no session. At most three statements name `association`, `unit` or `ledger_period`, whatever the company holds.

**`GET /api/work/associations`**, for the list: 200 `{items}`, every association of the company by name and then id, in one answer with no cursor, as the board sends them. An item is the header's six fields and four more.

| Field | What it is | Where it comes from |
|---|---|---|
| `id`, `name`, `kind`, `state`, `unit_count` | as `GET /api/associations` gives them | the association's row and the number of its units |
| `closed_through`, `open_from` | the latest closed month and the earliest open month, sent as `YYYY-MM`, each null where there is none. With neither, the association has no books | `book_months(scope)`, a new public function of `server/work/items.py` made of `_one_month_each`. `_books` takes its two months from it, so the board, the queue, the header and the list read one rule |
| `waiting` | the number of work items of the association, of the six kinds an association can have: an invoice email belongs to none | `tally`, for every association and no item of none. It is the `waiting` of the board |
| `operating_cash_cents`, `reserve_cash_cents` | the closing balance of the fund's cash account at the end of the month `closed_through`, signed, positive for a debit. Null with no closed month | `period_balance.closing_cents`, for the account whose role `CASH_ROLES` names. One statement for every association, in a new function of `server/ledger/balances.py` that is given the closed months |

- Cash is read where the close stored it and is not summed again from the journal. It is the figure the trial balance of that month closes with, and it does not move while a later month is worked. U1-3 holds it to the trial balance.
- Every figure is worked out from stored months, statuses and amounts. No figure and no order of an answer comes from a `created_at`, an audit entry or a date of today, so a replayed world reads the same on any day.
- The list asks the database a number of times that does not grow with the associations. As for the board, the books' figures are read once for each reconciled statement of an open month, and for no other (work rule 6).
- The list answers 500 with `{"detail": "figure too large"}` when a cash figure's size is above `MAX_SAFE_CENTS`.
- How the functions are cut is the builder's, within this: `tally` and `queue` answer what they answer and ask as often as they do, and no status or month is worked out a second time.

### 2. The header of an association

A component of its own, `web/src/shell/AssociationHeader.tsx`. `Shell` draws it on every address for which `associationPlace` gives an association, as the first thing in `div.shell-content`: above the tabs, outside `main` and outside `header.app-header`. It is a `section.association-header` with the accessible name "Association in view", which is not drawn, so that a person can go to it as a region. The shell's own code still asks nothing.

Look rule 4 of `CLAUDE.md` says that the shell asks the server nothing: this piece departs from that clause by decision `0055`, and since the build may not change `CLAUDE.md`, the founder's session puts the changed sentence, given under "Text proposed for `CLAUDE.md`", into it in the commit that records the merge.

```
Taylor Homeowners Association  [HOA]  272 units  Closed through February 2025  Open from March 2025     Change association
Trial balance   Bills   Bank   Statements   Packets   Owners   Documents
```

| The answer | The header holds, in this order |
|---|---|
| on its way | "Loading the association…", then the link |
| 200 | the name, a heading of level 2; the kind, the grey pill the list has, with the server's text; "272 units", or "1 unit"; the books; the link |
| 404 or 422 | "No such association.", then the link |
| any other failure | "Could not load the association." and a button "Try again", which asks again; then the link. It is no alert: the tabs and the page work without it |

The books: "Closed through February 2025" and "Open from March 2025". The month is written in words by `monthInWords` of `web/src/pages/packetText.ts`, as the sibling's pages write theirs. Each of the two phrases is the whole text of one element, with no element inside it. Where there is no closed month, the grey pill "No month closed" stands in the first's place; where no open month, the grey pill "No month open" in the second's; with neither, the one grey pill "No books yet". So no element of the header has "Closed" or "Open" as its whole text, and the seven browser lines that find a month's state by that exact text do not meet the header and are not changed.

The name is a heading of level 2. It stands before the page's own heading of level 1, inside the region, so that a person who moves by headings or by regions finds it. Nothing the server sends is set as HTML.

**The request.** The header asks `GET /api/work/associations/{association_id}` when an association is entered, and not again while a person moves between its tabs. When the association in the address changes it asks for the new one, and shows no other association's name meanwhile. It keeps no answer as fresh: when a person leaves for the list or for another place and enters the association again, it asks again. The module exports the query's key, `associationHeaderKey(associationId)`. A page that closes or opens a month invalidates that key after its command. No page on `main` does either.

**Change association** is a link to `/associations?tab=<segment>`, where the segment is the one the tabs are marked by. The list then opens that tab of the association a person chooses (part 3). So "the same tab" is the tab's own page: from a packet or the drafted reports it is the other association's Packets, and from a document its Documents. No id, month, bank account, filter or search is carried. It is a link, so the keyboard reaches it with Tab and follows it with Enter, and it has the outline of every link. It was chosen over a select of fifty names: the list can be searched, shows what waits where, needs no second reading of every name, and grows with the firm.

### 3. The list of associations

The page asks `GET /api/work/associations` once and no longer asks `GET /api/associations`. "Load more" goes: the answer holds every association. The line of three links goes.

| Column | A cell holds |
|---|---|
| **Name** | the name, a link to `/associations/<id>/trial-balance`, the page a row's first link leads to today |
| **Kind**, **State**, **Units** | as today |
| **Waiting** | the number. Above zero it is a link to `/work?association_id=<id>`; zero is the text `0` |
| **Closed through** | the month in words, "February 2025"; or the grey pill "No month closed"; or, with no books, the grey pill "No books yet" |
| **Operating cash**, **Reserve cash** | the amount, written with `amountText` (`web/src/pages/packetText.ts:53`), so that a zero is `0.00`; empty with no closed month |

The table stands in a `div.table-card`, and a row holds no other link. Under the table stands the note on cash: "Operating cash and reserve cash are the balances at the end of the month the books are closed through."

**What stands when.** While the list loads, when it fails and when the company has no association, the page holds its title and the words it has today for that state, and nothing else: no field, no sentence and no note. With at least one association it holds, in this order: the title; the sentence of "From the header", when the address names a tab; the search field; the table, or "No association matches." in its place; and, under a table, the note on cash. The sentence and the note are quiet lines of one new class, `p.list-note`, 13px in `--muted`. `p.run-note` is not reused: its margins are those of its own place.

**From the header.** With `?tab=` naming the segment of one of the shell's `TABS`, which the shell now exports, each name leads to that tab of its association, and under the title stands "Choose an association to open its Bank page.", with the tab's own words. Any other `tab` is read as none.

**Search.** A field labelled "Search associations", of at most 100 characters, in a `div.filters`. The address holds the text as it is typed, as `?q=`, spaces at its ends included, so that a space can be typed; it is left out when the field is empty. For the comparison alone the text's ends are trimmed and both sides are put in lower case, and a row is shown when its name holds the whole text as one piece. So "taylor home" finds Taylor Homeowners Association and "home taylor" finds nothing, and a text of spaces alone shows every row. When none matches: "No association matches."

**Sorting.** Each heading is a button named by its words. A column has a first direction: A to Z for Name, Kind and State; oldest month first for Closed through, which is sorted by the month and not by its words; largest first for Units, Waiting, Operating cash and Reserve cash. A press on a heading that is not the sorted one sorts by it in its first direction, and a press on the sorted one reverses it. The choice is kept in the address as `?sort=` (`name`, `kind`, `state`, `units`, `waiting`, `closed`, `operating`, `reserve`) and `?dir=` (`asc`, `desc`).

At rest, with no `sort` in the address, the rows stand in the server's order, by name and then id. That is Name, A to Z, so **Name** then carries `aria-sort="ascending"` and the arrow, and the first press on it sorts Z to A. A press that brings Name back to A to Z leaves neither `sort` nor `dir` in the address. A `sort` with no `dir`, or with a `dir` that is neither of the two, takes the column's first direction. A `dir` with no `sort`, and a `sort` that is none of the eight, are read as nothing.

Rows with equal values keep the server's order, and a row with no value in the column comes last in both directions. The sorted column's heading, and no other, has `aria-sort` and a small arrow, SVG in the code and hidden from assistive technology (look rule 3). Searching, sorting and `tab` keep each other in the address. The address is replaced, not added to, as the text or the order changes: the browser's Back leaves the list, and a person who comes back to it finds the search and the order it had.

**In the browser.** The answer holds every association, fifty today, so a search or a sort asks the server nothing.

### 4. A tab after a click

The build begins here, with the browser test of U1-18: a click on a tab, a press of Shift, which is a modifier key as a screenshot's keys are, and a look at the tab's outline. Run on the code as the branch is cut, that test must fail, because the outline is drawn. Then this part is built.

A tab that was pressed with a pointer gives the keyboard's place up: on a click whose `detail` is above zero the tab calls `blur()` on itself. A tab reached with the keyboard and pressed with Enter, whose click has `detail` 0, keeps the keyboard's place and its outline. The style sheet's rule is not changed. `c1`'s test reads the source of `Shell.tsx` for the word `focus`: this piece's lines there, comments included, do not hold it. The links of the side navigation are not changed.

If the test does not fail on the code as it is, this part is dropped. `Shell.tsx` then gains no handler for a click, U1-13 is not asked for, U1-18 stays as the test that passed, the founder's session does not add the sentence of amendment 4 about a tab, and the build reports it, with what the same test finds for a letter key.

### 5. The lines that go, page by page

| Page | The line of links | The line with the name |
|---|---|---|
| Bank, Statements, Documents and a document | goes | goes |
| Owners | goes | has none |
| Packets | holds **Drafted reports** alone | goes |
| Drafted reports | goes; the tab **Packets** leads back | goes |
| A packet | holds **Packets** alone. A packet is read on its own and printed, and this link leads back to its list. The style sheet's rules for the line stay (`styles.css:1215-1221`, `:2399`) | the cover keeps the name the packet saved (packet rule 3) |
| Trial balance, Bills | the sibling's | the sibling's; see "Where this piece meets the others" |

Each line with the name goes because the header says it, in the same place on every page. Nothing else of these pages changes.

### 6. Small windows and paper

- **390 by 844.** The header wraps onto as many lines as it needs, a long name breaks, and nothing of it scrolls. The tabs scroll in their own row under it, as today. On the list the search field is as wide as the window allows and the table scrolls inside its card. Neither page moves sideways. This piece writes no rule in the block for windows under 900px. The row of **Main** is `c1`'s and is not changed: on the list and on a page of an association the marked link is **Associations**, the third.
- **Paper.** Of the header the name alone is printed, with no ground: the pill, the units, the books, the link and the lines for waiting and failing are not. On a board packet's page nothing of the header is printed, since the cover holds the name the packet saved. The proposed selector for that is `.shell-content:has(.board-packet) > .association-header`. Each rule for paper names its element as closely as the rule for the screen (look rule 7).
- **Photographs.** `02-associations` shows the new list, and `05` to `11` and `23` the header and the pages without their lines. `03` and `04` gain the header; what is under it is the sibling's. Before each photograph of a page of an association, `03` to `11` and `23` among them, the test waits for the header's name, so that none shows "Loading the association…". Four are added, `30` to `33` (U1-21).

### 7. The words

`web/src/look.test.tsx` is brought to the list's words in the same change (look rule 8).

| Where | Words that go | Words that come |
|---|---|---|
| Associations | "Audit log · Invoice inbox · Lender questionnaires"; the headings "Ledger", "People", "Records"; "Trial balance · Bills · Bank · Statements · Packets", "Owners" and "Documents" in every row; "Load more" | "Search associations"; the headings "Waiting", "Closed through", "Operating cash", "Reserve cash"; a closed month in words, "February 2025"; "No month closed", "No books yet"; "No association matches."; the line about cash; "Choose an association to open its … page." |
| Bank | "Associations · Trial balance · Bills", and the name | none |
| Statements, Documents | "Associations", and the name | none |
| Packets | "Associations · ", and the name | none |
| Drafted reports | "Associations · Packets", and the name | none |
| A packet | "Associations · " | none |
| Owners | "Associations" | none |
| The header, outside `main` | none | the name, the kind, "N units" and "1 unit", "Closed through" and "Open from" with a month in words, "No month closed", "No month open", "No books yet", "Change association", "Loading the association…", "Could not load the association.", "Try again", "No such association." |

Every other word of every page is as it is.

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file. Each quoted fragment stands once in the file as it is on `main` at `c2e8c77`.

1. "The shell of the staff's screens". For "`signedInPage` draws three things, none of which asks the server anything:" read "`signedInPage` draws four things. Three ask the server nothing; the fourth, the header of an association, asks one reading (amended 2026-11-28 by `docs/specs/u1-the-association-in-view.md`):". After "A mark and an icon are `aria-hidden` and hold no text. A link's name is its words." add a paragraph: "**The header of an association** stands above the tabs, on the same paths, outside `<main>`, in a labelled `section`: the association's name as a heading of level 2, its kind as a grey pill, the number of its units, the latest closed month and the earliest open month of its books, in words, and the link **Change association**, which leads to the associations with the tab a person is on in the address. It is `web/src/shell/AssociationHeader.tsx` and asks `GET /api/work/associations/{id}` once for an association. While it waits and when its request fails it says so, and the tabs and the page do not wait for it."
2. "What a page keeps and what it gets". After "Each page keeps its headings, its `p.page-links` where it is and with that class alone, its tables, forms, labels and every word." add: " Since `u1` and `u2` a page has that line only where the row **Title** below gives it one." For "| Title | `<h1>` in `--ink`; `p.page-links` under it as a quiet line of links |" read "| Title | `<h1>` in `--ink`; `p.page-links` under it as a quiet line of links. Since `u1` and `u2` the associations and the pages of an association have that line only for a link that neither the tabs nor the side navigation has, and a packet for its one link back to **Packets** |". For "| The kind of an association | a grey pill, in upper case by the stylesheet. Its text is not changed |" read "| The kind of an association | a grey pill, in upper case by the stylesheet, in the list and in the header of an association. Its text is not changed |".
3. The table of pills. Before the row "| Anywhere | any other state | grey |" add the row: "| Associations, the header of an association | No books yet, No month closed, No month open | grey |".
4. "Small windows and print". After "The tabs of an association scroll sideways in their own row." add: " The header of an association wraps and does not scroll." After "- Every link, button, field and select shows where the keyboard is, with an outline in `--primary`." add: " A tab that was pressed with a pointer gives the keyboard's place up, so no outline stays on it; a tab reached with the keyboard keeps its outline." This one sentence is added at the merge, and only if part 4 was built. For "- In print: `header.app-header` and `nav` named **Association** are not shown;" read "- In print: `header.app-header` and `nav` named **Association** are not shown; of the header of an association the name alone is printed, and on a board packet's page nothing of it;". The bullet's other sentences stay as they are: a packet keeps its line of links, which is still hidden on paper.
5. "Photographs of the look". After "as are the eight tabs and the eleven routes above)." add: " The association in view has `zz-look.spec.ts` write `30` to `33`, and `02`, `05` to `11` and `23` show its changes." D1-13: after "The close desk's own browser file leaves `28` and `29`." add: " `u1` adds `30` to `33`."
6. D1-4. For "**D1-4.** The shell asks the server nothing." read "**D1-4.** The shell asks the server nothing but the header's one request on a page of an association." For "for the session and its token, and for the page's own data." read "for the session and its token, for the page's own data and, at a trial balance, for the header."
7. D1-12. After "whoever merges the two brings that test's text up to date." add: " The words of `Associations` are since those `docs/specs/u1-the-association-in-view.md` gives them."
8. "Known limits". For "- The association's name is not in the tabs: the shell asks the server nothing, and a page shows the name where it shows it today." read "- Until `u1` the association's name stood nowhere above the tabs. It now stands in the header of an association, which asks the server for it." For "- A page of an association still has its own links under its title beside the tabs, and the associations page its links to the audit log and the invoice inbox beside the side navigation." read "- Until `u1` and `u2` a page of an association had its own links under its title beside the tabs, and the associations page its links beside the side navigation. A packet keeps its link back to **Packets**, and the audit log, the invoice inbox, the lender questionnaires and a vendor's page keep theirs."

The sibling adds after the same sentences in 5 and 7 and before the same row in 3. Both additions stand; the founder's session joins them.

### Text proposed for `CLAUDE.md`

The build does not change `CLAUDE.md`. The founder's session puts the changed sentence in the place of the first sentence of look rule 4, in the commit that records the merge:

"The staff's pages are drawn inside the shell of `web/src/shell/Shell.tsx`, which reads a person's place from the address. The shell asks the server one thing and no other: on a page of an association the header of `web/src/shell/AssociationHeader.tsx` asks `GET /api/work/associations/{id}`, which reads, to say which association a person is in."

Two sentences more are proposed for the same rule, for when the sibling is on `main` as well:

"Under its title a page of an association has a link only where neither the tabs nor the side navigation has it, but for a packet's link back to **Packets**. The header names the association, and a page does not name it again in a line of its own; a packet's cover keeps the name the packet saved."

The build proposes, in its progress file, whatever else its work shows is needed.

### What the founder should see

After `make check`, signed in as the admin:

- **Associations**: fifty rows, no line of links under the title and no column of links. Taylor Homeowners Association is a link, with Waiting 25, Closed through February 2025, and two cash figures. Its operating cash is the figure the Bank page shows as "Balance in the books" for the operating account and February 2025, which was 264,032.93 in the photograph `05-bank` of 2026-11-28. The other forty-nine show 0 and "No books yet". Typing "taylor home" leaves one row. A press on **Waiting** puts Taylor first.
- A press on the name opens its trial balance. Above the tabs: Taylor Homeowners Association, HOA, 272 units, Closed through February 2025, Open from March 2025, and **Change association**. The same header stands on every tab's page. Bank, Statements, Owners and Documents have no line of links, Packets has **Drafted reports** alone and a packet **Packets** alone, and none has a second line with the name.
- On Bank, **Change association** opens the list, which says "Choose an association to open its Bank page."; a press on Boone Townhomes opens its Bank page, whose header says "No books yet".
- If part 4 was built: after a click on a tab and a press of a key, no box stands around the tab.
- Photographs `30` to `33` are in `var/look/`.

On the hosted demo, after the first release that carries this piece, Taylor Homeowners Association and Boone Townhomes show a closed month and cash, and the others "No books yet", until the close desk gives Gallagher Townhomes its books. Nothing is added to the demo's data.

## Acceptance Criteria

Each is a test that runs in `make check`, but for the second half of U1-22. No test calls a model.

- **U1-1. The list's answer.** On books built by commands in the test, in a company that holds an association with no books; one with no books and a pending proposal; one with books and no closed month; one with January and February 2025 closed, an open bill, two approved bills and no packet; and one with a bank statement of an open month that is not reconciled: the answer holds every association of the company once, by name and then id, each with exactly the ten fields. `id`, `name`, `kind`, `state` and `unit_count` are those `GET /api/associations` gives. `waiting`, `closed_through` and `open_from` are those the test works out, null where this spec says null.
- **U1-2. One rule.** For every association of that company, `waiting` and `closed_through` equal what `GET /api/work/board?scope=all` gives it, and the header's reading gives each association the six fields the list gives it.
- **U1-3. Cash.** For the association with two closed months, both figures equal the closing balances `GET /api/associations/{id}/trial-balance?period=2025-02` gives the two cash accounts, found by their codes, 1000 and 1500, and what `account_balances` gives as of that month's last day. A payment dated in the open March leaves them as they were. Once March is closed they are March's. A reserve account that holds nothing at the close reads 0 and not null. With no closed month both are null. A figure above `MAX_SAFE_CENTS` answers 500 with `{"detail": "figure too large"}`, shown by replacing the function that reads the rows, as `server/ledger/tests/test_api.py:504` does.
- **U1-4. The header's reading.** For the same associations: the six fields; 404 for an association of another company and for an id of nothing; 422 for an id that is no id.
- **U1-5. Access, and nothing written.** Both readings answer 401 with no session and 200 to each of the four roles. Another company's association is in no list. Every table's rows and the audit entries are as they were, and no statement sent changes a row or takes a lock, read as `server/work/tests/test_access.py:139` reads them.
- **U1-6. Queries.** The list sends the same number of statements with 3 associations without books as with 30. With three reconciled statements of open months, in two associations, it sends exactly three statements that read the bank's figures, one for each, and as many other statements as with none; a statement that is not reconciled and one of a closed month add none. The build records both totals in its progress file. The header's reading sends at most three statements that name `association`, `unit` or `ledger_period`, for an association with books and for one without. The existing tests of `server/work/tests/` pass unchanged.
- **U1-7. The header alone**, with stubbed answers: a `section` that is a region named "Association in view"; its parts in order for an association with both months, with no closed month, with no open month, with no books, and with one unit; "Closed through February 2025" and "Open from March 2025" each the whole text of an element that holds no element, and no element of the header with "Closed" or "Open" as its whole text, in any state; the kind as `span.pill.grey.kind` with the server's text; the name as a heading of level 2; a name that holds `<b>` shown as those characters; the words while it waits; the words of a failure with no `role="alert"`, and "Try again" asking again; "No such association." for 404 and for 422; and the link in every state.
- **U1-8. The header in the shell.** At every row of `ROUTES` that has a tab, `section.association-header` stands in `div.shell-content` before `nav` named **Association**, outside `main` and outside `header.app-header`; at every other row there is none and no request for one. With `<App />` led through three tabs of one association the header's request is made once. Led to another association it is made for that one, and the first's name is not shown while it is on its way. Led from an association to the list and back into the same association, it is made again. The test of the shell's requests lists, for a trial balance, the session's two, the header's one and the page's two, and no other.
- **U1-9. Change association.** At each such row the link's address is `/associations?tab=` and the row's tab: `board-packets` for a packet and for the drafted reports, `documents` for a document. An address with `?period=2025-01` gives a link with no period. On the list with `?tab=bank` the sentence is shown and every name links to `/associations/<id>/bank`; with `?tab=nothing` and with no `tab` there is no sentence and every name links to the trial balance.
- **U1-10. The list.** With stubbed answers: the eight headings in order; for an association with a closed month, one with books and none closed, and one with no books, each cell as part 3 says, the closed month in words and the two pills grey and alone in their cells; a waiting count above zero as a link to that association's work and zero as text; a cash figure of zero as `0.00` and a null one as an empty cell; the name as the row's only other link; the table in a `div.table-card`; the note on cash under it; no `p.page-links` and no "Load more"; while loading, on a failure and with no association, the title and that state's words of today and nothing else, also when the address names a tab; with a search that finds none, the sentence, the field and "No association matches.", and no table and no note; a name that holds `<b>` shown as those characters. The page asks `GET /api/work/associations` once and never `GET /api/associations`.
- **U1-11. Search and sorting.** The search finds by a part of the name in any letter case, as it is typed; "abbott town" finds Abbott Townhomes and "town abbott" finds none; a space typed at the end stays in the field and in `q`, and the rows stay; a text of spaces alone shows every row; `q` leaves the address when the field is empty; "No association matches." for none. Each heading is a button. At rest **Name** carries `aria-sort="ascending"` and no other heading carries `aria-sort`; a press on **Name** then sorts Z to A with `sort=name&dir=desc` in the address, and the next press leaves neither `sort` nor `dir`. The first and the second press of each of the other seven columns give the orders part 3 states, Closed through by the month and not by its words; a row with no value comes last in both directions; rows with equal values keep the server's order; `aria-sort` is on the sorted heading and on no other. A page opened at `?sort=waiting&dir=desc&q=ab&tab=bank` shows that search, that order and that tab. `?sort=waiting` alone is largest first and `?sort=kind&dir=up` A to Z; `?dir=desc` alone and `?sort=nothing` are the list at rest.
- **U1-12. The words.** `look.test.tsx` holds the list to the words of part 7, and the four other pages' texts are as they were in this branch.
- **U1-13. A tab after a click**, if part 4 is built. A tab that holds the keyboard's place and is clicked with `detail` 1 no longer holds it; clicked with `detail` 0 it still does; both lead to the tab's page. The source of `Shell.tsx` names neither `scrollIntoView` nor `focus`.
- **U1-14. Page by page.** With stubbed answers, each of Bank, Statements, Owners, Documents, a document and Drafted reports has no `p.page-links`; Packets has one that holds the link **Drafted reports** and no other, in every state; a packet has one that holds the link **Packets** and no other, with a packet shown and with none; none of them has `h2.association-name`; and a packet's cover still shows the saved name as its heading of level 1. Every other word of those pages is as it was, held by their existing tests with the edits rule 4 lists.
- **U1-15. The style sheet.** In the block for paper every child of `.association-header` but its heading is not displayed, and the header itself is not displayed where the page is a board packet. Outside the first block no colour is written, and no value and no pair is added to those the test holds. No selector that names `.association-header` or the list's table stands in the block for windows under 900px. The packet's rules for its line of links are as they were.
- **U1-16. The list in the world.** `web/e2e/zz-association-in-view.spec.ts`, new, which issues no command, as the admin, in the world as `make check` leaves it: fifty rows; in Taylor's row Waiting is 25 and links to its work, Closed through is "February 2025", and the two cash cells equal the closing balances of the accounts 1000 and 1500 that `GET …/trial-balance?period=2025-02` gives, asked by the test itself; forty-nine rows hold 0 and "No books yet"; no row holds a link named **Trial balance**, **Bills**, **Bank**, **Statements**, **Packets**, **Owners** or **Documents**; "taylor home" leaves one row and "zzz" the line for none; a press on **Waiting** puts Taylor first; and after a press on Taylor's name and the browser's Back, the list has the order it had.
- **U1-17. The header in the world.** On each of the seven tabs of Taylor, reached by the tabs, the header shows the name, HOA, the number of units `world.json` gives `assoc-001`, "Closed through February 2025" and "Open from March 2025", and one request for the header was made in all. Back on the list and into Taylor again, a second is made. From Bank, **Change association**, given the keyboard's place and followed with Enter, leads to `/associations?tab=bank`; the list shows its sentence; a press on Boone Townhomes leads to its Bank page, whose header shows that name and "No books yet". From a packet the link's address ends `tab=board-packets`, and from a document `tab=documents`.
- **U1-18. The box.** At 1440 by 960, after a click on the tab **Statements** and a press of Shift, the tab's computed `outline-style` is `none`. With the tab **Bank** given the keyboard's place after a key was pressed, its `outline-style` is `solid` and its `outline-width` 2px; Enter leads to the Bank page with the outline still on the tab.
- **U1-19. A small window.** At 390 by 844, on the list and on the Bank page of Taylor, the document is no wider than the window; the header's name, pill, units, months and link are each wholly in the window; the tabs' row scrolls; and the list's table scrolls inside its card.
- **U1-20. Paper.** Under print media, on the Statements page of Taylor the header's name is visible and its pill, its other parts and its link are hidden, as are `header.app-header` and the tabs. On a packet nothing of the header is visible, and the cover is.
- **U1-21. Photographs.** `zz-look.spec.ts` takes four more, in a test of its own before its last: `30-associations-by-waiting`, the list after a press on **Waiting**; `31-change-association`, the list reached by **Change association** from the Bank page of `assoc-001`, with "boone" in the search; `32-association-header-small`, the window at 390 by 844 on that Bank page; and `33-tab-after-click`, the Statements page of `assoc-001` after a click on its tab and a press of Shift. The first two and the last are the window at 1440 by 960. Each photograph of a page of an association, these and `03` to `11` and `23`, is taken once the header shows its name. The test sends nothing but the sign-in.
- **U1-22. The gates.** `make check` exits 0 from a clean state, with `web/openapi.json` and `web/src/api/schema.d.ts` the generated ones. `make check-prod` exits 0 from the same commit: its browser file changes. `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` are as they were.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

- Server: U1-1 to U1-6 in a new file `server/work/tests/test_associations.py`, on books built with the helpers of `server/ledger/tests/` and `server/work/tests/support.py` and the two companies of `server/conftest.py`. The books are dated in 2025 and the tests run on a later day, so an answer that read the day's date would differ. No test commits, starts a thread or needs the mark `serial`.
- Screens, Vitest: U1-7 in a new file `web/src/shell/AssociationHeader.test.tsx`; U1-8, U1-13 and the link of U1-9 in `Shell.test.tsx`; U1-10, U1-11 and the list's part of U1-9 in `Associations.test.tsx`; U1-12 in `look.test.tsx`; U1-14 in the pages' own files; U1-15 in `styles.test.ts`.
- Browser: U1-16 to U1-20 in the new file, and U1-21. The test of U1-18 is written first and run on the code as the branch is cut; part 4 says what follows from its result.
- After the tests pass, at least sixteen deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them: `waiting` counted from the bills alone; the latest closed month taken from the earliest; cash read for the month before the latest closed; cash summed from the journal through every posted entry; another company's association listed; a statement for each association; the header drawn at `/associations`; the header asking at every tab; the first association's name kept while the second loads; a packet's id carried by **Change association**; an unknown `tab` obeyed; the name linked to the bills; a search that minds the letter case; rows with no closed month sorted first; the order not kept in the address; the line of links left on Bank; the name left on Statements; a packet's link to **Packets** taken out; a month written as it is stored in the header; the header's answer kept when the association is entered again; `blur` on a press with the keyboard, if part 4 is built; the header printed on a packet; a colour written in the header's rules.

Estimate: 10 server tests; about 28 new Vitest tests and the edits rule 4 lists; one new browser file of five tests, one new test of photographs, and the edits to fourteen browser files.

## Where this piece meets the others

- **`u2`, the sibling.** This piece changes neither `web/src/pages/Bills.tsx` nor `TrialBalance.tsx`. Their lines of links are the sibling's to take out. The header stands outside `main`, so the sibling's two texts of `look.test.tsx` do not hold it, and it asks one reading of its own beside a page's.
  - **The name.** In this branch the trial balance keeps its own line with the name, so the name stands twice there, and `web/e2e/trial-balance.spec.ts:45` looks for it in `main`. Whoever merges second of `u1` and `u2` takes that line out, on a screen and on paper, since the header's name is printed; changes the trial balance's text in `look.test.tsx`; and points that browser line at the header.
  - **What the second joins.** `web/src/look.test.tsx`; `web/src/styles.css` with `web/src/styles.test.ts`; the list `NAMES` and the head comment of `web/e2e/zz-look.spec.ts` (this piece has `30` to `33`, the sibling `34` to `37`), with the wait for the header before the sibling's photographs of its two pages; `Bills.test.tsx:942-964` and `TrialBalance.test.tsx:488-524`; `Vendor.test.tsx:787-792`, where this piece adds the header's request and the sibling the summary's; the two browser files that reach the sibling's pages by a row's link (`bills.spec.ts:121-126`, `trial-balance.spec.ts:39-44`); `pills.test.tsx` and `invoice-inbox.spec.ts`, where each piece changes lines of its own; and `make types` again for `web/openapi.json` and `web/src/api/schema.d.ts`.
  - **The sibling's new browser code** reaches the association through `associationPath` of `web/e2e/zz-staff.ts`, which this piece changes, and by no row link of its own.
  - **A month in words.** The header and the list take `monthInWords` from `web/src/pages/packetText.ts`, which the sibling does not change. The sibling's `web/src/dates.ts` exports the same function, and whoever merges second may take it from there.
  - **"Closed" and "Open".** The sibling keeps the month's pill and its words on the trial balance. The header's phrases do not meet the seven browser lines that find those words by exact text, nor the close desk's browser file, which reads "Closed" on a trial balance.
  - **Cash.** The sibling's `…/cash?on=` gives a cash account's balance on a day. For the last day of the month closed through it gives this piece's figure: U1-3 holds this piece's to the trial balance, as the sibling's U2-4 holds its own.
  - **Change association**, from the Bills page, leads by way of the list to another association's bills with no status, which the sibling makes the bills that need a person.
- **`c1`, the repairs**, is on `main` before this branch is cut. This piece keeps to its test of `Shell.tsx`'s words, writes nothing in its block for windows under 900px, and leaves the row of **Main** alone.
- **`m4-5-1`, the close desk**, merges later. Whoever merges second joins the tabs (`TABS`, which this piece exports, and the lists of `Shell.test.tsx`, `zz-navigation.spec.ts` and `zz-small-window.spec.ts`), the routes (this piece adds none) and the photographs (`28` and `29` are the desk's own file's). The second also takes from the desk's page its line of links and its line with the name, has the desk invalidate `associationHeaderKey` after its last step, since it closes a month, and fits the desk's browser file where it enters by a row's link.
- **`g1`, the tests side by side**, owns `server/conftest.py`, the `Makefile` and `scripts/`. This piece changes none of them.
- **`m4-6-2` and `t1`** meet this piece only in the generated files: whoever merges second runs `make types` again.
- **The demo.** This piece adds no data and no step to `DEMO_STEPS`, and changes nothing of `scripts/check_prod.sh` or `docs/hosting/railway.md`. Every push to `main` deploys, so the hosted list and header change with the merge.

## Shared files this piece may change

| Path | What changes |
|---|---|
| `server/work/api.py` | the two readings and their schemas. The board and the queue are as they are |
| `server/work/items.py` | `book_months`, and `_books` reading its two months from it. `tally` and `queue` answer what they answer |
| `server/ledger/balances.py` | the one function that reads the stored closing balances of the cash accounts |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/shell/Shell.tsx`, `web/src/shell/marks.tsx` | the header's place, `TABS` exported, the click of a tab; the arrow of a sorted column |
| `web/src/pages/Associations.tsx` | part 3 |
| `web/src/pages/Bank.tsx`, `Statements.tsx`, `BoardPackets.tsx`, `BoardReports.tsx`, `BoardPacket.tsx`, `Owners.tsx`, `Documents.tsx` | the lines of part 5 and nothing else. `packetText.ts` is read and not changed |
| `web/src/styles.css`, `web/src/styles.test.ts` | rules for the header, the list's quiet lines, its headings and paper, with no colour. The packet's rules are as they are |
| `web/src/test/helpers.tsx` | may gain one function that makes a row of the list's answer for the tests' stubs. Nothing it has changes |
| the existing tests rule 4 names | as rule 4 says |
| `docs/progress/u1-association-in-view.md`, `docs/decision-logs/0056-u1-choices.md` | new, the build's own |

New: `web/src/shell/AssociationHeader.tsx` and its test, `server/work/tests/test_associations.py`, `web/e2e/zz-association-in-view.spec.ts`.

Not changed: `server/tenancy/`, `server/actions/`, `db/`, every model and migration; `server/ledger/api.py`, `status.py`, `cash.py` and every command; `server/agents/`, `server/world/`, `server/conftest.py`; the `Makefile`, `scripts/`, a Compose file, a `Dockerfile`, `docs/hosting/`; `web/src/App.tsx`; `web/src/pages/Bills.tsx`, `TrialBalance.tsx`, `Today.tsx`, `Work.tsx`, `AuditLog.tsx`, `InvoiceInbox.tsx`, `Questionnaires.tsx`, `Vendors.tsx`, `Vendor.tsx`, `statementTables.tsx` and `board-packet-v1.sample.json`; `web/package.json`; every spec; `CLAUDE.md`.

## Rules for this piece, on top of the parent's

1. The piece reads. It adds no table, no column, no index, no migration, no command, no audit entry, no dependency and no write of any kind. If it seems to need one, or a change under `server/tenancy/`, stop and report.
2. One rule, one place. What waits is `tally`'s, a month's place is `book_months`', a bill's status and a reconciliation's standing are `server/ledger/status.py`'s, and which account is a fund's cash is `CASH_ROLES`'. No code of this piece works one of them out again or writes a role's name.
3. Stored days only. No figure and no order of an answer comes from a `created_at`, an audit entry or a date of today. The founder's session reads the two readings for this at the merge.
4. An existing test is changed only in these places, each change listed with its file, line and reason; any other change to an existing test is a reason to stop and report. Lines are of `main` at `beb450b`. The reasons: **(a)** the list asks `GET /api/work/associations` and a row has ten fields; **(b)** a row has one link to a page, the name; **(c)** a line of links is gone, or holds one link alone; **(d)** a page's own line with the name is gone; **(e)** the header asks, or has a heading of the association's name.
   - `web/src/pages/Associations.test.tsx`, the page's own file: every test, for (a) and (b), and "Load more".
   - `web/src/look.test.tsx:41-96` (a, b, c). `web/src/App.test.tsx:14`, `:37`, `:52`, `:67`, `:89`, `:112` (a) and `:108-126` (c): the link is the side navigation's. `web/src/shell/Shell.test.tsx:278-343` (a, e): the name, the card and the two lists of requests. `web/src/pills.test.tsx:411-418` (a) and `:424-429` (b).
   - The tests that go from the list to a page (a, b): `TrialBalance.test.tsx:488-524`, `Bills.test.tsx:942-964`, `Bank.test.tsx:501-536`, `Statements.test.tsx:1053-1080`, `BoardPackets.test.tsx:940-972`, `Owners.test.tsx:815-850`. Each holds the name's link, or starts at the page's own address, in place of the row's links, and its second half, which draws the page in the app, stays.
   - The tests that follow the list's own line of links (a, c): `InvoiceInbox.test.tsx:714-731`, `Questionnaires.test.tsx:1924-1942`. And a stub alone (a): `Vendors.test.tsx:413` and `:441`, `web/src/portal/PortalApp.test.tsx:1299`.
   - The lines of part 5 (c, d): `Bank.test.tsx:196-198`, `:551-558`; `Statements.test.tsx:489-490`, `:496-498`, `:513-525`, `:543-549`, `:993-996`, `:1002-1004`, `:1036`, `:1093-1097`; `BoardPackets.test.tsx:234-248`, `:346`, `:350`, `:382`, `:487-496`, `:516-518`, `:530-535`; `BoardReports.test.tsx:313-328`, `:412-418`, `:436`, `:441-443`, `:454-460`, `:1208-1210`, `:1233-1322`, `:1360-1368`; `Documents.test.tsx:296-299`, `:303-305`, `:392`, `:397-399`, `:663-665`, `:771-773`, `:792`; and `BoardPacket.test.tsx:148-151` and `:959-962`, where a packet's line holds **Packets** alone. The test of a name that holds markup (`Documents.test.tsx:663-665`, `BoardReports.test.tsx:1208-1210`) keeps its other claims; the name's is U1-7's.
   - A list of requests that gains the header's (e): `web/src/pages/Vendor.test.tsx:787-792`, which draws the app at an association's bills.
   - Browser, the way into an association (b): `web/e2e/zz-staff.ts:35-46`, which reads the address from the name's link; `trial-balance.spec.ts:38-44`, `bills.spec.ts:121-126`, `bank.spec.ts:63-69`, `statements.spec.ts:120-129`, `board-packet.spec.ts:149-157`, `board-report.spec.ts:84-95`, `documents.spec.ts:58-67`, `portal.spec.ts:159-163`, `invoice-inbox.spec.ts:115-124`, `zz-navigation.spec.ts:100-106`: the name, and then the tab where the page is another.
   - Browser, a line of links (c): `smoke.spec.ts:35`, `invoice-inbox.spec.ts:65-68`, `lender-questionnaire.spec.ts:88-93` and `documents.spec.ts:188-192`, each by the side navigation; `board-packet.spec.ts:338-339`, where a packet holds at least two links and no longer three; `board-packet.spec.ts:383-396`, where the printed statements page has no links.
   - Browser, the header (e): `trial-balance.spec.ts:45`, narrowed to `main`. `zz-look.spec.ts`: four names more in `NAMES`, the count in its head comment, the new test before its last, and at `:95-146` and `:307-318` the wait for the header's name before each photograph of a page of an association.
   - Not changed, though they read a packet's line or its link, since both stay: `BoardPacket.test.tsx:502-507` and `:1062-1073`; `BoardPackets.test.tsx:842`, `:903` and `:909`; `web/src/styles.test.ts:540-542`; `board-packet.spec.ts:116-124`, `:278-281`, `:292-295` and `:308-311`; `board-report.spec.ts:203-206`. Not changed either: the seven browser lines that find "Closed" or "Open" by exact text; `web/src/api/client.test.tsx:54` and `:70`, which ask `GET /api/associations` themselves; and `Questionnaires.test.tsx:297` and `:683`, which answer it for the form.
5. The look rules bind. No colour is written outside the first block and no value is added to it; no image, font or icon file; nothing the server sends is set as HTML; a state is a pill by the table of the look spec; a table stands in a card that scrolls sideways and never moves the page. The words change by part 7 and no other word of any page changes.
6. Every query runs inside the company's fence and filters by nothing of its own to keep companies apart.
7. No model is called. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
8. Made-up data only, addresses at `example.com` only, and nothing copied from another product.
9. Choices this spec leaves open go in `docs/decision-logs/0056-u1-choices.md`. Progress goes in `docs/progress/u1-association-in-view.md`: the edits to existing tests, the paths changed, the list's text line by line against today's, whether the test of U1-18 failed before the change and what a letter key did in it, the two totals of statements of U1-6, the deliberate breaks, what was looked at in `02`, `05` to `11`, `23` and `30` to `33`, the time of one read of the list on the full world as `make check` leaves it, what was not verified, and the text proposed for `CLAUDE.md` beside look rule 4: the sentences of `make check` on the browser files and the photographs.

## Known limits accepted for this piece

- The header is read when an association is entered, and is that old. Until the association is entered again or the page is loaded again, the header can stand behind the page under it: a page that has just read a month as closed says so, while the header still names the month before. The same holds for a month closed by another person or by a command of the laptop.
- When the header's request fails, Bank, Statements, Packets, the drafted reports and the documents name the association nowhere. They work as before, and "Try again" asks again.
- Until the sibling is joined, the trial balance names the association twice, and it and the Bills page keep their lines of links.
- Cash is a closed month's, not today's. An association whose first month is still open shows none, and "Closed through" says how old a figure is.
- **Change association** carries the tab and nothing else, and goes by way of the list. There is no next or previous association and no chooser inside the header.
- The list is one answer with every association, and search and sorting are the browser's. Nothing was measured beyond fifty; the build measures one read. A firm of thousands would want pages and a server's search.
- Each read of the list reads the bank's figures once for each reconciled statement of an open month in the whole company, as each read of the board does (work rule 6). Nothing bounds that number but the months a firm leaves open with their statements reconciled. The header's reading reads none.
- The list has no "Mine", though the board has: it holds every association of the company, for every role.
- The header and the list write a month in words. The Today page and the Work page keep `2025-02`, with the other pages the sibling names, until the later piece of decision `0055`.
- A search finds by the name alone and does not fold accents. Text columns sort by their characters' codes, and names in the server's order.
- The audit log, the invoice inbox, the lender questionnaires and a vendor's page keep the links under their titles: they are no pages of an association.
- Below 900px the tabs' row still opens at its start, so a marked tab can be out of sight until the row is scrolled. `c1` did this for the row of **Main** alone.
- Only a tab gives the keyboard's place up after a click. A link of the side navigation shows the same box after a click and a key, and is left as it is here. That the box comes with a key was read and not tried before this spec was written: the test of U1-18 decides whether part 4 is built.
- `GET /api/associations` stays, for the lender questionnaires' form.
- A page printed from the browser, other than a packet and an answer sheet, is not designed: it gains the header's name and loses its line of links.
- How the header and the list look is judged from the photographs, in Chromium only.

## Rollback Plan

Revert the merge. The piece adds no data and no migration. The list has its links again, the pages their lines, and the two readings are gone.

## Effort Estimate

About two days. The list and the header with their tests are about half; the two readings a quarter; the edits to existing tests, the browser files and the two gates the rest. No paid call.

## Out of Scope

- The bodies of the Bills page and the Trial balance page, which are the sibling's.
- A select, a search or a list of associations inside the header; a next and a previous association; remembering the last association.
- A count by kind in the list, a filter for a person's own associations, a chart, and any figure but the four.
- Cash as of today, and any figure that needs the day's date.
- Pages and a search on the server for the list.
- The links under the titles of the audit log, the invoice inbox, the lender questionnaires and a vendor's page; the links of the side navigation after a click; the tabs' row below 900px.
- Any command, any write, and `CLAUDE.md`, which is the founder's.

## Related

- `docs/decision-logs/0055-the-screens-a-person-meets-first.md`
- `docs/specs/u2-bills-and-trial-balance.md`
- `docs/specs/d1-look-of-the-screens.md` (the shell, the tabs, the pills, paper, the photographs)
- `docs/specs/m2-2-work-in-view.md` (what waits, the board, work rules 1 to 7)
- `docs/specs/m3-3-vendor-page.md` (readings from stored days and amounts)
- `docs/specs/m1-4-replay-close.md` (the close and what it stores), `docs/specs/m3-2-board-packet.md` (a packet on paper)
- `docs/specs/c1-agents-in-view-and-small-repairs.md`, `docs/specs/m4-5-1-close-desk.md`, `docs/specs/g1-server-tests-side-by-side.md`
