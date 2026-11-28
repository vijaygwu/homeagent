# M3 piece 3: a vendor's page, for staff

Two screens that show what the firm's associations were billed by a vendor, what they have paid, what waits, and how long payment takes. They read what the ledger already holds. They write nothing.

Shared conventions: `docs/specs/m1-ledger.md` and `docs/specs/m0-foundations.md`. Branch: `m3-3-vendor-page`, cut from the commit of `main` that holds this spec. Design piece 1 (`docs/specs/d1-look-of-the-screens.md`) is on `main`: the pages are drawn in its shell and with its stylesheet, and the ten look rules of `CLAUDE.md` bind this piece. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own. Do not change them, and never run a Compose command against another project.

## Context

Item 11 of the seventeen added to the plan on 2026-11-27 is, in the plan's words, "a vendor's own page: earned, paid, waiting, and how long payment takes". The plan puts it in the vendor portal, which is not built: a vendor has no login. On 2026-11-28 the founder asked for small additions to be specified while three builds ran, and the founder's session chose to build this one first as a page a staff member opens about a vendor (`docs/decision-logs/0044`). The figures and the endpoints are the ones a vendor would be shown, so the portal can use them when it exists.

Who it is for: the owner of a management firm asks "what do we pay this vendor, for which associations, how fast, and what do we still owe". Today that takes opening the bills of each association in turn.

## Current State

Verified on `main` at `1424933`. Where the code differs, the code wins and the difference is reported.

- **Vendors.** `Vendor` (`server/tenancy/models.py:181`, table `vendor`): `id`, `company`, `name`, `trade` (one of twelve, `VENDOR_TRADES`, `:17`), `email` and `phone` (each text or null), `is_active`. A vendor belongs to the company and to no association. Names are unique in a company. The table is fenced by row-level security. `server/tenancy/` is the founder's and is not changed.
- **Bills.** `VendorBill` (`server/ledger/models.py:371`): `association`, `vendor`, `invoice_number`, `invoice_date`, `amount_cents` (above 0), `expense_account`, `description`. A bill is never changed or deleted. Its fund is its expense account's fund.
- **Approval and payment.** `VendorBillApproval` (`:449`, `approved_on`) and `VendorPayment` (`:486`, `paid_date`, `amount_cents`, `method`). A bill has at most one of each. A payment is always for the bill's whole amount (`pay_vendor_bill` refuses another with `amount_mismatch`), is never dated before the approval, and an approval is never dated before the invoice. Nothing voids or reverses a bill or a payment.
- **A bill's state is worked out, not stored**: `paid` when it has a payment, `approved` when it has an approval and no payment, `open` otherwise. The bills endpoint filters by it with the fragments of `_BILL_STATUS_SQL` (`server/ledger/api.py:359`) and works a row's state out again in `_bill_out` (`:435`).
- **The three dates are stored days**: `invoice_date`, `approved_on`, `paid_date`. The times a row was written (`created_at`) are the time of the load or the replay and say nothing about the made-up world's days.
- **What reads bills today.** `GET /api/associations/{association_id}/bills` (`server/ledger/api.py:455`): one association, newest first by `invoice_date` then `id`, a keyset cursor, `limit` 1 to 200 with 50 as default, `status` as a filter. It has no filter by vendor. Three endpoints give a vendor's id and name with something else; none lists vendors.
- **Reading needs a staff session and no role.** The staff's reading endpoints have `auth=StaffSessionAuth()`, which sets the company; the fence does the rest. An id of another company answers 404.
- **Cursors.** `encode_cursor` and `decode_cursor` of `server/tenancy/api.py:37` write and read the pair `[text, id]`. A cursor that does not decode answers 422.
- **Figures too large to send.** The trial balance's builder raises `FigureTooLarge` when its largest figure is above `MAX_SAFE_CENTS` (`server/ledger/api.py:35`), and its endpoint then answers 500 with `{"detail": "figure too large"}` (`:292`).
- **How tests count statements.** `server/ledger/tests/test_bills_api.py:426` counts the statements of a request that name one of the tables it reads, not the session's own.
- **The world.** One vendor bills many associations: for seed 1 at full scale, 122 vendors, 50 associations and 24,480 invoices over two years, and each vendor has invoices for between 11 and 50 associations. Some names hold a comma, and two vendors' names hold "Gonzalez": "Davis, Moreno and Gonzalez" and "Gonzalez, King and Dodson" (`vendor-001`).
- **What `make check` leaves.** Only `assoc-001` has books, through February 2025. Before the browser tests it holds 84 bills of 61 vendors: 1 open, 24 approved and not paid, 59 paid. `web/e2e/bills.spec.ts` then approves and pays the one open bill, which is the first open invoice by `seq` in `events.jsonl` at the day the replay went through, and `web/e2e/invoice-inbox.spec.ts` records one more, `DEMO-0001`, for the world's first vendor by key. The demo, and not `make check`, also holds the year 2025 of `assoc-002`.
- **The screens.** `web/src/shell/Shell.tsx` draws `nav` named **Main** from the list `PLACES`, three links, each with an icon from `web/src/shell/marks.tsx`. `web/src/shell/Shell.test.tsx` lists those links, lists every route of the staff app in `ROUTES` and draws each with every data request answered 500, where it needs a heading of level 1, and counts four drawings in the header, the mark and three icons (`:167`). `web/e2e/zz-navigation.spec.ts` and `web/e2e/zz-small-window.spec.ts` list the links too. `web/e2e/zz-look.spec.ts` photographs fourteen screens: its last test holds what was taken equal to its list `NAMES`, in order. The browser files run one at a time in the order of their names. `web/src/pages/Bills.tsx:343` shows a bill's vendor as text. `formatCents` (`web/src/money.ts`) writes zero as an empty string; `amountText` (`web/src/pages/packetText.ts:53`) writes it `0.00`. A page that cannot show its data keeps its heading and its page links and says so under them, as `web/src/pages/BoardPacket.tsx:337` does.
- **Another piece adds links to the same list.** `docs/specs/m2-2-work-in-view.md`, which is being built, gives **Main** three more links and `zz-look.spec.ts` four more photographs. The founder's session joins the lists at the second merge.

