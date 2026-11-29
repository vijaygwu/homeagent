# Screens piece 6: the money pages in the accountant's layout, progress

Spec: `docs/specs/u6-money-pages.md`. Branch: `u6-money-pages`, cut from `main` at `ec01e7e`. Built by one agent in its own worktree, `homeagent-u6`, with its own two Compose projects. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` is empty in `.env` and was exported empty in every shell that ran a make or a Compose command. Choices the spec left open are in `docs/decision-logs/0060-u6-choices.md`.

This file is kept up to date as the work goes, so that the work can be picked up from it.

## Where it stands

**Done.** Every acceptance criterion, U6-1 to U6-27, is shown by the test it names. The 41 deliberate breaks of the spec's table were each made and seen caught, and fifteen more of the build's own. From a clean state `make check` and `make check-prod` exit 0 on `442f548`, which holds all the code and its tests; the commit after it changes this file alone. The tree is clean and the stack is down.

Four things to read first:

- **The first run of the gates stopped in `make check` after 18 seconds, before any test ran**: the linter could not write its cache, in a folder `git clean` had removed on the host and a container still saw. The seven steps were then run again from the first, on the same commit, and all exit 0. See "The gates".
- **A packet looks as it did**: the gate's `07-packets` and `08-packet` on the branch are, byte for byte, those of the gate on `ec01e7e`, and so are the close desk's `28` and `29`.
- **One break was caught by no test when first made**, `addCents` taking a term that is no whole number, and five more by one kind of test where two could hold them. Each is held now, and was made again. See "Deliberate breaks".
- **The look spec holds none of the seven amendments** the spec says were made in its commit. See "Where the code differed", point 1.

Nothing is pushed and nothing is merged into `main`.

**Since then the branch was joined with the sibling piece**, one shared set of words, on the founder's session's word: a merge of `u3-one-set-of-words` at `825cb18`, `87d4506`, in this worktree alone. What stands above is the piece before the join; the join, its two conflicts, what changed after it, its gates and its photographs are under "The join with one shared set of words". **From a clean state `make check` and `make check-prod` exit 0 on the joined tree**, `85c03f3`, in one run; the commit after it changes this file alone. The tree is clean and the stack is down. One thing to read first: **"Reconciled" on green was added to the sibling's table of states**, since the Bank page shows that state and no page may write one; it is the founder's to keep or to take out.

## Steps

- 2026-11-29: Read the brief, `CLAUDE.md`, the spec twice, the look spec, `m1-7-bank-reconciliation.md`, the parts of `m1-8-budgets-statements.md` on the four statements, their endpoints and their page, the progress file of `u2`, and of `u3-one-set-of-words.md` the lines that name this piece's files. What was read of the code is under "What was read".
- 2026-11-29: The gate on the untouched branch point, `ec01e7e`, to take the packet's photographs before any change: `make up` and `make check`, exit 0 in 1,272 seconds together. `server tests: 2223 collected, 2194 passed side by side, 29 passed one after another`, 514 screen tests in 32 files, 43 browser tests and the close desk's one, 37 photographs. `07-packets` and `08-packet` were copied to `var/look-before/`, with `28` and `29` and the four of the two pages, and one packet was photographed whole by a one-off script: see "The packet, before and after".
- 2026-11-29: The test of the rules a packet and the close desk are drawn by, with its four digests taken from the style sheet as it was on `ec01e7e` (`225c290`). The style sheet had not been edited: `git status` named `web/src/styles.test.ts` alone when the digests were read.
- 2026-11-29: `money.ts` and `dates.ts` with their tests (`d4b5009`).
- 2026-11-29: The four answers of `Statements.test.tsx` moved to `web/src/test/statements.ts`, and `statementTables.test.tsx` with the eight tests that hold the shared tables (`99cad71`).
- 2026-11-29: The two pages, `MonthControl.tsx`, `statementSheets.tsx`, the style sheet, and the tests of both pages, of the style sheet, of the pills and of the look (`d002791`). Scratch photographs were looked at while the style sheet was written: see "What the scratch photographs changed". The style sheet has not changed since that commit.
- 2026-11-29: Five comments (`3235c6d`).
- 2026-11-29: The browser files: the new one, the six photographs, and the edits to five (`e5a91c4`). Each was run against the world the first gate left, but for the two that issue commands, `board-packet.spec.ts` and the close desk's own, whose changed lines a scratch file ran on that world.
- 2026-11-29: What Chromium repeats on a printed page, from PDFs: see "Three things the spec could not try".
- 2026-11-29: The packet photographed again on the same world, after the style sheet's last edit: byte for byte the photographs of before.
- 2026-11-29: The 41 deliberate breaks of the spec's table on `e5a91c4`. What they found was put right (`b306732`); then fifteen breaks of the build's own, and what those found (`51a880e`): see "Deliberate breaks".
- 2026-11-29: The decision log and this file (`442f548`).
- 2026-11-29: The gates from a clean state on `442f548`. The first run stopped at the linter's cache; the second, from the first step on, exits 0 at every step: see "The gates". The photographs it wrote were compared with those of before and looked at: see "The photographs".
- 2026-11-29: The join with the sibling piece: the merge (`87d4506`), the two pages under its rules (`dd32f32`), five pages more in the test of two zones (`41d6b40`), the pills and the day in a browser (`3ba412b`), five deliberate breaks, and the gates of the joined tree: see "The join with one shared set of words".

## The acceptance criteria

**All 27 pass.** Each row passed in the gate from a clean state on `442f548`: the rows of Vitest among its 556 tests in 33 files, the browser rows among its 48 tests and the close desk's one, and the server's among its 2,223. Each had passed on `51a880e` before, the browser rows then against the world the first gate left.

| Criterion | Where it is shown |
|---|---|
| U6-1 Money | `web/src/money.test.ts`: "a figure of a table is in parentheses when negative, and a dash when zero", "a figure of the sum writes a zero out, and a negative in parentheses", "neither writes a minus sign, a dollar sign or an empty text", "addCents adds whole cents and refuses what cannot be held exactly" |
| U6-2 Days | `web/src/dates.test.ts`: "a day in full has the month's whole name, and what is no day is left as it is", "the days between two days are counted from their texts"; the file's own test that `dates.ts` names no `Date` passes unchanged |
| U6-3 The sum | `Bank.test.tsx`: "the reconciliation is a sum that ends in the difference the server sent" |
| U6-4 The state and the verdict | `Bank.test.tsx`: "the state and the verdict stand under the sum, inside its card", which also reads the four sources for a calendar object |
| U6-5 The three lists | `Bank.test.tsx`: "three lists explain the sum, before the statement, each with its count, its days and its total", "an item dated after the month's last day has no days, and no figure has a minus sign" |
| U6-6 The statement | `Bank.test.tsx`: "the statement lists every line, counts them and adds them up" |
| U6-7 The statement's proof | `Bank.test.tsx`: "one line under the statement says that it adds up, or that it does not" |
| U6-8 The month and the addresses | `Bank.test.tsx`: "the month's links carry the account shown, and neither stands at its end of the ledger", "the Trial balance, the Bank page and the Statements page choose a month the same way", and the two tests of today that read `?account=` and `?period=` and the requests |
| U6-9 The tabs | `Statements.test.tsx`: "the four statements are tabs with addresses, and Back returns to the statement before", "the tabs are there once the periods are known, whatever the statement does" |
| U6-10 The headings | `Statements.test.tsx`: "each statement has its heading and its lines, in words" |
| U6-11 The balance sheet, side by side | `Statements.test.tsx`: "shows the balance sheet of the latest closed month, the funds side by side", "the balance sheet says what its total is, has one verdict, and takes one fund or three", `test_statements_page_views` |
| U6-12 Cell for cell | `statementTables.test.tsx`: "the page's balance sheet holds the shared tables' figures cell for cell", for three answers |
| U6-13 The three other statements | `Statements.test.tsx`: "the three other statements keep their shape", and the seven tests of today that draw them |
| U6-14 One way of writing money | `money.test.ts`: "the money pages and their files do not name formatCents"; `Bank.test.tsx`: "no figure of the Bank page has a minus sign or a dollar sign, and none is left empty"; `Statements.test.tsx`: "no figure of the Statements page has a minus sign or a dollar sign, and none is left empty" |
| U6-15 A packet of version 1 is as it was | `BoardPacket.test.tsx`, three comments changed and no other line, `test_packet_page_sections` among its tests; `server/packets/tests/`, unchanged, in the gate; `web/e2e/board-packet.spec.ts`, which reads the packet's balance sheet as two tables; the first eight tests of `statementTables.test.tsx`; `statementTables.tsx` as it was from its first `import` on |
| U6-16 The words | `look.test.tsx`: "the bank reconciliation page says what the money pages give it", "the statements page says what the money pages give it, on each of its four tabs"; its five other tests as they were |
| U6-17 The style sheet | `styles.test.ts`: "the rules that name a statement / a verdict / a packet's own page / what the close desk shares are as they were", "every rule of the money pages begins with its page's class, and names no class of a packet", "a sheet's totals have a single rule above and a double rule under, in the ink", "on paper a statement has no title, no tabs and no row of the month, and a sheet's foot is not repeated"; the tests of today for the colours, the cards that scroll and the three rules naming `.statement` |
| U6-18 The pills | `pills.test.tsx`, with two lines and one comment changed |
| U6-19 The sum in the world | `web/e2e/zz-money-pages.spec.ts`: "the reconciliation of both accounts is a sum of the world's figures, with its rules over the figures" |
| U6-20 The Bank page's own browser file | `web/e2e/bank.spec.ts` |
| U6-21 The Statements page's own browser file | `web/e2e/statements.spec.ts` |
| U6-22 The balance sheet in the world | `zz-money-pages.spec.ts`: "the balance sheet holds the funds side by side with a total, and a tab has an address" |
| U6-23 Paper | `zz-money-pages.spec.ts`: "on paper a statement is its heading, its lines and its table, under the association's name" |
| U6-24 A small window | `zz-money-pages.spec.ts`: "at 390 by 844 the two pages fit the window, and the balance sheet scrolls inside its card" |
| U6-25 Photographs | `web/e2e/zz-look.spec.ts`: "photographs the two money pages", and "leaves every photograph of the list in var/look" |
| U6-26 The other browser files | `web/e2e-close/close-desk.spec.ts`, `zz-association-in-view.spec.ts` and `board-packet.spec.ts` with the edits rule 4 names; every other browser file unchanged; `web/src/closeDeskFiles.test.ts` unchanged |
| U6-27 The gates | "The gates", below. `git diff ec01e7e --stat` names nothing under `server/`, `db/` or `scripts/`, nor `web/openapi.json`, `web/src/api/`, `web/package.json`, `web/package-lock.json`, `board-packet-v1.sample.json`, the `Makefile`, a Compose file, a Dockerfile, a spec or `CLAUDE.md`; `statementTables.tsx` and `BoardPacket.test.tsx` differ in comments alone |

## Three things the spec could not try

The brief asks that these be tried early and reported plainly. All three hold.

1. **The rules are drawn where a table collapses its borders, and a browser test can read them.** Looked at in scratch photographs at three device pixels to a pixel, before the browser test was written: in the sum a line of 2px in the ink stands above the figure of "Adjusted bank balance" and of "Difference" and not above their words, and under the figure of "Difference" two lines of 1px with 1px between them; the same under "Total" of each list and of the statement, under "Total assets" and "Total liabilities and fund balance", and under "Net income". The 2px top border wins over the 1px bottom border of the cell above it, as the spec expected. What Chromium computes for a cell is the cell's own border, as it was given, not the one that wins where two meet: for the figure of "Difference" `2px solid rgb(19, 35, 63)` above and `3px double rgb(19, 35, 63)` under, for its label `1px solid rgb(227, 232, 239)` above, which is the foot's own rule in `--line`, and for the label of "Adjusted bank balance" `0px none`. So the browser test holds each figure's own top and bottom border, and that the top one is wider than the bottom border of the cell above it (decision log `0060`, item 33). One thing the photographs changed: a double rule under the last row of a table that ended its card stood on the card's own edge, and the card's round corner cut its end; a sheet that ends its card now has 10px under it (item 27).
2. **The style sheet's test can make its digests.** `process.getBuiltinModule("node:crypto")` is there in the `web` service's Node, reached as the file reaches `node:fs`, and `createHash("sha256")` gives the four digests. They were taken from the style sheet as it is on `ec01e7e`: the test was written first, with empty digests, and run, and `git status` named `web/src/styles.test.ts` and no other file. It read 17, 3, 30 and 9 rules for the four groups, which are the rules the spec's table names, one for one. The digests: a statement `b7972f37…dbbdd5733`, a verdict `2b3fff1b…5216f75b`, a packet's own page `300ebf4b…25a144e6`, what the close desk shares `12f68fa2…9857cf5ec`.
3. **What Chromium repeats on each printed page.** Owners' balances by age of `assoc-001` for February, 198 rows, was printed to a PDF by a one-off script (`page.pdf`, Letter, ten pages) and the pages were looked at. As built: the table's heading row stands at the head of every page, the row "Total" once, under the last unit on the tenth page, with its two rules, and "Agrees with the books" under it; the first page holds the association's name, the statement's heading, its two lines and the two counts above the table, and no title, no tabs and no field. With the rule taken out, so that the foot is a table's foot again: **Chromium repeats the row "Total" at the foot of every page**, the first page among them, where it stands under the seventeenth unit as if it were that page's total. So the rule is needed, and does what the spec says. Not looked at: any browser but Chromium, and paper itself.

## The packet, before and after

**A packet looks as it did.** Three things show it.

- **The gate's own photographs.** `07-packets` and `08-packet` of the gate on `ec01e7e` are in `var/look-before/`. The gate on the branch, on a world made anew, wrote the same two files, byte for byte: `07-packets` SHA-256 `48a87b9d…e3eaac5f`, 162,416 bytes, and `08-packet` `0908b4c0…d8c88bc0`, 167,349 bytes.
- **One packet photographed whole, on one and the same world.** A one-off Playwright script under `var/u6/once/`, not committed, signs in as the admin, opens the first packet of the list of `assoc-001` and sends nothing else: February 2025, version 3 of 3, prepared by `manager1@example.com`. It photographed that packet whole at 1440 wide, 9,693 pixels tall, before the first edit to the style sheet, as `var/look-before/packet-whole-before.png`, and again after the last, on the world the first gate had left, as `packet-whole-after.png`. **The two files are the same, byte for byte** (SHA-256 `f96166c2…2cbf9f41`). Run twice in a row before any edit, the script had written the same bytes twice, so equal bytes mean equal pictures. The photograph was looked at: the cover, the summary's two tables, the balance sheet fund by fund with "As of 2025-02-28" and each fund's "In balance", the income statement against the budget with its differences under a minus sign, the owners who owe, the unpaid bills by fund, the two bank reconciliations and the payments made, to the three lines of totals under the last table.
- **The same packet under print media, and the two windows.** A second one-off script took the list of the packets and the packet as the window shows them, as `07` and `08` are taken, and the packet whole under print media, before and after, on the same world. Each pair is the same byte for byte: the list `48a87b9d…e3eaac5f`, the packet's window `0908b4c0…d8c88bc0`, the packet on paper `414f431e…c9221636`. The two windows of before are also, byte for byte, the gate's own `07-packets` and `08-packet`.

The close desk shares two classes with the Bank page. Its page as it stands after its month is closed was photographed whole with the style sheet of `ec01e7e` put into the tree for the moment, and with the branch's, on the same world: the same bytes (`5a13f528…caef63d`). That state of the desk draws no summary of four figures and no table of bank lines; the state that does, photograph `28`, can only be compared between two gates. It was: `28-close-desk-waiting` of the gate on the branch is, byte for byte, that of the gate on `ec01e7e` (`2a7fd059…`, 266,600 bytes), and so is `29-close-desk-closed` (`d04fea83…`, 200,365 bytes). `28` was looked at: the checks of the close, each account's four figures in a row with "In balance", the counts of the statement's lines, the tables "To record" and the seven steps.

With these stand the four digests of U6-17, for the rules that name a class of a packet or of the close desk, and the style sheet's diff against `ec01e7e`, which is seven lines taken out, each `.statement-receivables` in a list, one block of rules added before the small windows' blocks and one at the end of the block for paper, and nothing else: `git diff ec01e7e -U0 -- web/src/styles.css` has nine hunks, seven of one line taken out and two of lines added.

## What the scratch photographs changed

Both pages were photographed by scratch files while the style sheet was written, wide, at 390 by 844, under print media and enlarged. Three things were changed for what they showed:

- The double rule under a table's last row stood on its card's edge. A sheet that ends its card has 10px under it.
- At 390 by 844 an entry's memo stood a word to a line, seven lines to a row, and the amount was out of view. A cell of free text keeps a least width, and the list scrolls inside its card.
- The sum's figures stood at the far right of a card 1,100px wide, far from their words. The sum's table is at most 34rem wide.

## What was read

Read whole before the first change: `CLAUDE.md`; the spec, twice; the look spec; `docs/specs/m1-7-bank-reconciliation.md`; `docs/progress/u2-bills-trial-balance.md`; of the screens `money.ts`, `dates.ts` and their tests, `pages/Bank.tsx` and `Bank.test.tsx`, `pages/Statements.tsx` and `Statements.test.tsx`, `pages/statementTables.tsx`, `styles.test.ts`, `test/helpers.tsx`, `test/setup.ts`; of the browser files `bank.spec.ts`, `statements.spec.ts`, `zz-look.spec.ts`, `zz-bills-trial-balance.spec.ts` and `zz-staff.ts`. Read in part or by search: `docs/specs/m1-8-budgets-statements.md` (the four statements, their endpoints and their page), `docs/specs/m1-5-world-bank.md` (the bank's events), `docs/specs/u3-one-set-of-words.md` (the lines that name this piece's files), `styles.css` (the first block, the pills, the cards and tables, the bank's and the statements' rules, Mine and All, the rules that stand after the pages', the small windows and paper), `pages/TrialBalance.tsx`, `Today.tsx`, `CloseDesk.tsx`, `BoardPacket.tsx` and its test, `packetText.ts`, `Work.tsx`, `Documents.tsx`, `look.test.tsx`, `pills.test.tsx`, `closeDeskFiles.test.ts`, the generated types of the two pages' answers, the `Makefile`, `docker-compose.yml`, the two Playwright configs, and of the browser files `board-packet.spec.ts`, `zz-association-in-view.spec.ts`, `zz-navigation.spec.ts`, `zz-portal-mock.ts` and the close desk's own. Nothing under `server/` was read but by the spec's own account of it.

## Where the code differed from the spec's Current State

Every line the spec gives for `main` at `d0a9767` is the line of `ec01e7e`: `git diff d0a9767 ec01e7e` names four files, all under `docs/`. Each place was as the spec says. What differs:

1. **The look spec holds none of the seven amendments.** The spec says the founder's session makes them "in the commit that holds this spec". `docs/specs/d1-look-of-the-screens.md` at `ec01e7e` names `u6` nowhere. The build does not change that file, and did not.
2. **`Statements.test.tsx:25`, the constant `ASSOCIATION_ID`.** Rule 4 names what moves with the four answers: the types, `ASSOCIATION` at `:33`, `period` and `FISCAL_YEAR`. `ASSOCIATION` is made of `ASSOCIATION_ID`, which the test's own addresses use as well. It moved with the answers, and the test takes it from the new file: a constant a moved answer needs.
3. **`getByLabelText("Statement")` finds the tabs.** The `nav` is named by an `aria-label`, so the query that found the field now finds the `nav`. No test of the build uses it; `Statements.test.tsx:975` looks for the `nav` by its role, as rule 4 says. It is said here for whoever writes a test of that page next.
4. **The pills' comment at `:396`.** Rule 4 has it changed "since one field is left". It also said that the statement is drawn inside one element "so that a wide table scrolls inside it", which is no longer so: the owners' table scrolls inside a card of its own. That clause went with the same edit.
5. **The estimate.** The spec expected about 45 new Vitest tests; there are 42.

## Edits to existing tests

Every change to an existing test, by the lines of `ec01e7e`, which are the lines of `d0a9767` the spec's rule 4 gives. Each is one rule 4 names, or an import, a constant, a helper or a comment that follows such an edit, and each of those is marked. No test was weakened, skipped or deleted, no assertion of a shared table was dropped (each moved to `statementTables.test.tsx`: see the next section), and no validator, timeout, threshold, snapshot or suppression was touched. The reasons (a) to (g) are those of rule 4.

**`web/src/pages/Bank.test.tsx`**, the page's own file. Its ten tests keep their names and what they protect.

1. `:2`, `:5`, `:16`: imports, for the new tests: the type `ReactNode`, `queryClient`, the sources of the four files as text, `Statements` and `TrialBalance`. *Follows the new tests.*
2. `:49-57`: `period` gives January and March the 31st and February the 28th, with a comment above it that says so (e).
3. `:159-167`: `summary` reads the rows of the table "Reconciliation" as pairs of words and figure (a). After it two helpers, `cardOf` and `lineCounts`, which read a list's card and the three counts. *Helpers that follow the edits of (b).*
4. `:187-189`: the comment above the first test. *Follows its edit.*
5. `:203-212`: the page has no line with the name and no line of links, and its links are the month's and no other: for January, the ledger's first month, "Next month" alone, with the account in its address (c).
6. `:213-218`: the six rows of the sum (a, d). `:219`, the comment, and `:221`, "on Dec 1, 2026" (d).
7. `:227-252`: six columns and no "Matched", a day in words, no "Yes", and the three counts (b, d).
8. `:253-257`: four headings of level 3 (b). `:258-263`: each list's row with its days (b, d). `:264`: four tables (b).
9. `:287`: no text that begins "on " (d). `:292-297`: the six rows (a, d). `:298-301`: the two rows with their days (b, d).
10. `:309-313`: the answer of the month nobody reconciled: both payments in transit and both checks outstanding as items, so that each total is the sum of its items (e). The figures the test expects are as they were.
11. `:328-332`: the three unmatched lines stand in their list, in the bank's order, and in the counts (b).
12. `:338-343`: the books' balance of the second answer is 1,161.50, so that the difference of -1.50 is the adjusted bank balance less the books' (e). `:350-353`: the rows from the second on, the difference `(1.50)` among them (a, d). `:354-355`, the comment; `:356`, "None." three times; `:357`, two tables (b).
13. `:423-427`: the months in words, and their values as they were (d).
14. `:554-559`: the links of `main` are the two of the month (c).
15. After `:560`: nine new tests, with their helpers.

**`web/src/pages/Statements.test.tsx`**, the page's own file. Its fifteen tests keep what they protect; one has a new name.

16. `:1-16`: the imports: `useNavigate`, `queryClient` in the place of the generated types, and the answers from `web/src/test/statements.ts`. *Follows the move and the new tests.*
17. `:18-23`, `:25`, `:33`, `:35-43`, `:52`, `:54-313`: the types, `ASSOCIATION_ID`, `ASSOCIATION`, `period`, `FISCAL_YEAR` and the four answers moved to `web/src/test/statements.ts`, unchanged but for `export`. `:25` is not in rule 4's list: see "Where the code differed", point 2.
18. `:354-381`: `select` takes "Month" alone; `tabs`, `tab` and `marked` find the `nav`, a tab in it, and the tab that is marked (b).
19. `:383-385`: the test's card says "writes a negative without its parentheses" (d). `:387-388`, the comment. *Follows.*
20. `:401-415`: one alert, "Out of balance: Operating fund", under the one table and after the line about its total, and the reserve fund's last three rows in its column with `(3,500.00)` and `(2,500.00)` (g, d).
21. `:417-418`, the comment; `:419`, a tab is pressed; `:420`, the fiscal year in words; `:421-440`, `(1,000.00)` and a dash (b, d). `:445`, `:454`: a tab is pressed (b).
22. `:490`, the comment; `:494`, the tab that is marked (b). `:496-498`, the comment; `:499` stands. `:503`, "In balance" once (g). `:505`: the headings are the title and the statement's own, and none names the association (f).
23. `:510-512`: the comment and the name of the test, "…, the funds side by side" (g). `:516`, once (g). `:521-523`, the comment; `:528`: the links are the four tabs and the two of the month (c). `:531-535`: the months in words, with their values (d). `:536-546`: the four tabs in order, the balance sheet marked (b). `:547-554`: the tabs under the title, the row of the month under them, the statement under that, and the pill after the control's second link (b). `:555`: the day in full (d).
24. `:558-606`: one table in one card, its four columns, and every row with every cell (g).
25. `:619`, the tab; `:620`, the fiscal year in words (b, d). `:639-640`, the comment; `:641-711`, the cells (d).
26. `:729-738`, `:766-773`, `:872-877`: the cells (d). `:835`: the day in full (d).
27. `:897`, once; `:900`, `:908`, a tab is pressed; `:932`, `:954`, the tab that is marked; `:952`, once (b, g).
28. `:975`: no `nav` named "Statement" (b). `:980`, the comment. `:993`, the tab that is marked; `:994`, the comment; `:995` stands. `:999`, a tab is pressed; `:1000`, once; `:1002`, the comment; `:1004`: the headings (b, f, g).
29. `:1030`, the comment; `:1035`, the tab that is marked; `:1036` stands; `:1041`, once (b, g).
30. `:1092-1096`: the links of `main` are the four tabs and the two of the month (c).
31. After `:1097`: six new tests, with their helpers.

**The other files of the screens.**

32. `web/src/pills.test.tsx:331`: the answer's opening balance is its closing balance, 100 (e). `:391`: "on Dec 1, 2026" (d); the formatter broke the line in three. `:396`: the comment (see "Where the code differed", point 4).
33. `web/src/styles.test.ts:524`: `.statement-receivables` leaves the list of what scrolls. After `:940`: seven new tests, with their helpers.
34. `web/src/look.test.tsx`: one import after `:19`, of four answers from `web/src/test/statements.ts`, and two tests after `:974`. No line of it changed.
35. `web/src/money.test.ts:2` and `web/src/dates.test.ts:4`: the import lines; five and two new tests after the four and the two each file had.
36. `web/src/pages/BoardPacket.test.tsx:817-819`, `:839`, `:851`: three comments. No assertion, no answer and no test's name changed.

**Browser files.**

37. `web/e2e/bank.spec.ts:12-28`: the six words and the six figures of the sum for each account (a). `:38-43`: `expectSummary` reads the table "Reconciliation" (a). `:94-99`: the three counts, 78, 78 and 0, in the place of the cells that read "No" (b).
38. `web/e2e/statements.spec.ts:135`, the comment; `:136-139`, the tabs and the one that is marked (b); `:141-160`, one table, each fund's total in its column on "Total assets" and on the last row, "In balance" once (g); `:165`, `:182`, `:200`, a tab is pressed (b); `:217-221`, the tab that is marked after a reload (b).
39. `web/e2e/board-packet.spec.ts:387-395`: on paper the heading that is visible is "Balance sheet", of level 2, and the page's title is hidden (f).
40. `web/e2e/zz-association-in-view.spec.ts:543-545`: the same (f).
41. `web/e2e-close/close-desk.spec.ts:26`, the comment; `:323-325`, the sum's first figure is the closing balance (a); `:330-334`, "Not matched" is 0 (b). `:326-329` stand.
42. `web/e2e/zz-look.spec.ts:12-25`, the head comment: forty-one screens, seven at 390 by 844, one under print media; `:30-66`, six names more; before `:559`, the new test.

## What moved to `statementTables.test.tsx`

`web/src/pages/statementTables.test.tsx` is new. Its first eight tests draw each of the four shared components alone, from the answers of `web/src/test/statements.ts`, and hold what `Statements.test.tsx` held of them on `ec01e7e`, word for word. Each says in its card which lines it took.

| The new test | Taken from `Statements.test.tsx` | What it holds |
|---|---|---|
| the shared tables say when something does not agree, and keep the minus sign | `:401-415`, `:420-441`, `:446-450`, `:455-465` (`test_statements_page_views`) | a fund out by a cent says "Out of balance" inside its section and the other "In balance"; `-3,500.00` and `-2,500.00`; "Fiscal year 2025-01 to 2025-12"; `-1,000.00` and an empty cell for a difference of zero; "Does not agree with the books" for owners' credit a cent off; a fund that lists no bill and still owes |
| the shared balance sheet is a section and a table for each fund | `:503`, `:516`, `:555-606` | "In balance" twice; "As of 2025-02-28"; the two headings of level 3; two tables, each named as its fund; the columns "Account" and "Amount"; every row of both funds, a zero as an empty cell |
| the shared income statement is against the budget, with differences | `:620-714` | the fiscal year as stored; the ten headings; every row of the operating fund; the reserve fund's rows and its empty row of totals |
| the shared income statement says when no budget was adopted | `:726-738` | the note, and the budget and difference cells empty |
| the shared owners' balances by age are one table with its counts and its verdict | `:753-777` | one table; the counts; the seven headings; the three rows and the totals; "Agrees with the books"; no heading of level 3 |
| the shared owners' table says when what owners owe does not agree with the receivable account | `:783-794` | the alert |
| the shared owners' table says that no unit owes or is in credit, in place of the table | `:828-850` | the words between the counts and the verdict; no table; "As of 2025-02-28"; the alert for a cent no unit owes |
| the shared vendors' bills by age are fund by fund, with a fund that owes nothing | `:864-886` | the six headings; the row and the totals; "Nothing is owed."; each fund's verdict |

Its three last tests are one, for three answers: the page's balance sheet held to the shared one and to the answer, cell for cell (U6-12).

## Paths changed, against the spec's table

Every path changed is one the table "Shared files this piece may change" names, a new file the spec names, or a test rule 4 names. `git diff ec01e7e --stat` names 25 files under `web/` and the two under `docs/` below, and no other.

| Path | The table's row |
|---|---|
| `web/src/money.ts`, `web/src/money.test.ts` | the three functions and their tests; `formatCents` and its four tests are as they were |
| `web/src/dates.ts`, `web/src/dates.test.ts` | the two functions and their tests, and the head comment's sentence on which pages write through the file; `dayInWords`, `monthInWords` and their two tests are as they were |
| `web/src/pages/Bank.tsx`, `web/src/pages/Statements.tsx` | parts 2 to 5; `chooseView` and `RECONCILIATION_TEXT` keep their names and their answers |
| `web/src/styles.css`, `web/src/styles.test.ts` | seven lines taken out, one block of rules added outside every `@media` block and one inside the block for paper |
| `web/src/pages/statementTables.tsx` | its head comment; from the first `import` on the file is as it was, line for line |
| `web/src/pages/BoardPacket.test.tsx` | three comments |
| `Bank.test.tsx`, `Statements.test.tsx`, `pills.test.tsx`, `look.test.tsx`; `web/e2e/bank.spec.ts`, `statements.spec.ts`, `board-packet.spec.ts`, `zz-association-in-view.spec.ts`, `zz-look.spec.ts`; `web/e2e-close/close-desk.spec.ts` | the existing tests rule 4 names |
| `docs/progress/u6-money-pages.md`, `docs/decision-logs/0060-u6-choices.md` | the build's own |
| New: `web/src/pages/statementSheets.tsx`, `MonthControl.tsx`, `statementTables.test.tsx`, `web/src/test/statements.ts`, `web/e2e/zz-money-pages.spec.ts` | named as new |

Not changed, as the spec asks: every file under `server/`, `db/` and `scripts/`; `web/openapi.json` and `web/src/api/`; the sample packet, `BoardPacket.tsx`, `BoardPackets.tsx`, `packetText.ts`; `TrialBalance.tsx`, `Bills.tsx`, `CloseDesk.tsx`, `Work.tsx`, `Today.tsx` and every other page and its test; `web/src/shell/`, `App.tsx`, `idempotency.ts`, `test/helpers.tsx`; every browser file rule 4 does not name; `web/package.json`, `web/package-lock.json`; the `Makefile`, the Compose files, the Dockerfiles, `docs/hosting/`; every spec; `CLAUDE.md`.

## Test counts

| Layer | Before | Now | New |
|---|---|---|---|
| pytest | 2,223 | 2,223 | none |
| Vitest | 514 in 32 files | 556 in 33 files | 42: 9 in `Bank.test.tsx`, 6 in `Statements.test.tsx`, 11 in `statementTables.test.tsx`, 7 in `styles.test.ts`, 5 in `money.test.ts`, 2 in `dates.test.ts`, 2 in `look.test.tsx` |
| Playwright | 43, and 1 for the close desk | 48, and 1 | 4 in `zz-money-pages.spec.ts`, 1 in `zz-look.spec.ts` |
| Photographs | 37 | 43 | `42` to `47` |

Each new test states what it protects, when it fails and what its passing does not show, in a comment above it.

## The two pages' texts of `look.test.tsx`, line by line against today's

`look.test.tsx` held neither page before. Its two new tests compare the whole text of `main`, piece by piece. "Today's" is what each page said on `ec01e7e` for the answers the new tests draw: it was printed by a scratch test that drew the two pages of that commit beside the branch's, from the same answers, and was taken out again. A line that is neither listed as gone, changed nor new is as it was.

### Bank reconciliation, a reconciled February

| Today's | Now |
|---|---|
| Bank reconciliation | as it was |
| Account; Operating account; Reserve account | as they were |
| | new: "Previous month", before the field |
| Month | as it was |
| 2025-01; 2025-02; 2025-03 | "January 2025"; "February 2025"; "March 2025" |
| | new: "Next month", after the field |
| Closed | as it was |
| | new: "Reconciliation"; "As of February 28, 2025"; "Amounts in US dollars" |
| Statement closing balance; 1,160.00 | as they were, the sum's first row |
| Balance in the books; 1,290.00 | as they were; it stood second and is the sum's fifth row |
| Deposits in transit; 200.00 | "Plus deposits in transit"; 200.00, the second row |
| Outstanding payments; 70.00 | "Less outstanding payments"; 70.00, the third row |
| | new: "Adjusted bank balance"; "1,290.00", the fourth row; "Difference"; "0.00", the sixth |
| Reconciled; on 2026-12-01 | Reconciled; "on Dec 1, 2026" |
| In balance | as it was |
| Statement, with its table, stood here | it stands last: see below |
| Deposits in transit | as it was; new under it: "1 item" |
| Date; Entry; Amount | Date; Entry; new: "Days in transit"; Amount |
| 2025-02-28; Payment received; 200.00 | "Feb 28, 2025"; Payment received; new: "0"; 200.00 |
| Total; 200.00 | as they were |
| Outstanding payments | as it was; new under it: "1 item" |
| Date; Entry; Amount | Date; Entry; new: "Days outstanding"; Amount |
| 2025-02-27; Payment of invoice INV-0002; 70.00 | "Feb 27, 2025"; Payment of invoice INV-0002; new: "1"; 70.00 |
| Total; 70.00 | as they were |
| | new: "Bank lines not matched"; "None." |
| Statement | as it was, now the heading of the last card |
| | new: "Lines of the statement"; "3"; "Matched"; "3"; "Not matched"; "0" |
| Date; Kind; Reference; Description; Money in; Money out; Matched | the first six; the heading "Matched" is gone |
| 2025-02-11; Deposit; DEP-check-2025-02-10; Deposit of check payments; 300.00; Yes | "Feb 11, 2025"; the next four as they were; "Yes" is gone |
| 2025-02-24; Check; 1001; Check 1001; 125.00; Yes | "Feb 24, 2025"; the next four as they were; "Yes" is gone |
| 2025-02-28; Fee; FEE-2025-02; Monthly service fee; 15.00; Yes | "Feb 28, 2025"; the next four as they were; "Yes" is gone |
| | new: "Total"; "300.00"; "140.00" |
| | new: "Opening balance 1,000.00, plus money in 300.00, less money out 140.00, is the closing balance 1,160.00." |

### Statements, what stands above every statement

| Today's | Now |
|---|---|
| Statements | as it was |
| Month; 2025-01; 2025-02; 2025-03; Closed | "Month" and "Closed" as they were, the months in words, between new "Previous month" and "Next month" |
| Statement, the field's label | gone |
| Balance sheet; Income statement; Owners' balances by age; Vendors' bills by age, the field's choices, after the month | the same four words, as links, before the month |

### The balance sheet

| Today's | Now |
|---|---|
| As of 2025-02-28 | new before it: "Balance sheet"; "As of February 28, 2025"; new after it: "Amounts in US dollars" |
| Operating fund; Account; Amount, and after that fund's rows Reserve fund; Account; Amount | one row of headings: Account; Operating fund; Reserve fund; new: "Total". "Amount" is gone |
| Assets, Liabilities and Fund balance, once for each fund | once each |
| Operating cash; 138,500.00 | Operating cash; 138,500.00; new: "–"; "138,500.00" |
| Assessments receivable; 20,000.00 | the same, with new "–" and "20,000.00" |
| Reserve cash, with no figure | Reserve cash; "–"; "–"; "–" |
| Due from (to) operating fund; 12,000.00 | the name; new "–"; 12,000.00; new "12,000.00" |
| Total assets; 158,500.00 and, for the reserve fund, Total assets; 12,000.00 | one row: Total assets; 158,500.00; 12,000.00; new "170,500.00" |
| Accounts payable; 5,200.00 | with new "–" and "5,200.00" |
| Prepaid assessments, with no figure | Prepaid assessments; "–"; "–"; "–" |
| Due to (from) reserve fund; 12,000.00 | with new "–" and "12,000.00" |
| Accounts payable, reserve; 14,500.00 | the name; new "–"; 14,500.00; new "14,500.00" |
| Total liabilities; 17,200.00 and Total liabilities; 14,500.00 | one row: Total liabilities; 17,200.00; 14,500.00; new "31,700.00" |
| Operating fund balance; 100,000.00 | with new "–" and "100,000.00" |
| Replacement fund balance, with no figure | the name; "–"; "–"; "–" |
| Results of earlier years, with no figure, and Results of earlier years; 1,000.00 | one row: the name; "–"; 1,000.00; new "1,000.00" |
| Net income, year to date; 41,300.00 and Net income, year to date; -3,500.00 | one row: the name; 41,300.00; "(3,500.00)"; new "37,800.00" |
| Fund balance, end of month; 141,300.00 and Fund balance, end of month; -2,500.00 | one row: the name; 141,300.00; "(2,500.00)"; new "138,800.00" |
| Total liabilities and fund balance; 158,500.00 and Total liabilities and fund balance; 12,000.00 | one row: the name; 158,500.00; 12,000.00; new "170,500.00" |
| | new: "Total adds the funds and sets off nothing between them: what one fund owes another stands among the assets and among the liabilities." |
| In balance, once under each fund | In balance, once |

### The income statement

| Today's | Now |
|---|---|
| Fiscal year 2025-01 to 2025-12 | new before it: "Income statement"; "For February 2025 and the fiscal year to date"; then "Fiscal year January 2025 to December 2025"; new after it: "Against the budget adopted on Jan 1, 2025"; "Amounts in US dollars" |
| Operating fund, and the ten headings of its columns | as they were |
| Assessments; 24,000.00; 25,000.00; -1,000.00; 48,000.00; 47,000.00; 1,000.00; 300,000.00 | "(1,000.00)" for "-1,000.00" |
| Total revenue, with the same seven | the same |
| Landscaping; 4,000.00; -4,000.00; 4,000.00; 8,000.00; -4,000.00; 48,000.00, its first cell empty | Landscaping; "–"; 4,000.00; "(4,000.00)"; 4,000.00; 8,000.00; "(4,000.00)"; 48,000.00 |
| Pool; -900.00; -900.00, five cells empty | Pool; "(900.00)"; "–"; "(900.00)"; "–"; "–"; "–"; "–" |
| Total expenses; -900.00; 4,000.00; -4,900.00; 4,000.00; 8,000.00; -4,000.00; 48,000.00 | "(900.00)"; 4,000.00; "(4,900.00)"; 4,000.00; 8,000.00; "(4,000.00)"; 48,000.00 |
| Net income and its seven figures | as they were |
| Reserve fund, and the ten headings | as they were |
| Reserve assessments; 6,000.00; 6,000.00; 12,000.00; 12,000.00; 72,000.00, its two differences empty | "–" for each difference |
| Total revenue and Net income, the same | the same |
| Total expenses, seven cells empty | Total expenses and seven times "–" |

### Owners' balances by age

| Today's | Now |
|---|---|
| As of 2025-02-28 | new before it: "Owners' balances by age"; "As of February 28, 2025"; new after it: "Amounts in US dollars" |
| Units that owe: 2. Units in credit: 1. | as it was |
| Unit and the six headings | as they were |
| 101; 347.00; 347.00, four cells empty | 101; 347.00; "–"; "–"; "–"; 347.00; "–" |
| 102; 100.00; 200.00; 300.00; 600.00, two cells empty | 102; "–"; 100.00; 200.00; 300.00; 600.00; "–" |
| 103; 500.00, five cells empty | 103; five times "–"; 500.00 |
| Total and its six figures | as they were |
| Agrees with the books | as it was |

### Vendors' bills by age

| Today's | Now |
|---|---|
| As of 2025-02-28 | new before it: "Vendors' bills by age"; "As of February 28, 2025"; new after it: "Amounts in US dollars" |
| Operating fund; Vendor and the five headings | as they were |
| Acme Plumbing; 1,200.00; 4,000.00; 5,200.00, two cells empty | Acme Plumbing; 1,200.00; 4,000.00; "–"; "–"; 5,200.00 |
| Total; 1,200.00; 4,000.00; 5,200.00, two cells empty | Total; 1,200.00; 4,000.00; "–"; "–"; 5,200.00 |
| Agrees with the books; Reserve fund; Nothing is owed.; Agrees with the books | as they were |

The other words of part 6 of the spec are held by `Bank.test.tsx` and `Statements.test.tsx`, not by `look.test.tsx`: "N items" and "N lines" for more than one, the dash in a total, "Needs reconciling again", "Not reconciled", "Out of balance by", the second form of the statement's proof, "No budget has been adopted for this year.", "This month is not closed. Its figures can change.", and "Out of balance:" with the funds' names.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose, one place at a time, and each break was put back. Each break is one exact replacement in one committed file, made by a script under `var/u6/`, which is not committed: the script stops unless the working tree under `web/` and `server/` is as committed, makes the replacement, checks that the file then differs, runs the whole of Vitest in the `web` service and, for a break whose criterion is a browser's, the browser files named below in the `e2e` service against the world the first gate left, writes down every test that failed, and puts the file back from the commit. No break failed to apply. The 41 breaks of the spec's table were made on `e5a91c4`; three of them were made again, and the build's own made, on `b306732`, after the tests were strengthened, and four of the build's own again on `51a880e`.

**Every break of the spec's table was caught, each by a test of every criterion the table names for it.** Two things the breaks found, and what was done:

- **The double rule taken from under "Difference" (13) and a double rule under "Total liabilities" (15) were caught by the browser test alone**, as the table says: no fast test held which row is a total, since jsdom draws no border. The fast tests of both pages now hold the class of every row of totals, by which the style sheet draws the two rules, and that every table is a sheet. Both breaks were made again: see 13 and 15 below.
- **A zero left as an empty cell (30) did not fail the Bank page's own test of U6-14**, though it failed the Statements page's and the test of `money.ts`: the Bank page's answer for that test held no amount of nothing under a column. Its answer now has two unmatched lines that both went out, so that the money in of their total is nothing. The break was made again: see 30 below.

Rows 1 to 41 are the spec's, in its order. "V" is Vitest; a browser test is named by its criterion: U6-19, U6-22, U6-23 and U6-24 are the four tests of `zz-money-pages.spec.ts`, U6-20 is `bank.spec.ts` and U6-21 `statements.spec.ts`. For a break whose criteria are all Vitest's, the browser files were run where the row says so and otherwise not.

| # | The break | Caught by |
|---|---|---|
| 1 | The deposits in transit taken away in the sum, and the payments added | V "the reconciliation is a sum that ends in the difference the server sent" (U6-3) and four more; U6-19, U6-20 |
| 2 | The adjusted bank balance copied from the balance in the books | V "the reconciliation is a sum…" (U6-3) and two more. The browser files passed: in the world the two are equal |
| 3 | The difference written as zero whatever was sent | V "the reconciliation is a sum…" (U6-3) and two more. The browser files passed: in the world it is zero |
| 4 | `addCents` without its refusal | V "addCents adds whole cents and refuses what cannot be held exactly" (U6-1), "the reconciliation is a sum…" (U6-3), and the two tests of the statements that hold a sum too large |
| 5 | A zero written as a dash in the sum | V "the reconciliation is a sum…" (U6-3) and four more; U6-20, U6-19 |
| 6 | A matched line listed under "Bank lines not matched" | V "three lists explain the sum, before the statement, each with its count, its days and its total" (U6-5) and four more; U6-19, U6-20 |
| 7 | "Matched" counting every line | V "the statement lists every line, counts them and adds them up" (U6-6) and one more. The browser files passed: in the world every line is matched |
| 8 | The totals of money in and money out exchanged | V "the statement lists every line…" (U6-6) and three more; U6-19 |
| 9 | The proof saying "is the closing balance" without adding up | V "one line under the statement says that it adds up, or that it does not" (U6-7). The browser files passed: the world's statements add up |
| 10 | The money out added in the proof | V "one line under the statement…" (U6-7) and nine more; U6-19, U6-20, U6-24 |
| 11 | The days counted from the month's first day | V "three lists explain the sum…" (U6-5) and five more; U6-19 |
| 12 | An item dated after the month's last day written with a minus sign | V "an item dated after the month's last day has no days, and no figure has a minus sign" (U6-5) |
| 13 | The double rule taken from under "Difference" | U6-19. **No fast test at first**; made again, V "the reconciliation is a sum…" and "three lists explain the sum…" |
| 14 | A rule drawn across a row's label as well | U6-19, U6-22; V "a sheet's totals have a single rule above and a double rule under, in the ink" |
| 15 | A double rule under "Total liabilities" | U6-22. **No fast test at first**; made again, V "the balance sheet says what its total is, has one verdict, and takes one fund or three" |
| 16 | A declaration of `.statement-scope, .statement-note` changed | V "the rules that name a statement are as they were" (U6-17) |
| 17 | A declaration of the cards' list changed to draw this piece's card | V "the rules that name a statement…", "…a packet's own page…" and "…what the close desk shares are as they were" (U6-17), and four tests of the look that hold a card |
| 18 | The padding of `.reconciliation-summary` changed | V "the rules that name what the close desk shares are as they were" (U6-17) |
| 19 | A rule added for `.statements-page .in-balance` | V "the rules that name a verdict are as they were" and "every rule of the money pages begins with its page's class, and names no class of a packet" (U6-17) |
| 20 | A rule of a `sheet` written with no page's class before it | V "every rule of the money pages begins with its page's class…" (U6-17) |
| 21 | `table[aria-label="Payments made"] td:first-child` taken out of its list | V "the rules that name a packet's own page are as they were" (U6-17) |
| 22 | A rule that names `.packet-section` written in the block for windows under 900px | V "the rules that name a packet's own page are as they were" (U6-17) |
| 23 | The single rule above a total 1px wide | V "a sheet's totals have a single rule above and a double rule under, in the ink" (U6-17); U6-19, U6-22 |
| 24 | The double rule under a total 2px wide | V "a sheet's totals…" (U6-17); U6-19, U6-22 |
| 25 | A February of twenty-nine days in every year | V "the days between two days are counted from their texts" (U6-2) |
| 26 | A fund's column exchanged with the other's | V "shows the balance sheet of the latest closed month, the funds side by side" (U6-11) and six more, the three of U6-12 among them; U6-22, U6-21 |
| 27 | The total column leaving the last fund out | V "shows the balance sheet…" and "the balance sheet says what its total is…" (U6-11), the three of "the page's balance sheet holds the shared tables' figures cell for cell" (U6-12), and the look's; U6-22 |
| 28 | An account's amount written in every fund's column | V the same six (U6-11, U6-12); U6-22 |
| 29 | A negative written with a minus sign | V "a figure of a table is in parentheses when negative, and a dash when zero" and two more of `money.test.ts` (U6-1), "no figure of the Bank page…" and "no figure of the Statements page has a minus sign or a dollar sign, and none is left empty" (U6-14), and ten more |
| 30 | A zero left as an empty cell | V "a figure of a table…" and "neither writes a minus sign, a dollar sign or an empty text" (U6-1), "no figure of the Statements page…" (U6-14), and thirteen more. **Not the Bank page's test of U6-14 at first**; made again, V "no figure of the Bank page has a minus sign or a dollar sign, and none is left empty" as well |
| 31 | A dollar sign put before a total | V "no figure of the Statements page…" (U6-14) and six more |
| 32 | A packet's balance sheet drawn with the page's table | V `test_packet_page_sections` (U6-15) |
| 33 | A rule that names `.statement` given a double border | V "the rules that name a statement are as they were", "a sheet's totals…" (U6-17), and the test of `u2` that holds the three rules naming `.statement` |
| 34 | A tab whose address leaves the month out | V "the four statements are tabs with addresses, and Back returns to the statement before" (U6-9) and four more; U6-21, U6-22 |
| 35 | A tab drawn as a button with no address | V "the four statements are tabs…" and "the tabs are there once the periods are known, whatever the statement does" (U6-9) and eleven more; U6-22, U6-21, U6-24 |
| 36 | The tabs of the statements printed | V "on paper a statement has no title, no tabs and no row of the month, and a sheet's foot is not repeated" (U6-17); U6-23 |
| 37 | The foot of a `sheet` left to repeat on paper | V "on paper a statement has no title…" (U6-17); U6-23 |
| 38 | "As of" a day as stored | V "each statement has its heading and its lines, in words" (U6-10), "the statements page says what the money pages give it, on each of its four tabs" (U6-16), and one more; U6-22, U6-23 |
| 39 | The association's name written on the page again | V "each statement has its heading and its lines, in words" (U6-10), "the statements page says what the money pages give it…" (U6-16), and two more. The browser files passed: none looks for the name in `main` on that page |
| 40 | The balance sheet's card with `overflow: visible` on a screen | U6-24; V "on paper a statement has no title…", which holds that no rule of the piece touches what scrolls |
| 41 | A colour written in the rules of a `sheet` | V "nothing after the first block writes a colour" and "a sheet's totals…" (U6-17) |

Rows 42 to 56 are the build's own, made on `b306732`.

| # | The break | Caught by |
|---|---|---|
| 42 | A dollar sign before a total of the Bank page's statement | V "no figure of the Bank page has a minus sign or a dollar sign, and none is left empty" (U6-14) and three more |
| 43 | The closing parenthesis left in the cell's own text, with no element to hang it | U6-22, by the place of the last digit. **No fast test at first**: jsdom lays nothing out, and the cell's text is the same. The two tests of U6-14 now hold the element; made again, both failed |
| 44 | The rule that hangs the closing parenthesis given the width of its sign | U6-22. **No fast test at first**; the style sheet's test now holds the rule's two declarations; made again, V "a sheet's totals have a single rule above and a double rule under, in the ink" |
| 45 | The link to the month after drawn before the month's field | V "the Trial balance, the Bank page and the Statements page choose a month the same way" (U6-8) and six more |
| 46 | The line for an open month under a closed month as well | V "each statement has its heading and its lines, in words" (U6-10) and the look's |
| 47 | A link of the Bank page's month without the account | V "the month's links carry the account shown, and neither stands at its end of the ledger" (U6-8) and two more |
| 48 | A difference worked out as the budget less the actual | V "shows the income statement against the budget, with differences" and two more. **No browser test at first**: the four browser tests of the new file passed, and so would `statements.spec.ts`, which reads no difference. U6-22 now holds every row of the income statement to the endpoint, each difference worked out a second time; made again, it failed |
| 49 | "In balance" said of a balance sheet whatever its funds | V "the balance sheet says what its total is, has one verdict, and takes one fund or three" (U6-11) and `test_statements_page_views` |
| 50 | A column of totals drawn for one fund | V "the balance sheet says what its total is…" (U6-11) |
| 51 | The row of the month shown on a printed statement | V "on paper a statement has no title, no tabs and no row of the month, and a sheet's foot is not repeated" (U6-17); U6-23 |
| 52 | The page's title shown on a printed statement | V the same; U6-23, and the test of paper of `zz-association-in-view.spec.ts`, by the lines rule 4 names there |
| 53 | A day in full cut to the month's first three letters | V "a day in full has the month's whole name, and what is no day is left as it is" (U6-2) and six more |
| 54 | `addCents` taking a term that is no whole number | **Caught by no test at first.** The sum's own check refused every such term the test gave it, so the check of a term could go and nothing failed. The test now gives a part of a cent that is lost when it is added to the largest exact number, and a term above that number whose sum fits; made again, V "addCents adds whole cents and refuses what cannot be held exactly" |
| 55 | The sum's table without the class `sheet` | V "three lists explain the sum, before the statement, each with its count, its days and its total"; U6-19 |
| 56 | The tabs drawn before the periods are known | V "the tabs are there once the periods are known, whatever the statement does" (U6-9) |

Fifty-six breaks, seven of them made a second time. One was caught by no test when first made, 54, and is caught now. Five more were caught by one kind of test alone where two could hold them, 13, 15, 43 and 44 by the browser's and 48 by the fast ones, and 30 passed one of the two page tests of its criterion: each is held twice now. The browser files were not run after a break whose criteria are all Vitest's, but where a row says they passed.

## The gates

The brief's seven steps, one after another, on `442f548` with the tree committed and `ANTHROPIC_API_KEY` exported empty, by a script under `var/u6/` that writes down each step's exit and its seconds and stops at the first that is not 0. The photographs of the earlier runs were moved out of `var/look/` first, so that every file there after the gate is the gate's.

**The first run stopped in `make check`, exit 2 after 18 seconds, before any test ran.** `make down` 0 in 3 seconds, `git clean -Xdf -- server web` 0, the build without cache 0 in 30 seconds, `make up` 0 in 21 seconds. Then, in `make test`, the linter: `error: Failed to initialize cache at /repo/server/.ruff_cache: No such file or directory`. What happened:

- `git clean` had removed `server/.ruff_cache/`, `.mypy_cache/`, `.pytest_cache/` and `.hypothesis/` on the host, 70 seconds before.
- A container still saw them. Asked some minutes later, a `tools` container saw three of the four as folders that list nothing, not even themselves, where the host had none; the fourth, the linter's, it no longer saw. The linter had found its folder there and could write no file into it.
- Asked a second time, a container saw none of the four. So Docker Desktop's file sharing showed a container a folder for some minutes after the host had removed it, until a container looked inside.
- Nothing of the piece is in it: it changes no server file and nothing the linter reads, and the gate on `ec01e7e`, in a worktree that had never had those folders, passed that step.
- No Docker setting was changed, nothing was pruned, no file of the project was changed, and the two looks from a container wrote nothing: the second tried to make a file in each of the three folders and was refused.

It is said first in the report, and it is a finding for whoever runs this sequence on this laptop: after `git clean -Xdf -- server web`, the first tool that writes a cache can fail on a folder that is gone.

**The second run, the same seven steps from the first on, on the same commit, with nothing changed between:**

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 3 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 30 |
| `make up` | 0 | 18 |
| `make check` | 0 | 1,502 |
| `make check-prod` | 0 | 221 |
| `make down` | 0 | 4 |

The build made every layer anew; the two base images were on the laptop already. Of `make check`:

- ruff clean, 465 files formatted, mypy clean in 465 files.
- `server tests: 2223 collected, 2194 passed side by side, 29 passed one after another`, the numbers of `main`. No test failed side by side, and none was run again.
- Biome clean in 112 files, `tsc` clean, Vitest 556 passed in 33 files (`main`: 514 in 32).
- The eight scripts, each to its end.
- Playwright: 48 passed in one worker (`main`: 43), then the close desk's own file, 1 passed. None was retried.
- 43 photographs in `var/look/` (`main`: 37): `01` to `37` and `42` to `47`.

Of `make check-prod`: every line of the probe `ok`, and the sign-in through Chromium, 1 passed. No container was killed for memory in either run. The sibling piece's stack and the main checkout's were up beside this one's throughout.

The gate on `ec01e7e`, at the start, is under "Steps": exit 0, with the numbers of `main`.

## The photographs

The gate on the branch wrote 43 photographs. Compared with those of the gate on `ec01e7e` that were kept in `var/look-before/`:

| Photograph | Against before |
|---|---|
| `07-packets`, `08-packet` | the same, byte for byte |
| `28-close-desk-waiting`, `29-close-desk-closed` | the same, byte for byte |
| `05-bank`, `06-statements`, `32-association-header-small`, `33-tab-after-click` | differ, as they must: each shows one of the two pages |

`32` is the Bank page at 390 by 844 and is, byte for byte, the new `46`; `33` is the Statements page and is, byte for byte, `06`. The other photographs of before were not kept apart, so they were not compared: the piece changes no rule they are drawn by, which the style sheet's diff and its test show, and not a comparison.

What was seen, each looked at whole:

- **`07-packets`, `08-packet`.** As before: the packet's cover with the association's name, "Board packet", "February 2025", "Prepared on 2026-11-29 by manager1@example.com", "Version 3 of 3", and the summary's table with its two funds. The same bytes as before, so the same picture.
- **`05-bank`.** Under the title one row: the account's field, "Previous month", the month's field reading "February 2025", "Next month", and the pill "Closed". Then the sum's card: "Reconciliation", "As of February 28, 2025", "Amounts in US dollars", and six rows with their figures in one column close to their words, 263,276.34, 12,492.00, 11,735.41, 264,032.93, 264,032.93 and 0.00. A single dark rule stands above the figure of "Adjusted bank balance" and of "Difference" and not above their words, and a double rule under 0.00. Under the sum "Reconciled", "on Nov 29, 2026" and "In balance". Before, the four figures stood in a row across the card and the statement came directly under them, with a column of "Yes".
- **`42-bank-whole`.** The whole page, 7,370 pixels tall: the sum; "Deposits in transit" with "36 items", their days 1 and 0, and the total 12,492.00 under a single rule and over a double; "Outstanding payments" with "7 items", days from 15 down to 0, and 11,735.41; "Bank lines not matched" with "None."; and last the statement, its three counts 78, 78 and 0, its 78 lines, the totals 87,444.00 and 77,404.03, and the sentence that it adds up to 263,276.34. What explains the sum stands before the statement.
- **`43-bank-difference`.** The made-up March 2025: the difference reads "(1,309.50)", its last digit under the last digits of the figures above it and the closing parenthesis hanging to the right of the column; "Not reconciled" in amber and "Out of balance by 1,309.50" as an alert; "1 item", "2 items" and "2 lines"; a dash for the money in of the unmatched lines' total; and under the statement of six lines its proof.
- **`44-income-statement`.** The tab "Income statement" marked; the heading with its four lines, the fiscal year and the budget's day in words; a card for each fund. A difference under budget stands in parentheses with its digits in line with the others, a zero is a dash, and each row of totals has the single rule over its seven figures, "Net income" the double rule under them.
- **`45-balance-sheet-paper`.** Under print media: the association's name, "Balance sheet", its two lines, and the table with no card around it, the columns Account, Operating fund, Reserve fund and Total, a double rule under "Total assets" and under "Total liabilities and fund balance", then the line about the total and "In balance". No title, no tabs, no row of the month, no navigation.
- **`46-bank-small`, `47-statements-small`.** At 390 by 844 neither page is wider than the window. The four tabs stand in two rows, each whole. The balance sheet scrolls inside its card: the reserve fund's column is cut at the card's edge. The sum fits, words and figures.
- **`06-statements`, `33-tab-after-click`.** The tabs under the title, "Balance sheet" marked, the month's row under them, the heading and its lines, and one table with the funds side by side, a dash where a fund has nothing, 1,097,450.87 as the total of the assets. No outline stands on a tab.

**One thing the eye may want changed, and the build left as it is.** At 390 by 844 the row of the Bank page's fields wraps so that "Previous month" stands beside the account's field, a row above the month's field and "Next month" (`46`). On the Statements page, which has no field of the account, the two links stand either side of the month. No criterion speaks of it, and the style sheet was not touched after the packet's last photographs.

## The join with one shared set of words

The sibling piece, `docs/specs/u3-one-set-of-words.md`, merges first. On the founder's session's word this branch was joined on top of its branch, `u3-one-set-of-words` at `825cb18`, by a merge and not a rebase: `87d4506`, in this worktree alone. Nothing is merged into `main` and nothing is pushed. Read first: its spec's "Where this piece meets the others", its rules, U3-9, U3-16 and U3-19, and its progress file's "What the second of `u3` and `u6` to merge has to join".

### The conflicts

Two files, each where both pieces had added to the same place. Both pieces' lines stand in each, and no line of either was changed.

| File | Where | How it was settled |
|---|---|---|
| `web/e2e/zz-look.spec.ts` | the head comment | one comment: forty-five screens, eight of them at 390 by 844 (`26`, `27`, `32`, `36`, `37`, `41`, `46`, `47`), one under print media (`45`); `38` to `41` the words', `42` to `47` the money pages'; every photograph in the zone of Los Angeles |
| | `NAMES` | the words' four names, then this piece's six, in the order of their numbers |
| | the test each piece put after the one for `37` | the words' test, whole, then this piece's, whole. Git had taken the two last lines the two tests share as one; each test has its own again |
| `web/src/styles.test.ts` | the tests each piece put at the file's end | the words' one test, then this piece's seven with their helpers |

Nine more files that both pieces had changed were joined by git with no conflict, each piece's lines being its own: `web/src/styles.css`, `look.test.tsx`, `pills.test.tsx`, `BoardPacket.test.tsx`, `web/e2e/board-packet.spec.ts`, `zz-association-in-view.spec.ts`, `web/e2e-close/close-desk.spec.ts`, and, after the merge, the two pages below. The style sheet of the joined tree holds exactly the two pieces' changes: against this piece's side it differs by the sibling's 37 lines added and 10 taken out, against the sibling's side by this piece's 231 and 7, line for line.

As merged, before any change: Biome silent on 121 files, `tsc` clean, 609 screen tests passed in 37 files.

### What changed after the merge, and why

1. **The two pages take a month's state and a reconciliation's from the one table** (`dd32f32`). `Bank.tsx` and `Statements.tsx` wrote "Closed" on `pill green` and "Open" on `pill blue` themselves, and `Bank.tsx` the three states of a reconciliation. They now ask `MONTH` and `RECONCILIATION` of `web/src/states.ts` for the words and `pillClass` for the class, as the Trial balance does. What a person sees is what it was: the same words on the same colours, in the same elements.
2. **"Reconciled" on green joins the table**, as `RECONCILIATION.current`. The table held the two states that wait, which Work lists; the Bank page shows the third, and no page may write a state's words or its class. The table holds 56 states where it held 55. The sibling's spec lists two under "A reconciliation (Work)": decision log `0060`, item 36. **This is the one change to the sibling's own table, and it is the founder's to keep or to take out.**
3. **`RECONCILIATION_TEXT` of `Bank.tsx` goes**, as the sibling's spec says: Work reads the table, and nothing else read the copy.
4. **The day a month was reconciled is taken with `utcDay` of `packetText.ts`**, and `reconciled_at.slice(0, 10)` goes. The sibling's rule gives the UTC day, by the one cut, to a page that shows no time of day, and the reader's own day to a page that shows times in the reader's zone. The Bank page shows no time of day, so it is the first: the day reads the same for every reader, the page builds no calendar object, and it shows what it showed. This settles "The stop" of the sibling's progress file.
5. **The Bank page and the four statements join the pages drawn in two zones** (`41d6b40`): five entries more in `PAGES` of `words.test.tsx`. The reconciliation drawn stands since `2026-12-01T02:30Z`, which is November 30 in Los Angeles: the page says "on Dec 1, 2026" to a reader there and to one in Kolkata.
6. **The browser test of the sum reads the two pills' classes and the day beside "Reconciled"** against the time the endpoint holds (`3ba412b`), in this piece's own browser file.

Not changed, and why:

- **"In balance"** stays the pages' own: the sibling's spec says a verdict is no state of its table.
- **A count with its noun**, "36 items", "1 item", "2 lines": the sibling has no function for a count, and each of its pages writes its own in the same form.
- **`web/e2e/zz-words.spec.ts`**, the sibling's browser file, visits neither money page and was not changed. The money pages' words in a browser are held by `bank.spec.ts`, `statements.spec.ts` and `zz-money-pages.spec.ts`.
- **No server file, no generated file, no package or lock file, no Compose file, not the `Makefile`, not `CLAUDE.md`**: `git diff` of the joined tree against either branch names none of them.

### The four digests

**None moved.** The test "the rules that name … are as they were" passes on the joined style sheet with the four digests it had: a statement `b7972f37…`, a verdict `2b3fff1b…`, a packet's own page `300ebf4b…`, what the close desk shares `12f68fa2…`. The sibling adds `.pill.red`, `.command-name` and the rules of a step that was rejected, and writes the rules of a step's sign and of its result anew, by its state; none of those rules names a class the digests hold.

### Edits to existing tests made in the join

Lines of the sibling's files are those of `825cb18`; lines of this piece's own are those of `65eb967`. No test was weakened, skipped or deleted, and each edit but the last follows from what the sibling's spec says the second to merge joins.

1. `web/src/states.test.ts:15`: the import of `RECONCILIATION` goes; nothing reads it once the copy is gone. `:5`, the import of the Bank page, stays, now read to hold that the copy is not exported.
2. `:125-128`: the written-out table gains `current: ["Reconciled", "green"]`, with its comment. `:194`: 55 states are 56. *The table gained a state: point 2 above.*
3. `:322-325`: the list `THE_SIBLINGS` and its comment go. *The two pages left the list, as the test was built to ask: it held that they still wrote a pill's class, and failed once they did not.*
4. `:337-339`: the test's card says what it holds now.
5. `:343`: the two pages are held to be among the files read. `:346-349`: `ours`, the files less the two, and its count go. `:351-354`: the scan for a pill's class reads every file. `:356-361`: the check that the scan sees what it looks for is made on the two lines the pages wrote before, since no file writes one now. `:367`, `:370`: the scans for a table and for the words read every file.
6. `:369`: the words a page may not write as a text of its own gain "Not reconciled" and "Reconciled". *Stronger: both are the table's now.*
7. `:401-409`: the two equalities of `RECONCILIATION_TEXT` go with the copy. In their place: the Bank page neither exports nor holds that name, it reads `RECONCILIATION`, both pages read `MONTH`, and neither writes "Open", "Closed", "Reconciled", "Not reconciled" or "Needs reconciling again" between two tags or "Open" or "Closed" as a text of the code.
8. `web/src/times.test.tsx:279-287`: `notRead` keeps `packetText.ts` alone, which holds the one cut and is no page; the two pages are read. After `:291`: both pages are held to be among those read, and the Bank page to take the day with `utcDay`.
9. `web/src/words.test.tsx`: one import after `:24`; the answers and one helper after `:766`; five entries more in `PAGES` after `:1251`; one sentence of the card at `:1283`; five names more after `:1346`. No line of its tests changed.
10. `web/src/styles.test.ts` and `web/e2e/zz-look.spec.ts`: the conflicts above. In the first no line changed. In the second the head comment's count and the order of `NAMES` are the two pieces' joined.
11. `web/e2e/zz-money-pages.spec.ts`, this piece's own: the type of the reconciliation's answer gains the time, after `:52`; the months' short names after `:155`; the card of the first test, `:338-339`; and after `:426` the two pills' classes and the day beside "Reconciled". *Not asked by either spec: the join's claim seen in a browser.*

`look.test.tsx` and `pills.test.tsx` were joined by git and not edited: each piece's tests of them pass as they are.

### Deliberate breaks of the join

Five, each one replacement in one committed file, the whole of Vitest, and the file put back from the commit. Each was caught.

| # | The break | Caught by |
|---|---|---|
| J1 | The Bank page cutting the time itself again | `times.test.tsx` "one file builds a calendar object, and no page cuts a time" |
| J2 | The day beside "Reconciled" written through a calendar object, in the reader's zone | `words.test.tsx` "the bank reconciliation leaves no day as stored and moves none with the reader's zone"; the same test of `times.test.tsx`; `Bank.test.tsx` "the state and the verdict stand under the sum, inside its card" (U6-4) |
| J3 | The Statements page writing "Closed" and "Open" itself | `states.test.ts` "no page writes a pill's class or a state's words, and the pages export no table of states" |
| J4 | The Bank page writing `pill green` itself | the same test |
| J5 | "Reconciled" on blue in the table | `states.test.ts` "the table of states is the spec's, and its colours say who must act"; `pills.test.tsx` "a bank account that is reconciled shows Reconciled as a pill" |

### Counts of the joined tree

| Layer | The sibling's branch | This branch before the join | Joined |
|---|---|---|---|
| pytest | 2,223 | 2,223 | 2,223 |
| Vitest | 567 in 36 files | 556 in 33 files | 614 in 37 files: the 514 of `main`, the sibling's 53, this piece's 42, and 5 for the five pages that joined `words.test.tsx` |
| Playwright | 48, and 1 for the close desk | 48, and 1 | 53, and 1: the 43 of `main`, 5 of each piece |
| Photographs | 41 | 43 | 47: `01` to `47`, forty-five by `zz-look.spec.ts` and two by the close desk's own file |

### The gates of the joined tree

The same seven steps, on `85c03f3` with the tree committed and `ANTHROPIC_API_KEY` exported empty, once. The photographs of before were moved out of `var/look/` first.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 3 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 28 |
| `make up` | 0 | 20 |
| `make check` | 0 | 1,264 |
| `make check-prod` | 0 | 196 |
| `make down` | 0 | 4 |

Of `make check`:

- `make types` wrote both generated files and `git diff --exit-code` found neither changed.
- ruff clean, 465 files formatted, mypy clean in 465 files.
- `server tests: 2223 collected, 2194 passed side by side, 29 passed one after another`. No test failed side by side, and none was run again.
- Biome silent on 121 files, `tsc` clean, Vitest 614 passed in 37 files.
- The eight scripts, each to its end.
- Playwright: 53 passed in one worker, then the close desk's own file, 1 passed. None was retried.
- 47 photographs in `var/look/`, `01` to `47`.

Of `make check-prod`: every line of the probe `ok`, and the sign-in through Chromium, 1 passed. No container was killed for memory. The sibling's stack and the main checkout's were up beside this one's.

**The linter's cache did not fail this time**, though `git clean` removed the same four cache folders as before the first run of the piece's own gates. So what stopped that run does not happen every time: it is not understood further than "The gates" says.

Before the gates, the stack was started once and five browser files were run against the world the last gate had left, to see the join in a browser before half an hour of gate: `bank.spec.ts`, `statements.spec.ts`, `zz-money-pages.spec.ts`, `zz-look.spec.ts` and `zz-words.spec.ts`, 22 of 23 passed. The one that failed, the sibling's test of Today's counts, expects the world before the close desk's month has books, "1 association with work waiting" and 49 with no books, and that world had 2 and 48. It passes in the gate, where it runs before that month gets its books.

### The photographs of the joined tree

The gate wrote 47. Against the photographs of before the join, by their bytes:

| Photograph | Against before the join |
|---|---|
| `45-balance-sheet-paper`, `46-bank-small`, `47-statements-small` | the same, byte for byte, as this piece's own before the join |
| `05`, `06`, `42`, `43`, `44` | differ, each of the same size as before |
| `07-packets`, `08-packet`, `28`, `29` | differ from those of the gate on `ec01e7e` |

Every photograph that differs shows the row of an association's tabs, where the sibling names the tab **Board packets**; the three that are the same show no such tab: paper has no tabs, and at 390 wide the tab is out of view. What was seen in those that differ:

- **`08-packet`.** The tab and the link back read "Board packets". The packet itself is as it was: the cover with "Prepared on 2026-11-29", a packet's own day as stored, and the summary's table. **A packet's own page is drawn as before; what changed around it is the sibling's two names.** This piece's part in that is held as before the join: the four digests did not move, and the style sheet holds this piece's lines unchanged.
- **`07-packets`.** The title and the tab read "Board packets", and the days a packet was made are in words, "Nov 29, 2026": the sibling's.
- **`28-close-desk-waiting`, `29-close-desk-closed`.** The sibling's words: a preparation and its seven steps read "To decide" on amber where they read "Waiting" and "Proposed" on blue, a day reads "Jan 31, 2025", and the tab "Board packets". Each account's four figures in a row and "In balance" are as before.
- **`05-bank`, `43-bank-difference`.** As before the join but for the tab: "Closed" on green and "Reconciled" on green with "on Nov 29, 2026", and in the made-up March "Open" on blue and "Not reconciled" on amber, now from the one table.

The sibling's own four, `38` to `41`, were written and are not this piece's to judge; they were not looked at. `42`, `44` and `06` were not looked at again: each has the size it had, and differs as `05` does.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. Proposed, for the commit that records the merge, and brought to the joined tree. While the join was built, `main` took the sibling in, `ef1a8b1`, and its rules into `CLAUDE.md`, `b0cdcdf`; this worktree read that file from git and from no other checkout. So each "for … read …" below is against `CLAUDE.md` as it stands on `main` at `b0cdcdf`, and a sentence that is not there yet is against the file as it stood on `ec01e7e`.

- **In the paragraph that begins "The current specs are"**, after the sentence on the Bills page and the Trial balance page: "The Bank reconciliation page and the Statements page are `docs/specs/u6-money-pages.md`: the reconciliation as a sum that ends in a difference, with what explains a difference before the statement, the four statements as tabs, the balance sheet with its funds side by side and a total, and money written one way on both pages."

- **Packet rule 2** gains: "Since `u6` the Statements page draws tables of its own, from `web/src/pages/statementSheets.tsx`, of the class `sheet`, and no packet is drawn with them. `web/src/pages/statementTables.test.tsx` holds each of the four tables of `statementTables.tsx` alone, and `web/src/styles.test.ts` holds every rule of the style sheet that names a class of a statement, the verdict's class, a class of a packet's own page, a packet's table of payments or a class the close desk shares with the Bank page to a digest, in every window and on paper. Whoever changes what such a rule declares brings its digest to the change and says so. The rules every page shares are held by no test: a packet is photographed whole before such a change and after it."

- **A new section after "Bills page rules":**

  ```
  ## Money page rules

  1. An amount of the Bank reconciliation page and of the Statements page is written by `tableCents` or `figureCents` of `web/src/money.ts`: a negative in parentheses and never with a minus sign, a zero as a dash in a table and as `0.00` in the reconciliation's sum and in a sentence. Neither page, nor a file made for them, calls `formatCents`, which every other page and every packet writes with.
  2. A dash says that the amount in that place is nothing. A cell stays empty where the column has no figure for the row at all: the money out of a deposit, the days of a row of totals, the budget of a year with none.
  3. Every sum the two pages work out is made by `addCents`, before anything is drawn, and a sum a browser cannot hold exactly is shown as a failure to load and never as money. The pages add and subtract whole cents and neither divide nor round. The balance sheet adds across the funds and never down: every figure of a fund's column is the server's, and the total column sets nothing off between the funds and says so.
  4. Five of the six figures of the reconciliation's sum are the server's own, and the sixth, the adjusted bank balance, is three of them added. The page does not check that the rows come to the difference sent: a browser test does, for the world's two accounts. It does check that the statement adds up, since it says so in a sentence.
  5. The day in full, by `dayInFull` of `web/src/dates.ts`, stands on a line that begins "As of" and nowhere else; every other day of the two pages is written by `dayInWords` and a month by `monthInWords`. The day a month was reconciled is the UTC day of its time, taken with `utcDay` of `web/src/pages/packetText.ts`: the Bank page shows no time of day. The days an item has waited are counted to the month's last day, by `daysBetween`, and never to today. `dates.ts` builds no calendar object.
  6. The currency is stated once on each page, "Amounts in US dollars", and no cell holds a sign.
  7. A single rule stands above a subtotal and above a final total, and a double rule under a final total, over the cells that hold a figure and not over the row's label: the classes `sheet-subtotal` and `sheet-total`, written once, for the class `sheet`. A table collapses its borders, so the single rule is 2px, wider than the border above it, and the double 3px.
  8. Every rule of the style sheet for the two pages begins with `.bank-page` or `.statements-page`, names no class a packet or the close desk is drawn by, and stands outside the blocks for a small window. A class the two pages gain is added to the list in `web/src/styles.test.ts`.
  9. The four statements are links with addresses, in the `nav` named **Statement** inside `main`, and the month of both pages is chosen by `web/src/pages/MonthControl.tsx`. The Trial balance keeps its own copy of the month's control, held to it by a test.
  10. A month's state and the three states of a reconciliation are the one table's, `MONTH` and `RECONCILIATION` of `web/src/states.ts`: "Reconciled" is green there, and the Bank page keeps no copy. "In balance" and "Agrees with the books" are verdicts and no states: each page writes its own, green by the style sheet.
  ```

  Rule 10 is the join's. If the founder takes "Reconciled" out of the table again, its second sentence goes.

- **Look rule 8**: for "holds the text of five pages" read "holds the text of seven pages".

- **Look rule 7** gains: "A statement on paper is the association's name, the statement's heading with its lines, and its tables: the page's title, the tabs of the statements and the row of the month are not printed. A sheet's heading rows are printed on each page and its foot once, at the table's end: Chromium repeats a table's foot on every page unless it is laid out as a group of rows."

- **Look rule 9** gains: "A tab of the statements is found in the `nav` named **Statement**, a link of the month in `main`, and a statement's heading in `main`; a query by the label "Statement" finds that `nav`."

- **Look rule 5** gains, at its end: "A tab of the statements is no pill."

- **In the row of `make check`**:
  - for "open the bank reconciliation and the four statements of that month;" read "open the bank reconciliation of that month, a sum that ends in a difference of nothing for both accounts, with the 78 lines of the operating account's statement counted and none left unmatched, and its four statements, from tab to tab, the balance sheet as one table with a column for each fund;";
  - for "Last, nine files named `zz-…`, which issue no command:" read "Last, ten files named `zz-…`, which issue no command:". The ninth is the sibling's `web/e2e/zz-words.spec.ts` and the tenth this piece's `web/e2e/zz-money-pages.spec.ts`;
  - for "photograph thirty-nine screens into `var/look/`, in the zone of Los Angeles" read "photograph forty-five screens into `var/look/`, in the zone of Los Angeles": `01` to `27` and `30` to `47`, of which `38` to `41` are the sibling's and `42` to `47` this piece's. With the close desk's `28` and `29`, `var/look/` holds forty-seven after a gate. Before the join this piece alone had forty-one and forty-three;
  - before "and read the board of every association", after the sibling's sentence that stands there, add "hold the reconciliation of both bank accounts of that association for February to the bank's side of the world's files and to the reconciliation's own reading, and the balance sheet's cells and totals to its reading, with the single and the double rule as a browser computes them, follow a tab of the statements and the browser's Back, read a statement under print media and both pages at 390 by 844,";
  - where the row says that the close desk's own file "finds the month reconciled and closed on the bank's page", nothing changes: it now reads the sum's first figure and the count of lines not matched.

- **The row of `make test`** needs no word from this piece: it adds no server test.

- **Two of the sibling's rules, which stand on `main`, hold for the two money pages only since the join**, and need no word changed: look rule 5, "No page writes a state's words or its class: a page asks `pillClass` for the class", and look rule 12, "No page cuts a stored time, and no other file of the screens builds a calendar object". On `main` as it stands, `Bank.tsx` still writes a pill's class and cuts the day of a reconciliation, and the sibling's two tests leave it out.

## Deviations

From the spec:

- **Three things beyond what the spec asks**, each with a test: the income statement's differences are refused as the balance sheet's totals are (decision log `0060`, item 7); a cell of free text of the Bank page keeps a least width (item 21); and the head of the sum's card loses its side padding on paper (item 28).
- **"Total" stands in the first cell** of the rows of totals of the Bank page's two lists, where it stood in the second (item 15). No test of `ec01e7e` held its place.
- **`Statements.test.tsx:25`** moved with the answers though rule 4 does not list it, and **the pills' comment at `:396`** lost a clause more than rule 4 names: "Where the code differed", points 2 and 4.

From the brief:

- **One Python command on the host.** `python3 --version` was run on the host once, by habit, in a command that looked for a line of the style sheet. It ran no code of the project and read nothing. Every other Python and Node command ran in a Compose service.
- **Names of `.env`'s variables were printed once.** A `grep` listed the names of five variables of `.env`, the project's name and the four ports, with each value replaced by a placeholder. No value was printed.
- **A shell command emptied a test file once.** A script that was to edit `Bank.test.tsx` failed after the shell had opened the file for writing. The file was put back from the commit at once, and the edits were then made one at a time.
- **The first gate, on `ec01e7e`, was not from a clean state.** It ran `make up` and `make check` with the images Docker had, in a project that had no container and no volume, to take the packet's photographs before any change. The gates the brief asks for, at the end, are from a clean state.
- **Files stood in the tree for a moment and were put back**, none committed: the style sheet of `ec01e7e`, to photograph the close desk with it; `BoardPacket.tsx`, for one deliberate break; and two copies of the pages of `ec01e7e` with a scratch test, to print the words the pages had. Each of the 56 breaks changed one committed file and put it back from the commit.
- **One commit's message was amended**, before anything else was committed on top of it: its title said "four comments" of five.
- **The largest commit is not small**: the two pages, their two new files, the style sheet and the tests that change with them are one commit, since the tests do not pass without the pages.
- **The trailer of the commits** is the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`. The harness the agent ran in suggested another; the project's rule was followed.
- **The gates were run twice.** The first run stopped at the linter's cache before any test ran, and the seven steps were run again from the first: "The gates". No test was run again to get a pass.
- **Two commands looked at the checkout from a container between the two runs**, to find why the linter had failed. The second tried to make a file in each of three folders the host no longer had, and was refused. Neither wrote anything.
- **`var/look/` was moved aside before the gates**, to `var/look-scratch/`, so that the gate's photographs could be told from those of the runs before. Both are under `var/`, which git ignores.
- **The gates ran on the commit before the head.** The head changes this file alone, to write the gates down.
- **In the join: the stack was started and five browser files run before the gates**, against the world the last gate left, which the brief of the join did not ask. That run wrote over the photographs the piece's own gate had left in `var/look/`, but for `28` and `29`; their bytes were recorded before.
- **In the join: one state was added to the sibling's table**, and its test's written-out table with it: "The join", point 2.
- **The session's own directory** was another checkout throughout. Nothing was read, changed or run there: every command began by changing into this worktree.

