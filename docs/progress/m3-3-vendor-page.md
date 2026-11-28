# M3 piece 3: a vendor's page for staff, progress

Spec: `docs/specs/m3-3-vendor-page.md`. Branch: `m3-3-vendor-page`, cut from `main` at `c720c8c`. Built in one run by one agent, in its own worktree, `homeagent-m3-3`, with its own two Compose projects, `homeagent-m3-3` and `homeagent-m3-3-prod`. No other checkout was read, no website was opened, and nothing calls a model. Choices the spec left open are in `docs/decision-logs/0045-m3-3-choices.md`.

## Steps

- 2026-11-27: Read the brief, `CLAUDE.md`, the spec twice, decision log `0044`, rules 1 to 6 and the shared conventions of `docs/specs/m0-foundations.md`, the conventions, the four slices and rules 7 to 12 of `docs/specs/m1-ledger.md`, `docs/specs/m1-6-vendor-payments.md`, `docs/specs/d1-look-of-the-screens.md` and `docs/progress/d1-look.md`. What was read of the code before the first change, and what was not, is under "What was read".
- 2026-11-27: The spec's "Current State" holds on `c720c8c`: see "Where the code differed from the spec's Current State".
- 2026-11-27: `make up`, then the world of `make check` built by its four scripts, so that there was something to read and to photograph: every check held.
- 2026-11-28: The three endpoints, `server/ledger/vendors_api.py`, with `bill_status` lifted out of `server/ledger/api.py` and the router mounted, and `server/ledger/tests/test_vendors_api.py` (VP-1 to VP-5): 16 tests, which passed at their first run and were then held to account by the breaks below. `make types` regenerated the schema and its types. Committed as `763738d`.
- 2026-11-28: The two pages, `web/src/pages/Vendors.tsx` and `Vendor.tsx`, the link and its icon in the shell, the two routes, the vendor's name as a link on the bills page, the rules of the style sheet, and their tests (VP-6 to VP-9). Committed as `e0af510`.
- 2026-11-28: The two pages were photographed in scratch at 1440, 1024 and 390 wide, with a search, a search that finds none, a vendor with no bill and a vendor that is not found, and looked at one by one. What was put right from them is under "What the photographs changed".
- 2026-11-28: The browser tests: `web/e2e/zz-vendor-choice.ts`, `web/e2e/zz-vendors.spec.ts` (VP-10), and the two photographs in `web/e2e/zz-look.spec.ts` (VP-11). The whole browser suite was run against the world the four scripts built: `21 passed (22.9s)`, the 18 that existed among them. Committed as `b450fcf`.
- 2026-11-28: After that run the server was asked for the page of "Gonzalez, King and Dodson": one association, Taylor Homeowners Association, two bills, one paid after 26 days, and one open of 125,000 cents, which is `DEMO-0001`, under waiting; and a search for "gonzalez" found two vendors. That is what the spec says the founder should see.
- 2026-11-28: Decision log `0045`, and this file. Committed as `92f06c7`.
- 2026-11-28: The deliberate breaks, one at a time, each put back: 48. One was caught by no test, and a test of the style sheet and a browser test were added for it, as `ed027b4`: see "Deliberate breaks". The two pages were then looked at under print media in a scratch photograph.
- 2026-11-28: The merge gate from a clean state, on `c403a40`: `make check` exit 0 in 2,344 seconds, with 1,721 pytest tests, 283 Vitest tests and 22 Playwright tests. `make check-prod` from the same commit, with a clean working tree: exit 0 in 230 seconds. See "The two gates".
- 2026-11-28: The sixteen photographs of the gate's own run were looked at where this piece changed a screen: `21-vendors`, `22-vendor` and `04-bills`. See "The photographs". Then `make down`.

## Where the code differed from the spec's Current State