## Proposed Change

### The figures

All are worked out from the stored rows as they are when asked, for every association of the company. No figure depends on today's date.

For one vendor:

| Name | What it is |
|---|---|
| `bill_count`, `billed_cents` | the number and the sum of its bills |
| `paid_count`, `paid_cents` | of its bills that have a payment |
| `approved_count`, `approved_cents` | of its bills that are approved and not paid |
| `open_count`, `open_cents` | of its bills that are neither |
| `waiting_count`, `waiting_cents` | approved and open together |
| `days_to_pay` | over its paid bills, the whole days from `invoice_date` to `paid_date`, averaged and rounded to a whole day, a half going up: `(2 * sum + n) // (2 * n)` for `n` paid bills. `null` when it has none |

So `billed_cents` is `paid_cents` plus `waiting_cents`, always. These are the eleven figures.

For each association the vendor has a bill in, five of them, over its bills in that association: `bill_count`, `billed_cents`, `paid_cents`, `waiting_cents` and `days_to_pay`. The vendor's `days_to_pay` is over all its paid bills together, and is not an average of the associations' figures.

For one vendor by month: for each month in which it has a bill dated or a payment dated, `billed_cents`, the sum of the bills whose `invoice_date` is in the month, and `paid_cents`, the sum of the payments whose `paid_date` is in the month. A month with neither is not listed.

### Three endpoints

In a new module `server/ledger/vendors_api.py`, with a router of its own mounted in `server/homeagent/api.py` as the others are. Each needs a staff session and no role, reads under the company the session sets, and writes nothing. Where this spec counts statements, it counts as the bills endpoint's test does: those that name `vendor`, `vendor_bill`, `vendor_bill_approval` or `vendor_payment`.