## Not verified

- **Any browser but Chromium**, and paper itself: print is read in what Chromium computes under print media and in PDFs it wrote.
- **A screen reader.** Nothing was tried with one: how the dash, the parentheses, the sum without a heading row and the `nav` of the tabs are read.
- **The Bank page on paper** was photographed once by a scratch file and looked at, and is not designed: its field of the account prints as a field.
- **The close desk's two shared classes in a browser.** The desk's state that draws them, photograph `28`, was compared between the two gates' photographs, where it is the same byte for byte, and not on one world. The four digests hold their rules.
- **The hosted demo** was neither touched nor looked at.
- **`make check-years`** was not run: the piece changes no server file.
- **The sibling piece before the join.** Its branch was not read while this piece was built. Since the join: its pages and its four photographs were not looked at, its browser file was run and not read line by line, and its own checkout, with its photographs, was never opened, so the photographs that differ were not compared with the sibling's own.
- **The join against `main` as it stands.** While the join was built `main` moved to `b0cdcdf`: the merge of the sibling at `825cb18`, which this branch holds, and one commit more, which changes `CLAUDE.md`, the sibling's progress file and the look spec, and which this branch does not hold. A trial merge of `main` into this branch, by `git merge-tree`, which writes nothing to the tree, finds no conflict. It was not merged, and no gate ran on it.
- **That a real browser in another zone shows the same day beside "Reconciled".** jsdom in two zones holds it; the browser test runs in one zone, and the world's time is the gate's.
- **A statement of more than two funds in a browser.** Three funds are drawn in jsdom alone; the world has two.
- **A balance sheet out of balance, a statement that does not add up and a sum too large in a browser**: jsdom alone.
- **The deliberate breaks in a browser** were made for the breaks the spec's table gives a browser criterion, and for no other.

