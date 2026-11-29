# 0056: Choices made while building the association in view

Date: 2026-11-28
Decided by: the implementing agent, inside the room `docs/specs/u1-the-association-in-view.md` leaves. Nothing here was put to the founder item by item. Items 9, 14, 21 and 24 are the ones to look at first: how old an answer the header may show when an association is entered again; why the search field holds its own text; that comments outside the lines rule 4 lists were left as they were, though some now say what is no longer so; and that the formatter was run with `--write` in the `web` service.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The two readings

1. **The list reads the months once and hands them to `tally`.** `tally(scope, months=None)` and `_books(scope, months=None)` take a `BookMonths` a caller has read with `book_months(scope)`; with none handed in they read it themselves, as before, at the same place among their statements. So the board and the queue answer what they answered and ask as often as they did, and the list does not read the two months of every association twice. The spec leaves how the functions are cut to the builder.
2. **`book_months` returns a `BookMonths`**: two maps by association, `earliest_open` and `latest_closed`, of `Month` (the period's id, its association and its first day). `_Month` lost its underscore, since a public function returns it. `_Books` keeps its two maps under the names it had.
3. **`closing_cash(period_ids)` answers by month and then by the fund's code**, `operating` and `reserve`, which are the keys of `CASH_ROLES`: the function turns `CASH_ROLES` round and writes no role's name. The endpoint names the two funds by their codes. A month with no stored balance is not in the answer; a closed month always has them, since the close writes one for every account.
4. **The list's scope is every association and no item of none**: `Scope(association_ids=None, unplaced=False)`. `tally` then does not count the invoice emails at all, and a test holds that the list sends no statement that names `inbound_email`.
5. **A cash figure is refused by its size**: `abs(cents) > MAX_SAFE_CENTS`, as the reconciliation refuses its figures, since a cash balance is signed. The test tries one cent over on each side and in each account, and exactly the largest figure, which is sent.
6. **The header's reading asks three statements of the association**: one for its row with the number of its units, by a join and a count, and the two of `book_months` for that one association. It reads no bill, proposal, bank statement or stored balance.
7. **The schemas** are `AssociationInViewOut`, the spec's name, for the header; `AssociationListItemOut`, which extends it with the four fields more; and `AssociationListOut`, `{items}`. `kind` is the three kinds `GET /api/associations` names, and `state` a string, as there.
8. **U1-6's "with none"** is a company that holds one statement of an open month that is not reconciled. With no statement of an open month at all, Django sends no statement for the reconciliations of an empty list, so the list then asks once less, as the board does: 15 statements against 16. `tally` is not this piece's to change. The test compares 16 with 19 and says so in its card; the four figures are in the progress file.

### The header

9. **The header's query keeps the app's defaults**: no answer is fresh, and an answer is kept for the cache's five minutes. So when an association is entered again the header asks again, as the spec requires, and shows the last answer of that same association while the new one is on its way; a new answer replaces it. Another association's answer is never shown: the key holds the association's id, and a key with no answer shows "Loading the association…". The other way, to drop the answer when the header leaves, would show "Loading the association…" for a moment at every entry.
10. **The header is drawn on the page's own ground, with no card**: one row that wraps, the name at 20px in the ink, the kind's pill, and the units and the two months at 13px in the quiet ink, with **Change association** at the end of the last line. So on paper there is no ground to take away. The classes are `header-fact`, for the units and a month, and `header-status`, for what the header says while it waits, when it fails and for no association.
11. **Every part of the header is a child of the `section`**, so that the rule for paper can name "every child but its heading": `.association-header > :not(h2)`.
12. **A failure is said in the quiet ink, with a small button**, and not in the red of an error: by the spec it is no alert.
13. **The tab's click is an `onClick` on the tab's own link**: `event.detail > 0` calls `blur()` on the link. A press of a pointer counts its presses from one; Enter clicks with a count of zero. Neither the code nor its comment in `Shell.tsx` holds the word the repairs' test forbids.

### The list

14. **The search field holds its own text, and the address follows it.** The router commits a change of the address in a transition, so a field whose value was read back from the address would lose keystrokes. The field's text is what the rows are found by; each change replaces `q` in the address. When the address changes and not by this page, by a link or by the browser's Back, which the router calls `PUSH` and `POP`, the field takes the address's text; the page's own changes are `REPLACE` and leave the field alone.
15. **Name is sorted by the server's order**, which is by name: A to Z is the answer as it came, and Z to A that order turned round. The page compares no name itself, so the list never stands in another order than the server's collation gives. Kind and State are compared by their characters' codes, a closed month as it is written, `2025-02`, and a number as a number. The sort is stable, and a second press turns the comparison round and not the rows, so rows with equal values keep the server's order both ways.
16. **`?sort=name&dir=asc` is the list at rest**, as no `sort` is: a press on **Name** then sorts Z to A. Only the page's own presses clean the address: an unknown `tab`, a `dir` with no `sort` and a `sort` that is none of the eight are read as nothing and left where they stand.
17. **The search is a field of the kind `search`, at most 24rem wide** and as wide as the window below that, in `div.filters.association-search`. "No association matches." is a `p.status`, as the page's other states are.
18. **The arrow points up where the column rises down the page and down where it falls.** A heading under the pointer is underlined: another ink there would be a pair of text and ground the look's test does not hold.
19. **Two classes were added for spacing**: `associations-page` on the list's `section` and `association-search` on its filters. A page with no line of links under its title has what follows the title 18px under it: on the list by `.associations-page > h1 + …`, and on a page of an association by `.tabs ~ main h1 + …`, which names the filters, an error, the owners' address, the documents' search and a drafted report. The pages of an association are told by the tabs before `main`, so no page's markup was given a class for it, and no other page's look changes.
20. **The list keeps the query key `["associations"]`**; the header's is `["association-header", <id>]`, by `associationHeaderKey`.

### Tests

21. **A comment outside the lines rule 4 lists was left as it was**, as the repairs piece left one (`docs/progress/c1-repairs.md`): where a listed range begins at a test's first line, the comment or the card above it stays, though it may now say what is no longer so, and a new comment inside the range says what the test holds now. The progress file lists each such comment for the founder.
22. **`associationRow` of `web/src/test/helpers.tsx` makes a row for the stubs** of the files this piece alone changes. In the files the sibling also changes, `TrialBalance.test.tsx`, `Bills.test.tsx` and `pills.test.tsx`, the row is written out, so that no import line of theirs is touched.
23. **Tests the spec does not name**: that invalidating `associationHeaderKey` asks again; that the field follows a link and the browser's Back; that the list reads no invoice email; and that the list, the header and the board follow when the one function that finds a month is replaced. U1-14 has a new test in `Documents.test.tsx`, for a document at its own address, and in `Owners.test.tsx`, for the page's three states.
24. **The formatter was run in the `web` service with `--write`** (`npx biome format --write`) on the files of this piece, in place of formatting by hand. It runs in a Compose service and changes layout only; no existing file it was run on changed but in lines this piece wrote.
25. **The browser test of U1-17 waits for the Bank page to be drawn before it presses Enter on Change association.** Without the wait the press came between the address's change and the shell's next drawing, and the link still named the tab before. A person cannot press that fast; the test now waits for what a person sees.

### Found while looking and while breaking

26. **The header is 28px tall at the least**, in every state (`min-height: 28px`). The scratch photographs showed the tabs and the page under them move down by six pixels when the answer came, and by two more for the failure's button. Nothing holds that height but the eye.
27. **A later reading that fails is said, and the earlier answer is not kept in view.** The header looks at the failure before it looks at an answer, so after a second reading has failed it says "Could not load the association." with "Try again", and not the name and the months of a reading that may be old. A deliberate break showed that no test held it; `AssociationHeader.test.tsx` now does. This narrows item 9: the last answer is shown while a new reading is on its way, and not after that reading has failed.
28. **The sources of `AssociationHeader.tsx`, `Associations.tsx` and `marks.tsx` are read by a test** for a colour and for HTML set from a string (`dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`). The style sheet's own test holds the rules; this one holds the three files a rule of the look could be broken in without the style sheet.
29. **The list's two extra lines in U1-6's test**: no statement names `inbound_email`, and exactly two statements read a month of each association. Two deliberate breaks change no answer and only have the list ask more, and the comparison of the list with itself would not have shown either.

### The join with the close desk

30. **The close desk has the header read again after approvals, and not after a rejection or a plain reading.** The card has a second callback, `onApproved`, beside `onRefresh`: the page invalidates `associationHeaderKey(associationId)` and reads the desk again. It is called once, after the steps were sent, whether the last was carried out or not: a step before the one that stopped may have changed the books. A rejection closes no month. The reading the card makes before it sends anything marks nothing, so a press that sends nothing asks the header nothing.
31. **The close desk's whole line of links goes, and not a part of it.** Its three links are the side navigation's **Associations** and the tabs **Trial balance** and **Bank**, so by the spec's rule none stays, and a line with no link is no line.
32. **That the header and the list follow a close is held in the close desk's browser file**, by lines there before the press, after it and at the file's end, and by one Vitest test of the page, which holds that the header's answer is marked. A browser file of this piece's own could not: the first run of the browser files meets a world in which no month of that association is prepared, and nothing under `web/e2e/` may name the desk.
33. **This piece's browser file reads the header on the Close page of `assoc-001`**, the eighth tab, and presses nothing there. `zz-navigation.spec.ts` opens the same page in the same run.
34. **What stands first under the close desk's title is set 18px under it** by the one rule the other pages of an association with no line of links have, which gained `.close-month`. A line of status and an error were in that rule or stand off by their own padding.

## Why

- The spec fixes what the two readings answer, what the header and the list hold, and where each line of links goes. These are the places it leaves open, or where the code as it stands asked for a choice.

## Tradeoffs accepted

- Item 9: for the moment a second reading takes, the header can show the months it showed at the last visit.
- Item 14: the page keeps the field's text in two places, and holds them together by how the router says the address changed.
- Item 21: some comments above tests this piece changed now describe the page as it was.
- Item 27: when a second reading fails, a person who saw the association's name a moment ago sees a failure in its place until "Try again" answers.