**`GET /api/vendors`**: the company's vendors, by `name` and then `id`, those with no bill among them.
- Query: `q` (optional, 1 to 100 characters after its ends are trimmed: only vendors whose name holds it, whatever the letter case, with `%`, `_` and `\` taken as themselves), `cursor`, `limit` (1 to 200, 50 when left out).
- 200: `VendorPage {items: VendorListOut[], next_cursor}`. `VendorListOut`: `id`, `name`, `trade` (text), `is_active`, `bill_count`, `billed_cents`, `paid_cents`, `waiting_cents`.
- One statement, whatever the number of vendors or bills.
- 500 with `{"detail": "figure too large"}` when a figure of the page is above `MAX_SAFE_CENTS`.

**`GET /api/vendors/{vendor_id}`**: 200 `VendorDetailOut`.
- `id`, `name`, `trade`, `email` (text or null), `phone` (text or null), `is_active`.
- `totals`: the eleven figures.
- `by_association`: by the association's name and then id: `association: {id, name}` and the five figures.
- `by_month`: newest first: `month` (written `YYYY-MM`), `billed_cents`, `paid_cents`.
- `totals` and `by_association` are of one reading: every figure of `totals` is worked out from the rows of the one statement that gives `by_association`.
- 404 with `{"detail": "not found"}` for an id that is no vendor of the company. 500 as above.
- At most four statements, whatever the number of bills, associations or months.

**`GET /api/vendors/{vendor_id}/bills`**: the vendor's bills in every association, newest first by `invoice_date` and then `id`, with the cursor of the bills endpoint.
- Query: `status` (`open`, `approved` or `paid`, optional), `cursor`, `limit` (1 to 200, 50 when left out).
- 200: `VendorBillPage {items: VendorBillOut[], next_cursor}`. `VendorBillOut`: `id`, `association: {id, name}`, `invoice_number`, `invoice_date`, `description`, `amount_cents`, `fund` and `status` (typed as `BillOut` of the bills endpoint types them), `approved_on` (a day or null), `paid_date` (a day or null).
- 404 as above. At most two statements: one that finds the vendor and one that reads the page.

Every one answers 401 with no session and 422 for a query or an id that is not well formed, as the bills endpoint does.

A bill's state follows the rule of the bills endpoint. The filter uses the fragments of `_BILL_STATUS_SQL`, or one function this piece lifts out of `server/ledger/api.py` for both; VP-3 holds the two endpoints to the same state for the same bill.

### Two pages

Both are drawn in the shell and follow the look rules. A date is shown as it is stored (`YYYY-MM-DD`) and a month as `YYYY-MM`. In a table an amount is written with `formatCents`, so a zero is an empty cell, as in the other tables. Nothing the server sends is set as HTML.

**`/vendors`** (`web/src/pages/Vendors.tsx`). Heading "Vendors".
- A field labelled "Search vendors", which takes 100 characters and no more, with a button "Search". The search is kept in the address as `?q=`, with its ends trimmed; an empty field leaves `q` out of the address and of the request.
- One table in a card: **Name** (a link to the vendor's page), **Trade**, **Status**, **Bills** (the count), **Billed**, **Paid**, **Waiting**.
- "Load more" while there is another page.
- While loading, "Loading vendors…". With no vendor and no search, "No vendors yet.". With a search that finds none, "No vendor matches.". On a failure, "Could not load the vendors." with a button "Try again".

**`/vendors/:vendorId`** (`web/src/pages/Vendor.tsx`). Page links: "Vendors".
- While loading, on a failure and when the vendor is not found, the heading is "Vendor", and under the page links stands "Loading vendor…", or "Could not load the vendor." with a button "Try again", or "This vendor was not found.". An answer of 404 or of 422 is "not found".
- Otherwise the heading is the vendor's name. Under the page links one line of text: the trade, then the email and the phone where the vendor has them, with " · " between them. After the line, in an element of its own, the status as a pill.
- A card of four figures, as the bank page's card of four is drawn: **Billed**, **Paid**, **Waiting** and **Days to pay**. The three amounts are written with `amountText`, so that a zero is `0.00`. Under each, in small text: "N bills", "N paid", "N open, N approved" and "average of N paid bills", with "1 bill" and "average of 1 paid bill" for one. With no paid bill, **Days to pay** shows "—" and "no paid bill yet".
- A table **By association**: **Association** (a link to that association's bills page), **Bills**, **Billed**, **Paid**, **Waiting**, **Days to pay** ("—" where there is none).
- A table **By month**: **Month**, **Billed**, **Paid**.
- A table **Bills**, with a **Status** filter (All, Open, Approved, Paid) kept in the address as `?status=`, as the bills page keeps it: **Invoice date**, **Association**, **Invoice number**, **Description**, **Fund**, **Amount**, **Status**, **Approved**, **Paid**, the last two the days. "Load more" while there is another page. When the filter finds none, "No bills to show.". A bill with no approval or no payment has an empty cell there. The page's three states follow the vendor's request alone; the table asks apart, at every change of the filter and at "Load more", and in its own place stand "Loading bills…" while it loads and "Could not load the bills." with a button "Try again" when it fails.
- For a vendor with no bill: the card with its zeros, and in place of the three tables the one line "No bills yet."

The words of a trade and of a state:

| Stored | Shown |
|---|---|
| `landscaping`, `pool`, `roofing`, `plumbing`, `electrical`, `painting`, `paving`, `janitorial` | the word with a capital first letter |
| `hvac` | HVAC |
| `pest_control`, `tree_service`, `general_handyman` | Pest control, Tree service, General handyman |
| `is_active` true, false | Active (green pill), Inactive (grey pill) |
| `open`, `approved`, `paid` | Open, Approved, Paid, with the pills the bills page gives them |
| a fund's code | the words the bills page shows for it |

**The shell.** `PLACES` gains **Vendors** (`/vendors`) after **Associations**, with an icon drawn in `marks.tsx`. It is marked at `/vendors` and under it. The vendor's page has no tabs: it is not an association's page.

**The bills page.** A bill's vendor becomes a link to the vendor's page, with the same words.

### What the founder should see

After `make check`, signed in as any staff member: **Vendors** in the side navigation; 122 vendors in name order, 50 at a time; a search for "gonzalez" that finds two; the page of "Gonzalez, King and Dodson" with one association, Taylor Homeowners Association, one paid bill, paid after 26 days, and the open bill `DEMO-0001` of 1,250.00 under **Waiting**; and a vendor's name on the bills page of that association that opens the same kind of page.

## Acceptance Criteria

- **VP-1.** The figures. On books built by commands in the test, with one vendor billed in two associations of a company and bills in each of the three states: each of the eleven figures is the one worked out in the test from what was recorded; each association's five are those of its own bills, in the order of the associations' names; `billed_cents` equals `paid_cents` plus `waiting_cents`; each count and sum of `totals` equals the sum of the rows of `by_association`; `days_to_pay` is `null` with no paid bill, 2 for paid bills of 1 and 2 days, 0 for a bill paid on its invoice's day, and, with bills of 1 and 1 days in one association and of 2 days in the other, 1 for the first, 2 for the second and 1 for the vendor; `by_month` puts a bill in the month of its `invoice_date` and its payment in the month of its `paid_date` when the two differ, lists no month with neither, and is newest first.
- **VP-2.** The list. Vendors come by name and then id, a vendor with no bill among them with zeros; `q` finds by a part of the name in any letter case, and `%`, `_` and `\` in `q` find only names that hold them; 120 vendors made by the test, with those the fixture has, come at `limit` 50 in pages with no vendor twice or missing; the page is read by one statement whether the company has 3 vendors or 120 more.
- **VP-3.** A vendor's bills come newest first across associations, each with its association's name, its fund, its state and its two days; `status` filters; the cursor pages them with no bill twice or missing; and for every bill the state equals the one `GET /api/associations/{id}/bills` gives it.
- **VP-4.** Fences. Each endpoint answers 401 with no session; a read-only member reads all three; a vendor of another company is in no list and answers 404 on the other two, also with `status` and `limit` given; a bad `status`, `limit` or `cursor`, a `q` that is empty or longer than 100 characters, and an id that is no id answer 422; and a sum above `MAX_SAFE_CENTS` answers 500 with `{"detail": "figure too large"}` on the list and on the vendor. No command can record such a sum, so the test replaces the function that reads the rows, as `server/ledger/tests/test_api.py:504` does for the trial balance; the module has one such function for each of the two endpoints.
- **VP-5.** Nothing is written. Each endpoint leaves every table's row count as it was, and reads within the number of statements this spec gives it.
- **VP-6.** The list page: the table's columns and words as above, in a `div.table-card`; a zero amount as an empty cell and a count of zero as `0`; the name links to `/vendors/<id>`; the status is a pill of the stated colour; the search asks with `q`, keeps it in the address, leaves it out when empty and shows "No vendor matches." for none; "Load more" asks with the cursor; the loading, empty and failure words as stated; a name that holds `<b>` is shown as text.
- **VP-7.** The vendor's page: the heading "Vendor" with each of the three states' words, for a 404 and for a 422 the same; then the name as heading, the line under it, with and without an email and a phone, and the pill; the four figures with their small text for a vendor with several paid and waiting bills, for one with exactly one bill, which is paid, for one with no paid bill and for one with no bill; the three tables with their columns, each in a `div.table-card`, with "—" for no days; the filter kept in the address, "Load more" asking with the cursor and the status, "No bills to show.", and the table's own loading and failure words while the vendor stays shown; an association's name links to its bills page; the page link "Vendors".
- **VP-8.** The shell: **Main** holds **Vendors** after **Associations**, with an icon hidden from assistive technology, marked at `/vendors` and at a vendor's page, and no tabs there. `Shell.test.tsx` holds the new list, the two routes in `ROUTES` and five drawings; the two browser files hold the new list.
- **VP-9.** The bills page shows a bill's vendor as a link to `/vendors/<vendor id>` with the vendor's name as its words, and its text is as it was.
- **VP-10.** In the world as `make check` leaves it, `web/e2e/zz-vendors.spec.ts`, which issues no command. A helper, `web/e2e/zz-vendor-choice.ts`, reads the world's files and chooses the vendor: the first by key that, at the day the replay of `assoc-001` went through, has at least one paid bill and at least one approved and unpaid bill there; the test holds that it is neither the vendor of the first open invoice by `seq` at that day nor the world's first vendor by key, the two whose bills an earlier browser file changes. The test, from **Main**, opens the list and finds 50 rows and 100 after "Load more"; searches for the chosen vendor's name; and on its page finds **Billed**, **Paid**, **Waiting** and **Days to pay** and the numbers in the four small texts equal to figures the test works out itself from `events.jsonl`, and one row under **By association**. It then opens the bills page of `assoc-001` and follows a vendor's name to that vendor's page. Last, at 390 by 844, each of the two pages is no wider than the window: the document's `scrollWidth` is at most its `innerWidth`.
- **VP-11.** `zz-look.spec.ts` photographs two more screens into `var/look/`, in a test of its own before its last: `21-vendors` and `22-vendor`, the second of the vendor the helper chooses.
- **VP-12.** The look rules hold: `web/src/styles.test.ts` passes, with any value or pair this piece needs added to it; nothing is asked of another origin.
- **VP-13.** `make check` and `make check-prod` exit 0 from a clean state, and `web/openapi.json` and `web/src/api/schema.d.ts` are the generated ones.

## Testing Plan

Each new test carries the three lines `protects=`, `fails_when=` and `no_claim=`, as the tests of the ledger do.

- Server, `server/ledger/tests/test_vendors_api.py`: VP-1 to VP-5, on books built with the helpers of `server/ledger/tests/` (`new_books`, `new_bill`, `approve`, `pay_bill`) and the two companies of `server/conftest.py`, whose fixture already gives each company one vendor with a paid bill. `new_vendor` takes no name, so a test of order or of search makes its vendors with `create_vendor`.
- Screens, Vitest: `Vendors.test.tsx` and `Vendor.test.tsx` with stubbed answers (VP-6, VP-7), the shell (VP-8), the link on the bills page (VP-9).
- Browser: VP-10 and VP-11.
- After the tests pass, at least twelve deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test.

Estimate: 14 server tests, 16 Vitest tests, 2 browser tests.

## Shared files this piece may change

| Path | What for |
|---|---|
| `server/homeagent/api.py` | mount the new router |
| `server/ledger/api.py` | only to lift the state's rule into one function, if the builder chooses that; the bills endpoint's answers do not change |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/App.tsx` | two routes |
| `web/src/shell/Shell.tsx`, `web/src/shell/marks.tsx` | the link and its icon |
| `web/src/shell/Shell.test.tsx`, `web/e2e/zz-navigation.spec.ts`, `web/e2e/zz-small-window.spec.ts` | as rule 4 says |
| `web/e2e/zz-look.spec.ts` | as rule 4 says |
| `web/src/pages/Bills.tsx` | the vendor's name as a link |
| `web/src/styles.css`, `web/src/styles.test.ts` | rules for the two pages, with no colour; a new value or pair only if one is needed |

New: `server/ledger/vendors_api.py`, `server/ledger/tests/test_vendors_api.py`, `web/src/pages/Vendors.tsx`, `Vendor.tsx`, their tests, `web/e2e/zz-vendors.spec.ts`, `web/e2e/zz-vendor-choice.ts`, `docs/progress/m3-3-vendor-page.md`, `docs/decision-logs/0045-m3-3-choices.md`.

Not changed: any model, any migration, `server/actions/`, `server/tenancy/`, `db/`, `scripts/`, the `Makefile`, a Compose file, a `Dockerfile`, `server/world/`, `CLAUDE.md`.

## Rules for this piece, on top of the parent's

1. No model, no migration, no command, no new dependency. If the piece seems to need one, stop and report.
2. Nothing is written by any code of this piece, and nothing reads a `created_at`, the audit log or today's date. The founder's session reads the module for this at the merge.
3. An index is not added. If a page is slow on the full world, measure it, report the figures and stop: an index is a migration, which is the founder's.
4. An existing test is changed only in these places. Every such change is listed with its file, line and reason, and any other change to an existing test is a reason to stop and report.
   - `web/src/shell/Shell.test.tsx`: its list of the links of **Main**, two rows more in `ROUTES`, the count of drawings from four to five, and the words "three" and "twelve" in a title or a comment.
   - `web/e2e/zz-navigation.spec.ts` and `web/e2e/zz-small-window.spec.ts`: their lists of the links, and the same word.
   - `web/e2e/zz-look.spec.ts`: two names more in `NAMES`, the new test before its last, and the word "fourteen" in a title or a comment.
   - `web/src/styles.test.ts`: a value or a pair added to the lists it holds, if this piece needs one.
   - A query for a link, by name or all of them, that is narrowed to `main`, to a `nav` or to a table's cell because the bills page now has links it did not have.
5. The look rules bind the two pages. No word is added to a page that exists, and the bills page's text is as it was.
6. Choices this spec leaves open go in `docs/decision-logs/0045-m3-3-choices.md`. Progress, with the edits to existing tests, the paths changed, the deliberate breaks and the text proposed for `CLAUDE.md`, goes in `docs/progress/m3-3-vendor-page.md`.

## Known limits accepted for this piece

- A vendor does not see this page. It is the staff's until the vendor portal is built.
- The figures are of all time. There is no choice of a year or a span; the table by month is what shows one month.
- "Waiting" has no age, since an age needs today's date and the made-up world's days are in 2025 and 2026.
- A vendor's name is the one it has now; a bill does not keep the name it was recorded under.
- The list is read with a join over every bill of the company. The full world has 24,480 invoices, the demo holds those of two associations, and nothing here was measured on more.
- At 390 pixels the four links of **Main** stand in two rows.

## Rollback Plan

The piece adds three reading endpoints, two pages and one link. Reverting its merge commit removes them and leaves no data behind.

## Out of Scope

A vendor's login and the vendor portal; a vendor's choice of how to be paid (item 10); the clean-up list for vendor records (item 12); editing a vendor from these pages; export to a file; a vendor's insurance or tax forms.

## Related

`docs/plans/2026-11-23-agent-first-hoa-platform.md` (item 11 of the additions of 2026-11-27), `docs/decision-logs/0040` (the seventeen items), `0044` (this piece first as a staff page), `docs/specs/m1-6-vendor-payments.md` (bills, approvals and payments), `docs/specs/d1-look-of-the-screens.md` (the shell and the look), `docs/specs/m2-2-work-in-view.md` (the other piece that adds links to **Main**).