Every file, line number and figure the spec's "Current State" gives was looked up on `c720c8c`, and each is as the spec says: the models and their lines, `_BILL_STATUS_SQL` at `server/ledger/api.py:359`, the row's state at `:435`, the bills endpoint at `:455`, the cursor's two functions, `MAX_SAFE_CENTS` and the 500, the statement count at `test_bills_api.py:426`, the four drawings at `Shell.test.tsx:167`, the vendor as text at `Bills.tsx:343`, and the fourteen photographs. In the world the four scripts built, read from its own files: 122 vendors, 24,480 invoices, and for `assoc-001` at 2025-02-28 84 bills of 61 vendors, 1 open, 24 approved and not paid, 59 paid; the first open invoice by `seq` is `vendor-059`'s, and the world's first vendor by key is `vendor-001`, "Gonzalez, King and Dodson".

One thing differs, and it changes nothing that is built:

- **The collation.** The spec says the list comes "by `name` and then `id`" and says nothing of how names compare. The development database compares text by code point (`en_US.utf8` on the image's C library), so a capital letter comes before every small one. The associations are listed the same way. Decision log `0045`, item 5.

Not looked up: that each vendor of the world has invoices for between 11 and 50 associations.

## What was read

Read whole before the first change: `server/ledger/api.py`, `server/tenancy/api.py`, `server/tenancy/models.py`, `server/homeagent/api.py`, `server/conftest.py`, `server/accounts/auth.py`, `server/ledger/tests/test_bills_api.py`, `books.py`, `payments.py`, `conftest.py` and `actors.py` of `server/ledger/tests/`, `server/actions/tests/world.py`, and the two commands that make and change a vendor. Read in part: `server/ledger/tests/test_api.py` (its head, and from the figure too large to its end), `server/ledger/tests/documents.py` (to line 260), `server/ledger/models.py` (the bill, the approval and the payment), `server/ledger/statements_api.py` and `server/documents/api.py` (the query and the size check), `server/actions/api.py` (to line 120), `server/tenancy/tests/test_associations.py`, and the test of `server/portal/tests/test_signin.py` that calls every operation of the schema.

Of the screens, read whole before the first change: `App.tsx`, `Root.tsx`, `main.tsx`, `session.ts`, `money.ts`, `idempotency.ts`, `api/client.ts`, `test/helpers.tsx`, `test/setup.ts`, `shell/Shell.tsx`, `shell/marks.tsx`, `shell/Shell.test.tsx`, `styles.css`, `styles.test.ts`, and of `pages/`: `Bills.tsx`, `Bank.tsx`, `Associations.tsx`, `TrialBalance.tsx`, `Statements.tsx`, `SignIn.tsx`, `Documents.tsx`, `AuditLog.tsx`, `Owners.tsx`, `BoardPackets.tsx` and `packetText.ts`. Of `web/e2e/`: `zz-staff.ts`, `zz-look.spec.ts`, `zz-navigation.spec.ts`, `zz-small-window.spec.ts`, `bills.spec.ts`, `invoice-inbox.spec.ts` and `playwright.config.ts`.

Not read whole before the first change, against the brief, which asks for all of `web/src/` and `web/e2e/`: see "Deviations".

## What the photographs changed

Each was seen in a photograph and put right in the style sheet:

- The search card touched the title: the list has no links under its title to stand between them. The search stands apart from the title.
- In the table of a vendor's bills the association stood a word to a line and the description in four lines: nine columns do not fit beside the navigation at 1440. A cell there is 14px with 10px at its sides, as in the inbox's list, and the association and the description each keep a least width.
- In that table a date stood in the middle of a row of three lines: a cell stands at the top of its row, as on the bills page.
- At 390 by 844 an association's name in the table by association broke into three lines while the card scrolled anyway: it stays on one line.

Seen and left as they are: at 390 by 844 the four links of the navigation stand in two rows, which the spec accepts; at 1024 wide the table of bills scrolls inside its card.

## Edits to existing tests

Every changed line of an existing test, one to a line. Each is a change the spec's rule 4 allows. No other line of an existing test was changed, no test was weakened, skipped or deleted, and no validator, timeout, threshold, snapshot or suppression was touched. Line numbers are those of `c720c8c`. `web/src/styles.test.ts` is not changed: the piece needed no value and no pair.

1. `web/src/shell/Shell.test.tsx:13`: a constant `VENDOR_ID` is added after `DOCUMENT_ID`, for the second of the two rows below.
2. `web/src/shell/Shell.test.tsx:16`: the comment's "three links" is "four links".
3. `web/src/shell/Shell.test.tsx:18`: `MAIN_LINKS` gains `["Vendors", "/vendors"]` after **Associations**: the list of the links of **Main**.
4. `web/src/shell/Shell.test.tsx:34`: the comment's "twelve routes" is "fourteen routes".
5. `web/src/shell/Shell.test.tsx:61`: `ROUTES` gains two rows after the last: `/vendors`, with **Vendors** marked, no tabs and the heading "Vendors", and `/vendors/<id>`, with **Vendors** marked, no tabs and the heading "Vendor".
6. `web/src/shell/Shell.test.tsx:106`: the comment's "its three links" is "its four links".
7. `web/src/shell/Shell.test.tsx:167`: the count of drawings in the header is five, not four: the mark and four icons.
8. `web/e2e/zz-navigation.spec.ts:27`: the comment's "three links" is "four links".
9. `web/e2e/zz-navigation.spec.ts:29`: `PLACES` gains `["Vendors", "/vendors", "Vendors"]` after **Associations**: the list of the links.
10. `web/e2e/zz-small-window.spec.ts:28`: the comment's "one of the three links" is "one of the four links".
11. `web/e2e/zz-small-window.spec.ts:46`: the comment's "the three links" is "the four links".
12. `web/e2e/zz-small-window.spec.ts:52`: the list of the links that must be shown at 390 by 844 gains "Vendors" after "Associations"; the formatter set the four on a line each.
13. `web/e2e/zz-look.spec.ts:9`: an import of `chooseVendor` from `./zz-vendor-choice`, for the new test.
14. `web/e2e/zz-look.spec.ts:12`: the comment's "fourteen screens" is "sixteen screens".
15. `web/e2e/zz-look.spec.ts:20`: the comment's "fourteen photographs" is "sixteen photographs".
16. `web/e2e/zz-look.spec.ts:35`: `NAMES` gains `21-vendors` and `22-vendor` after `14-owner-home`.
17. `web/e2e/zz-look.spec.ts:165`: the new test, "photographs the vendors and one vendor's page", with its three lines, before the last test.
18. `web/e2e/zz-look.spec.ts:166`: the comment's "all fourteen photographs" is "all sixteen photographs".
19. `web/e2e/zz-look.spec.ts:169`: the title's "the fourteen photographs" is "the sixteen photographs".

No query for a link had to be narrowed: every existing test passes with the vendor's name as a link on the bills page. The title of the second test of `zz-look.spec.ts`, "photographs the twelve screens of the staff app", is as it was: that test still photographs twelve.

## Paths changed, against the spec's table

By `git diff --name-status c720c8c`:

| Path | The table's row |
|---|---|
| `server/homeagent/api.py` | the new router, mounted |
| `server/ledger/api.py` | the state's rule lifted into `bill_status`, which `_bill_out` now calls; nothing else |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/App.tsx` | two imports and two routes |
| `web/src/shell/Shell.tsx`, `web/src/shell/marks.tsx` | the link and its icon, and two comments that count |
| `web/src/shell/Shell.test.tsx`, `web/e2e/zz-navigation.spec.ts`, `web/e2e/zz-small-window.spec.ts` | as rule 4 says |
| `web/e2e/zz-look.spec.ts` | as rule 4 says |
| `web/src/pages/Bills.tsx` | the vendor's name as a link |
| `web/src/styles.css` | rules for the two pages, with no colour; two comments that counted three links |
| new: `server/ledger/vendors_api.py`, `server/ledger/tests/test_vendors_api.py`, `web/src/pages/Vendors.tsx`, `Vendor.tsx`, `Vendors.test.tsx`, `Vendor.test.tsx`, `web/e2e/zz-vendors.spec.ts`, `web/e2e/zz-vendor-choice.ts`, `docs/progress/m3-3-vendor-page.md`, `docs/decision-logs/0045-m3-3-choices.md` | the spec's list of new files |

No path the table does not name was changed. Not changed: `web/src/styles.test.ts`, every model, every migration, `server/actions/`, `server/tenancy/`, `db/`, `scripts/`, the `Makefile`, both Compose files, both `Dockerfile`s, `server/world/`, `web/package.json`, `web/package-lock.json`, `server/pyproject.toml`, `server/uv.lock` and `CLAUDE.md`.

## Test counts

| Layer | Before | Now | New |
|---|---|---|---|
| pytest | 1,705 | 1,721 | 16, in `server/ledger/tests/test_vendors_api.py` |
| Vitest | 259 in 21 files | 283 in 23 files | 9 in `Vendors.test.tsx`, 13 in `Vendor.test.tsx`, and 2 more rows of `ROUTES` in `Shell.test.tsx` |
| Playwright | 18 in 13 files | 22 in 14 files | 3 in `zz-vendors.spec.ts`, 1 in `zz-look.spec.ts` |

The spec estimated 14, 16 and 2. Each new test states what it protects, when it fails and what its passing does not show: in its docstring on the server, in a comment above it in the screens and the browser.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose in 48 places, one at a time, and each was put back. Each break is one exact replacement in one committed file, made by a script that stops unless its text matches exactly once and that writes the file's own bytes back; the working tree was compared with the commit before and after each. After a break of the server, `test_vendors_api.py` and `test_bills_api.py` were run; after a break of the screens, `tsc`, Biome and all of Vitest; and where it is marked, the browser files `zz-vendors`, `zz-look`, `zz-navigation` and `zz-small-window`. 47 were caught at once. One, break 46, was caught by no test.

| # | The break | Caught by |
|---|---|---|
| 1 | Days to pay rounded down, not a half up | `test_a_vendors_figures_are_those_of_its_bills`, `test_days_to_pay_is_the_average_rounded_a_half_up`, `test_the_rounding_of_days_to_pay`, `test_the_figures_builder_holds_every_figure_to_the_limit` |
| 2 | The vendor's days are the average of its associations' figures | the first, second and fourth of those |
| 3 | The list sums every bill as paid | `test_vendors_are_listed_by_name_with_their_figures` |
| 4 | A payment is counted in the month of its bill's invoice | `test_a_month_holds_what_was_billed_and_what_was_paid_in_it`, and the figures test |
| 5 | The search minds the letter case | `test_vendors_are_found_by_a_part_of_the_name`, `test_vendors_are_paged_with_a_cursor` |
| 6 | The search is a pattern, so `%` and `_` stand for other characters | `test_vendors_are_found_by_a_part_of_the_name` |
| 7 | A page of the list is chosen in the order the vendors were made | `test_vendors_are_paged_with_a_cursor` |
| 8 | The cursor takes in again the vendor it names | `test_vendors_are_paged_with_a_cursor` |
| 9 | A vendor's bills come oldest first | `test_a_vendors_bills_are_listed_across_associations`, `test_a_vendors_bills_are_paged_with_a_cursor` |
| 10 | The status filter of a vendor's bills is dropped | the same two |
| 11 | A vendor's bills are listed without asking whether the vendor is the company's | `test_a_vendor_of_another_company_is_not_found` |
| 12 | The list sends a figure too large | `test_vendor_endpoints_answer_500_for_a_figure_too_large` |
| 13 | A vendor's figures are checked without the months | that test, and the builder's |
| 14 | The list is open to a visitor with no session | `test_vendor_endpoints_need_a_staff_session_and_no_role` |
| 15 | The list asks once more for every vendor | `test_a_page_of_vendors_is_read_by_one_statement`, `test_the_vendor_endpoints_change_nothing` |
| 16 | In `bill_status`, a bill with an approval and a payment is called approved | `test_a_vendors_bills_are_listed_across_associations`, and two existing tests of `test_bills_api.py` |
| 17 | The search takes 200 characters | `test_vendor_endpoints_refuse_what_is_not_well_formed` |
| 18 | An association's waiting leaves out its open bills | the figures test, and the builder's |
| 19 | Every vendor of the list is said to be active | `test_vendors_are_listed_by_name_with_their_figures` |
| 20 | The associations of a vendor come in the order they were made | the figures test |
| 21 | A count of zero is an empty cell in the list | `Vendors.test.tsx`, "lists the vendors in a table in a card, with their words" |
| 22 | A vendor's name in the list leads to a wrong address | that test; in the browser both tests of `zz-vendors` that were there, and the photographs |
| 23 | An empty search is sent as `q` | four tests of `Vendors.test.tsx` |
| 24 | An inactive vendor has a green pill | two tests of `Vendors.test.tsx`, one of `Vendor.test.tsx` |
| 25 | The search field takes any length | "the field takes 100 characters, and the address's search is asked for" |
| 26 | An answer of 422 is a failure, not "not found" | "says that it is loading, that it failed, and that the vendor was not found" |
| 27 | One bill is written "1 bills" | "the four figures and their small text, for exactly one bill, which is paid" |
| 28 | A zero in the card of four is left empty | "the four figures and their small text, for no bill" |
| 29 | An association's name leads to its trial balance | "the three tables, their columns and their words"; `zz-vendors`, the walk |
| 30 | The filter of a vendor's bills is not sent | the test of the filter, and the test of the bills' own place |
| 31 | The table of bills stands in no card | three tests of `Vendor.test.tsx`; `zz-vendors` at 390 by 844, where the document was 1,059 wide |
| 32 | **Vendors** stands after **Invoice inbox** | all fourteen routes of `Shell.test.tsx`; `zz-navigation` |
| 33 | A place is marked at its own address only, not under it | ten routes of `Shell.test.tsx`, a vendor's page among them, and the test of the link on the bills page; `zz-navigation`, and the walk of `zz-vendors` |
| 34 | The bills page links a vendor by the bill's id | "the bills page shows a bill's vendor as a link to the vendor's page"; the walk of `zz-vendors` |
| 35 | A word is added to the bills page | `look.test.tsx`, the bills page; an existing test of `Bills.test.tsx`; the test of the link |
| 36 | A rule of the vendor's page writes a colour | `styles.test.ts`, "nothing after the first block writes a colour" |
| 37 | The four figures stand in one row at any width | `zz-vendors` at 390 by 844, where the document was 831 wide |
| 38 | The vendor's name is set as HTML | "a name and a description that hold markup are shown as text". The break carried the comment that silences Biome's rule for that line, so that it was the test that was tried |
| 39 | The photograph of a vendor's page is not taken | `zz-look`, "leaves the sixteen photographs in var/look" |
| 40 | A vendor with no bill is shown its three tables | three tests of `Vendor.test.tsx` |
| 41 | The icon of the vendors holds a title | all fourteen routes of `Shell.test.tsx`, and two more |
| 42 | The list's table does not scroll inside its card | `zz-vendors` at 390 by 844, where the document was 873 wide |
| 43 | The rows of a page of the list are put in the order the vendors were made | three tests of the list |
| 44 | The days are counted from the approval, not from the invoice | the figures test |
| 45 | A cursor whose name holds a NUL character reaches the database | `test_vendor_endpoints_refuse_what_is_not_well_formed`, which got a 500 |
| 46 | On paper the search and the four figures are still cards | **no test.** See below |
| 47 | The words for no vendor and for no match are exchanged | two tests of `Vendors.test.tsx` |
| 48 | The state of a vendor stands in the line under the title, not in a pill of its own | the three tests of the name, the line and the pill |

**The one that showed a gap, and what was added.** Break 46 left the search of the vendors and the four figures of a vendor out of the block for paper, against look rule 7, and every test passed: `styles.test.ts` holds the cards that scroll, and neither of these scrolls. Two tests were added, as `ed027b4`. `Vendors.test.tsx` reads the block for paper and holds the two cards and the head of the bills' card to it. `zz-vendors.spec.ts` reads under print media what a browser makes of both pages: no navigation, `main` as wide as the page, and the search, the list's card, the four figures and the three cards of a vendor's tables each no card. The break was made again: both fail.

Not broken on purpose, because they are held by a command and not by a test: a dependency added, and a path outside the table changed. Both are shown by `git diff --name-status c720c8c`, under "Paths changed".

## The two gates

Both were run once, on `c403a40`, the last commit that changes anything but this file. The working tree was clean before and after each. The commits after `c403a40` change this file alone.

**`make check`, from a clean state**, in this worktree's own Compose project, `homeagent-m3-3`, in this order and without `make reset`:

| Step | Result |
|---|---|
| `make down` | exit 0, in 4 seconds |
| `git clean -Xdf -- server web` | exit 0 |
| `docker compose --profile tools build --no-cache` | exit 0, in 34 seconds |
| `make up` | exit 0, in 17 seconds |
| `make check` | exit 0, in 2,344 seconds, which is 39 minutes 4 seconds |

Containers of three other projects were running on the machine when this session began and when the gates had ended; they were not looked at in between. What `make check` ran and counted:

- `make types` wrote `web/openapi.json` and `web/src/api/schema.d.ts`, and neither differed from its committed copy.
- ruff: `All checks passed!`, 361 files already formatted. mypy: `Success: no issues found in 361 source files`.
- pytest: `1721 passed in 2014.28s (0:33:34)`; 1,705 before this piece.
- Biome: `Checked 83 files in 96ms. No fixes applied.`, with no warning. `tsc --noEmit`: no finding. Vitest: 283 passed in 23 files; 259 in 21 before this piece.
- `scripts/check_full_world.sh`: all 12 checks hold, after the first load and after the second.
- `scripts/check_month_close.sh`: the first replay issued 842 commands in 7.766 seconds; `adopt_budget ended executed` and, in the last pass, `(replayed)`; all 55 and all 37 checks hold for each month, and in the last pass all 55 and all 36.
- `scripts/check_invoice_inbox.sh` and `scripts/check_documents.sh`: the file is the pinned one, and both files are the pinned ones.
- Playwright: `22 passed (24.9s)`: the 18 that existed, the three of `zz-vendors.spec.ts` and the new one of `zz-look.spec.ts`. No timing check failed, so none was run a second time.
- The run left sixteen photographs in `var/look/`, each written at its end, and the working tree as committed.

**`make check-prod`**, from the same commit and a clean working tree, under `homeagent-m3-3-prod`: exit 0, in 230 seconds. The three loads gained 25,110, 28 and 0 audit entries; `verify_ledger` and `verify_statements` held for the two months of `assoc-001` and for December 2025 of `assoc-002`, and `verify_documents` for 268 documents and 3,083 sections; the database held what the script asks; the probe's five lines each said `probe: ok`; and `web/e2e/smoke.spec.ts` signed in through Chromium against the production image's built screens: `1 passed (1.2s)`. Afterwards no container and no volume of `homeagent-m3-3-prod` was left, and the development project's three containers were running.

Then `make down`.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. Proposed:

- **In the paragraph that begins "The current specs are"**, after the sentence on the board packet: "Its third piece, the vendors and a vendor's page for staff, is `docs/specs/m3-3-vendor-page.md`."

- **In the row of `make check`**, the sentence that begins "Last, four files named" becomes:

  ```
  Last, five files named `zz-…`, which issue no command: as the admin they follow the side navigation and the tabs of that association, read a packet under print media, open three screens at 390 by 844, photograph sixteen screens into `var/look/`, which git ignores, and find a vendor in the list of the vendors, hold its page to figures worked out from the world's files, and open the list and that page at 390 by 844 and under print media.
  ```

- **A new section after "Packet rules":**

  ```
  ## Vendor page rules

  1. The endpoints of `server/ledger/vendors_api.py` read and write nothing. They read no `created_at`, no audit entry and no date of today: every figure is worked out from the stored days and amounts, so a replayed world reads the same on any day.
  2. A bill's state has one rule, in `server/ledger/api.py`: the fragments of `_BILL_STATUS_SQL` for a statement and `bill_status` for a row. Whoever reads bills anew uses both, and a test holds the new reader to the state the bills endpoint gives the same bill.
  3. Days to pay are worked out from sums, `days_to_pay(sum of the days, number of paid bills)`, a half going up, for an association and for a vendor alike. A vendor's figure is never an average of its associations' figures.
  4. A vendor's totals are sums of the rows of the one statement that gives its table by association, so the two are one reading.
  5. The browser test of a vendor's page opens a vendor whose bills no earlier browser file changes: `web/e2e/zz-vendor-choice.ts` chooses it and names the two that are changed today. Whoever adds a browser file that changes another vendor's bills names that vendor there.
  ```

- **Look rule 7** gains a sentence: "A card that does not scroll is named in the block for paper as well, and a test holds it there: the test of the style sheet reads the cards that scroll, and no others."

## Deviations

- **Not every file of `web/src/` and `web/e2e/` was read whole before the first change.** The brief asks for all of both. What was read whole before it is under "What was read". Read in part before it: `pages/BoardPacket.tsx` (from line 300), `pages/InvoiceInbox.tsx` (its first 120 lines and its class names), `pages/Associations.test.tsx`, `pages/Bills.test.tsx`, `look.test.tsx` and `pills.test.tsx` (their helpers and the tests that read the bills page or a link). Read after the pages were built: `e2e/smoke.spec.ts`, `trial-balance.spec.ts`, `bank.spec.ts`, `statements.spec.ts`, `documents.spec.ts`, `zz-print.spec.ts`, `zz-portal-mock.ts`, and the first 130 lines of `board-packet.spec.ts`. Not read: `pages/statementTables.tsx`, the files of `web/src/portal/`, `api/commands.typecheck.ts`, the generated `api/schema.d.ts` but for the new types, `e2e/portal.spec.ts`, the rest of `e2e/board-packet.spec.ts`, and the page tests not named above, which were searched for every query for a link. All of them pass unchanged.
- **One Python command was run on the host**, against the brief: `python3`, at the end of a pipe, to cut a command's output short. It read standard input and nothing else. Every other Python and Node command ran in a Compose service.
- **Two lines of `docker compose config` were printed**: the project's name, `homeagent-m3-3`, which the brief states, read to make sure every command would act on this project, and the names of the services. No part of `.env`, no environment and no other output of that command was read or printed. One scratch script read the staff password from the server container's own environment to sign in, and did not print it.
- **Commands run on the host.** The brief allows git, docker, make and a shell. `grep`, `sed`, `cut`, `sort`, `uniq`, `wc`, `od`, `head`, `tail`, `cat`, `ls`, `rm`, `mkdir`, `chmod`, `date`, `tr` and `sleep` were used there to read files and command output, to run the breaks and to wait.
- **Scratch files** are in `var/scratch/` of this worktree, which git ignores: logs, the scripts of replacements and of the breaks, photographs, and the draft of this file.
- **Temporary files were written under `web/e2e/` and removed, never committed**: two browser files named `zz-scratch-…`, which took scratch photographs and issued no command.
- **The development database was built once outside the gate**, by the four check scripts of `make check`, and the whole browser suite was run on it once, which changes it as `make check` does. A scratch script then signed in as the admin over HTTP and read the three endpoints; a sign-in writes a session. The gate builds the database anew.
- **The trailer of the commits** is the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`, as the brief and rule 10 of `docs/specs/m1-ledger.md` say. The harness the agent ran in suggested a trailer that names a model; the project's rule was followed.
- **Tests beyond the spec's plan**: the two for paper, added after break 46, and in the walk of `zz-vendors.spec.ts` the order of the list, the chosen vendor's row and the number of its bills (decision log `0045`, item 26).

## Not verified

- **How long the endpoints take on the full world.** `make check` gives books to `assoc-001` alone: 84 bills, and 85 after the browser tests. There the list answered in 13 to 15 ms and a vendor's page and its bills in 16 to 17 ms, timed once from inside the server's container. `make check-years`, which gives books to all 50 associations and 24,480 bills, was not run, so rule 3 of the spec was neither met nor broken: nothing was seen to be slow, and nothing was measured on more. The statements use no index this piece added; none was added.
- **A vendor with bills in several associations, or with more than 50 bills, in a browser.** In the world of `make check` a vendor has bills in one association. Two associations, a second page of bills and the filter are held by the server's tests and by Vitest with stubbed answers; no browser drew them.
- **`make check-years`**, which the founder's session runs before anything that touches the books is merged. This piece posts nothing; it changes `server/ledger/api.py` in one function that reads.
- **The hosted demo.** Nothing was pushed and the host was not touched. The demo holds the year 2025 of `assoc-002` beside `assoc-001`, so there a vendor can show two associations; that was not seen.
- **Paper.** Print is checked by the styles a browser computes under print media, and one scratch photograph of a vendor's page under it was looked at. Nothing was printed.
- **Another browser than Chromium**, a font with weights, and windows other than 1440 by 960 and 390 by 844 in a test. The two pages were looked at 1024 wide in scratch.
- **A database that compares names otherwise than the development one**: the order of the list is the database's.
- **The merge with `docs/specs/m2-2-work-in-view.md`**, which adds links to the same lists and photographs to the same file. It was not read beyond what this piece's spec says of it.
- **`make check` on `main` after the merge**, which is the founder's session's to run.

## For the founder to decide

1. **The text for `CLAUDE.md`** above.
2. **Where the rule of a bill's state stands** (decision log `0045`, item 1). The vendor module imports `_BILL_STATUS_SQL` and `_AFTER_CURSOR_SQL` from `server/ledger/api.py` under their private names, because the spec's table allows one change there. At the merge they can be given public names.
3. **The words of a state and of a fund are written twice**, in `Bills.tsx` and in `Vendor.tsx` (item 11), for the same reason.
4. **The join with the other piece's links.** The lists that both pieces change: `PLACES` in `web/src/shell/Shell.tsx`; `MAIN_LINKS`, `ROUTES` and the count of drawings in `Shell.test.tsx`; `PLACES` in `zz-navigation.spec.ts`; the list of links in `zz-small-window.spec.ts`; `NAMES` in `zz-look.spec.ts`; and the words that count in their comments and in two comments of the style sheet. With seven links, the navigation at 390 by 844 takes more rows than the two it takes with four.
5. **The table of a vendor's bills is set closer than other tables**, 14px, and its association is text and not a link (items 15 and 23). Photograph `22-vendor` shows it.
6. **The list page has no links under its title** (item 12).
7. **A run of `make check-years`**, if the founder wants the two pages timed with every association's books before the merge.
8. **`make check` now writes sixteen photographs** and runs 22 browser tests.

## The photographs

The sixteen are in `var/look/`, which git ignores, written by the gate's own run of `web/e2e/zz-look.spec.ts`, on `c403a40`. Each is the window, 1440 by 960, from the top of the page. The browser that takes them has one weight of its font, so nothing in them is bold. Looked at after the gate: the two this piece adds, and the one of a page it changes.

- `21-vendors.png`. The navigation at the left with **Vendors** filled and a toolbox for its icon. The title, then the search in a card, a field and a filled button, then one table in a card: a vendor's name as a link, its trade in words, "Active" on green, the number of its bills, and what was billed, paid and waits, with an empty cell for a zero. Fifteen of the first fifty rows are in the window. It reads as the associations page does, with the search where that page has its links.
- `22-vendor.png`. The vendor the helper chooses, Salazar and Sons. Its name as the title, "Vendors" under it, then "Landscaping · vendor-005@example.com · 555-0175" and "Active" on green. The four figures in one card, 4,214.04, 1,665.95, 2,548.09 and 17, each with its small text, drawn as the bank's four. Then "By association" with its one row and the association's name as a link, "By month" with its one month, the **Status** filter, and "Bills" with both bills on two lines each, "Approved" on blue and "Paid" on green, and an empty cell where the first has no payment. The foot of that card is at the foot of the window.
- `04-bills.png`. As it was, but that each vendor's name is now a link; a name of three words still takes two lines.

Of the other thirteen, `13-invoice-inbox.png` was looked at, and shows the fourth link in the navigation, as `04-bills.png` does. The rest were not looked at after the gate: this piece changes nothing of theirs but that link.