## Merged

Merged into `main` on 2026-11-29 as the merge of `2f01f8f`, by the founder's session, on the user's word that each new piece is merged as it passes the founder's session's checks. `2f01f8f` holds the shared words piece, on top of which this piece was joined; the merge differs from it in three files of record alone, which `main` gained when that piece was merged.

**Settled by the founder's session, of what the build left to decide:** the two lines edited outside rule 4's list stand; the state "Reconciled", green, which the join added to the one table of states, stays; the single rule of 2px above a double of 3px stands as it reads in the photographs.

**The founder's session's own checks, on `2f01f8f`:**

- Fifteen breaks, one at a time, each restored, each run against every test of the screens, all caught: the sum adding the outstanding payments; the statement's proof adding the money out; the difference always reading nothing; the matched lines listed as not matched; a negative with a minus sign; a zero left as an empty cell; the total leaving a fund out; every fund's column holding the first fund's figures; the line about the total gone; a difference from the budget turned round; a day in full with a short month; the page opening on another statement; a double rule too thin to be drawn; the currency not said; the days waited counted backwards.
- The gate from a clean state, with `ANTHROPIC_API_KEY` exported empty and nothing else running: `make check` exit 0 in 1,277 seconds. `server tests: 2223 collected, 2194 passed side by side, 29 passed one after another`; 614 Vitest in 37 files; 53 Playwright and then 1 for the close desk; 47 photographs; the tree unchanged after it.
- `make check-prod`: exit 0 in 190 seconds on the branch, and again on `main` after the merge.
- The diff of `web/src/styles.css` was read, as U6-27 asks: seven lines are gone, each naming `.statement-receivables`; two whole blocks are added, 192 lines of rules for the two pages and 39 in the block for paper; no line is added inside a rule that stood, and no other line is changed. No file under `server/`, `db/` or `scripts/` is changed, nor a generated file or a package file.
- The photographs `06` and `43` were looked at: the balance sheet with its two funds side by side and a total, a dash where a fund has nothing, a rule above "Total assets" and a double rule under it, under the heading with "As of February 28, 2025" and "Amounts in US dollars"; and the Bank page of a month that is not reconciled, its sum ending in "(1,309.50)", the two lists that explain the sum with the days each item has waited, the two bank lines not matched, and the statement with its totals and its proof in one line. They read as an accountant's pages. The build found a packet's own photographs byte for byte as before.

**Recorded with this merge:** `CLAUDE.md` takes the proposed text, a section "Money page rules" among it, and the look spec takes the seven amendments of this piece's spec.

**What stays open:** at 390 pixels "Previous month" wraps beside the Account field on the Bank page; three funds, a sheet out of balance and a sum too large were seen in page tests only; the Bank page on paper is not designed.
