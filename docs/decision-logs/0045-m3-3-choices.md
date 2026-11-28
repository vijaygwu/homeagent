# 0045: Choices made while building the vendor's page

Date: 2026-11-28
Decided by: the implementing agent, inside the room `docs/specs/m3-3-vendor-page.md` leaves. Nothing here was put to the founder item by item. Items 1, 2, 12 and 13 are the ones to look at first: where the rule of a bill's state now stands, what "paid" sums in each of the two places that show it, that the words of a state and of a fund are written a second time in `Vendor.tsx`, and that the list page has no links under its title.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The endpoints

1. **The rule of a bill's state stands in two forms, both in `server/ledger/api.py`, and each is used by both endpoints.** The spec offers the fragments of `_BILL_STATUS_SQL` or one function lifted out. Both are used, each for what it fits: the fragments, unchanged, filter the vendor's bills and are the conditions of every count and sum by state (`FILTER (WHERE TRUE AND ...)`), and one function, `bill_status(approved, paid)`, lifted out of `_bill_out`, gives a row its state in both lists. The bills endpoint's answers are as they were: its tests pass unchanged. The vendor module imports `_BILL_STATUS_SQL` and `_AFTER_CURSOR_SQL` under their own names, with the underscore: renaming them is more than the spec's table allows in that file.
2. **What "paid" sums.** In the eleven figures, in an association's five and in the list, `paid_cents` is the sum of the amounts of the bills that have a payment, so `billed_cents` is `paid_cents` plus `waiting_cents` by construction. In the table by month it is the sum of the amounts of the payments dated in the month, as the spec words it, of the payments of the vendor's bills, found through the bill and not through the payment's own `vendor_id`. `pay_vendor_bill` refuses a payment that is not the bill's whole amount, so the two are the same number for everything a command wrote.
3. **A page of the list is chosen before the bills are read.** The one statement takes the page of vendors, by name and then id, in a sub-select with the limit, and joins the bills of those vendors alone. It is still one statement, and it does not group every bill of the company for each page.
4. **The search looks for the text as it is**: `strpos(lower(name), lower(q)) > 0`. There is no pattern, so `%`, `_` and `\` cannot stand for anything, and nothing has to be escaped. A NUL character in `q`, which the database cannot take, answers 422, as the documents' search does it; so does a cursor whose name holds one.
5. **The order by name is the database's own**, as for the associations. The development database compares by code point. The tests name their vendors so that the order is the same however letter cases are compared.
6. **One function for each of the two endpoints reads the figures' rows**: `vendor_list_rows` for the list and `vendor_figure_rows` for a vendor, which runs two statements, by association and by month. With the statement that finds the vendor, a vendor's page is read in three, within the four the spec allows. The vendor is read with `values(...)` of six columns, so the time the row was written is not read.
7. **"A figure of the page"** is taken as written: the list checks the figures of the rows it sends, not of the one row more that only says another page exists. A vendor's answer is checked whole, totals included.
8. **The association's rows carry the days added up, not averaged**: the statement returns, for each association, the sum of the whole days over its paid bills, and `days_to_pay(sum, count)` is worked out from sums in one place for an association and for the vendor.
9. **The router is mounted after the statements'**, beside the ledger's other two, and not at the end of the list, where another piece is likelier to add a line.

### The pages

10. **What the two pages share is exported from `Vendors.tsx`**: `tradeText`, `activeText` and `activePill`, as `choosePeriod` is exported from `TrialBalance.tsx` for the bank page. No file was added for it.
11. **The words and pills of a bill's state and the words of a fund are written out in `Vendor.tsx`**, the same three and two that `Bills.tsx` holds. The spec's table allows one change in `Bills.tsx`, the link, so nothing was exported from it. `Vendor.test.tsx` holds the vendor's page to the words and the classes.
12. **The list page has no links under its title.** The spec names none for it, and names "Vendors" for the vendor's page. The search stands under the title in a card, drawn by the rules of the documents' search, and is shown in every state of the page.
13. **A search in the address longer than the field takes is cut to its first 100 characters**, after its ends are trimmed. The field then shows what was asked for, and the server is not sent a text it would refuse.
14. **A vendor's page, element by element.** The line under the links is `p.vendor-line`; the state is `p.vendor-status` with the pill's classes; the four figures are `div.vendor-figures > dl > div`, each a `dt`, a `dd` with the figure and a `dd.figure-note` with the small text. "By association" and "By month" are each a `caption`, which is the head of the card and the table's name. "Bills" is `h2.vendor-heading` at the head of its card, since the card says "Loading bills…", "Could not load the bills." or "No bills to show." when it holds no table; the table is named by that heading. The **Status** filter stands above that card, as it stands above the table on the bills page.
15. **In the table of bills the association is text.** The spec gives an association's name a link in the table by association and names none here.
16. **A count is written as its digits alone**, with no separator for thousands, in the list, in the tables and in the small texts.
17. **"Load more" that fails takes the rows away** and shows the failure line with "Try again", which reads every page again, on both pages. The associations page does the same.
18. **Going back to a search or a filter already shown shows its rows at once and reads them again behind**, which is the query library's default here; the spec asks that the table "asks apart, at every change of the filter".
19. **The icon is a toolbox**, drawn in `marks.tsx` with the three that were there, with `currentcolor`.
20. **The two routes stand after `/invoices`** in `App.tsx`, and the other routes are as they were and in their order.

### The look

21. **No colour, no value and no pair was added.** The two pages use `--muted` and `--ink` on `--surface`, which the contrast test holds already. `styles.test.ts` is not changed.
22. **The figures of a vendor are drawn by the bank's own rules**: `.vendor-figures dt` and `dd` are added to the selectors of `.reconciliation-summary dt` and `dd`. On a telephone they stand two by two (`minmax(8.5rem, 1fr)`), where the bank's stand one to a row.
23. **The table of a vendor's bills is set closer than other tables**: nine columns do not fit at 1440 otherwise. A cell is 14px with 10px at its sides, as in the inbox's list, stands at the top of its row, as on the bills page, and the association and the description each keep a least width, so that neither stands a word to a line when the card scrolls. Seen in the photographs before and after.
24. **Two comments of the style sheet that counted three links now count four**, and say that on a telephone the four stand in two rows, which the spec accepts.
25. **The rules of the two pages stand before the inbox's**, not at the end of the file: Biome warns when a rule for a cell follows a heavier one, and the file had no warning.

### The browser tests

26. **`zz-vendors.spec.ts` is two tests**: the walk of VP-10 at 1440 by 960, and the two pages at 390 by 844. The walk also holds the first hundred names of the list to the world's names in order, the chosen vendor's row in the list to its figures, and the table of bills to the number of its bills.
27. **The helper works its figures out by other means than the product**: the average of the days with `Math.round`, which rounds a half up, and an amount with `toLocaleString`. It returns the two vendors an earlier browser file changes, and the test holds the chosen one to be neither.
28. **The two photographs are taken in a test of their own that signs in again**, and their names stand at the end of `NAMES`, after `14-owner-home`: the list is held in the order the photographs are taken.

## Why

The spec fixes what is built and what must hold. These are the places where two readings were possible, or where the code beside it showed how it is done here.

## Revisit

- Items 1 and 11, at the merge: the founder's session may give the fragments and the two tables of words public names and one home, which the spec's table did not let this piece do.
- Item 2, when a part payment or a credit can be recorded: "paid" by bill and "paid" by payment then differ.
- Item 5, when a firm's own database compares names otherwise than the development one.
- Item 23, when the table of bills gains or loses a column.
