# 0060: Choices made while building the money pages

Date: 2026-11-29
Decided by: the implementing agent, inside the room `docs/specs/u6-money-pages.md` leaves. Nothing here was put to the founder item by item. Items 6, 7, 13, 15, 16, 18 and 27 are the ones to look at first: that what a page adds is added before anything is drawn, that the income statement's differences are refused as the balance sheet's totals are, how the sum is drawn, where "Total" stands, that a rule is drawn only over a cell that holds a figure, that a statement with no line still has its table, and the room under a table that ends its card. Of the join with the sibling piece, items 35 and 36: how the day a month was reconciled is taken, and that "Reconciled" joins the table of states.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### Money and days

1. **`tableCents` and `figureCents` stand on `formatCents`**, which is not changed. A private function writes an amount that is not zero, with the digits `formatCents` writes and parentheses around a negative one; the two differ in their zero alone. So the grouping of the digits is written once, and what `formatCents` refuses the two refuse.
2. **The dash is written as an escape**, `"\u2013"`, in `money.ts` and in every test that expects it, so that a reader sees which dash it is: an en dash, and no hyphen.
3. **`addCents` holds each term, each step and the result**, in the order the terms are given. An amount is taken away by adding it with its sign turned, which is exact for every whole number a browser holds. `addCents()` of nothing is 0. Three amounts that pass above the largest exact number on their way are refused in one order and added in another: the page gives them in the order the sum is written.
4. **`daysBetween` counts with day numbers.** Each day gets a number: the days of the years before it, their leap days, the days of its year's months before it, and its own. The leap days before a year are three whole quotients, each taken with `Math.floor`. The spec's "the page divides nothing" is said of money; a count of days is no amount, and the quotients are whole numbers. The year 0000, which the pattern takes, is a leap year by the same rule.
5. **`dayInFull` cuts the year off by its length**: a month in words ends in a space and the four digits of the year, and what stands before them is the name.

### What a page adds

6. **What a page adds is added before anything is drawn**, in one plain function that a page calls inside a `try`: `sumsOf` of `Bank.tsx`, and `balanceSheetOf` and `incomeStatementOf` of `statementSheets.tsx`, which give the statement as rows ready to be drawn. A `RangeError` there is shown as the page's own failure to load, with "Try again". The reason: a component that added while it was drawn would throw inside React, where a page cannot say anything. A `RangeError` from a single amount that is no whole number, which the server never sends, is still thrown while the page is drawn, as it is on every other page.
7. **The income statement's differences are refused as the balance sheet's totals are.** A difference is `addCents(actual, -budget)`, and where it cannot be held exactly the page says "Could not load the statement." The spec says so of the balance sheet; an actual and a budget of opposite signs, each of which the server may send, can pass the largest exact number as well, and a rounded difference must not be shown as money.

### Where things are written

8. **The cell of a figure and the heading of a sheet stand in `statementSheets.tsx`**, as `FigureCell` and `SheetHead`, and the Bank page takes them from there. The spec's list of new files has no file for what the two pages share, and both parts are tables' parts.
9. **The page has its own copy of a fund's section and of a verdict**, in `statementSheets.tsx`. Nothing is imported from `statementTables.tsx`, so that the file a packet is drawn with can change, or be kept, without the page.
10. **`MonthControl` draws a fragment**: the two links and the field become children of the page's own `div.filters`, and the page puts the month's pill after them. It draws no link when the month shown is not one of the ledger's, which `choosePeriod` never gives it.
11. **A statement's heading and its lines stand in one `div.sheet-head`.** On the Statements page it stands above the tables; on the Bank page it is the head of the sum's card, so the heading "Reconciliation" stands inside the card as the headings of the three lists do.
12. **The tabs of the statements have a class and rules of their own**, `sheet-tabs`, with the values of `.scope-links`: a test holds the grounds, the words' colour, the border and the padding of the two to each other. The class `scope-links` itself is not reused: it is the Today page's, it does not wrap, and a rule for it would have to be changed.

### The Bank page

13. **The sum is a table of two plain cells a row**, the words and the figure, with no heading row. "Difference" stands in the table's foot, so that it has the look every row of totals has, and "Adjusted bank balance" is a row of subtotals in the body. The table is as wide as its card allows up to 34rem: a sum is read with its figures near its words, not at the far edge of a wide card.
14. **The sum's table carries `sheet` and not `bank-table`.** It holds no day, and with `bank-table` its words could not wrap in a narrow window. The three lists' tables and the statement's carry `bank-table sheet`.
15. **"Total" stands in the first cell of every row of totals of the Bank page.** In the two lists it stood in the second, under "Entry"; with a column of days between the entry and the amount it reads better where the sum's and the statements' words stand, at the row's start.
16. **A rule is drawn over a cell that holds a figure, and over no other**: the selectors end in `td.number:not(:empty)`. So the days' cell of a list's row of totals, which is empty, has no rule, and neither have the budget and difference cells of a total in a year with no budget. A dash is a figure and has its rule.
17. **A list's count is a line under its heading**, `p.list-count`, and the statement's three counts are a `dl.line-counts`, drawn as the close desk draws its counts, by rules of this piece.
18. **A statement with no line still has its table**: its heading row and a row of totals with two dashes. So "Lines of the statement 0" stands above a table, and the proof under one.
19. **The proof that does not add up is drawn as every error is**, `p.error` with `role="alert"`; the one that adds up is `p.proof`.
20. **The state and the verdict stand in a `div.sum-verdict`**, the last part of the sum's card. No test holds the parent of the Bank page's verdict, so the room around it comes from that element.
21. **An entry's memo and a line's description keep a least width**, by the class `sheet-text`. In a window of 390 by 844 the list then scrolls inside its card; without it the memo stood a word to a line, seven lines to a row.
22. **An item's days are empty** where `daysBetween` gives null or a number below zero, and a whole number otherwise.

### The statements

23. **The rows of totals have two classes of this piece**: `sheet-subtotal`, a row of totals in a table's body, which stands on the head's ground and has the single rule; and `sheet-total`, which has the single rule and the double. A final total in a table's body, "Total assets", carries both; a row in a table's foot carries `sheet-total` alone and has its ground from the foot. A section's heading row is `sheet-section`.
24. **Under the balance sheet, the line about the total and the verdict stand outside the table's card**, as direct children of the statement's wrapper, where `pills.test.tsx` holds the owners' verdict. Inside the card a verdict would need room of its own, and a rule may not name `.in-balance`.
25. **With one fund the balance sheet has no column of totals and no line about one**, as the spec says; the column is drawn from two funds on.
26. **The closing parenthesis hangs in an element of no width**, `span.hang`, an inline block 0 wide: the cell's text is the function's, and the last digit of a figure stands where the cell's text ends.
27. **A sheet that ends its card has 10px under it**, so that the double rule under a total does not stand on the card's own edge, where the round corner cut its end.
28. **On paper the head of the Bank page's sum loses its padding at the sides and its rule**, as the head of every card does. The spec does not design the Bank page on paper; this keeps the new head to look rule 7 and adds nothing else for that page.

### The tests

29. **The four digests hold a text of one line a rule**: the query of the block, the selectors that name a class of the group, and the declarations, white space aside. The count of the rules is held beside each digest, so that a failure says first whether a rule came or went. The hash is SHA-256 of Node's own `crypto`.
30. **The test that holds the page's balance sheet to the shared tables works both out from the answer**: for each row's name it takes each fund's figure from the answer's own fields, and holds the fund by fund tables and the page's table to that, and the total column to the plain sum. That is one step more than the spec asks, and it fails where both tables are wrong alike.
31. **A new test that draws a page twice forgets what the first asked**, with `queryClient.clear()`: the page keeps an answer for a month and an account, and a test that changes the answer and draws again would be shown the old one first.
32. **The made-up month of photograph `43` is March 2025**, the association's open month, answered by the test for `?period=2025-03` alone. The test holds the answer to the server's identity and its statement to adding up before it draws it.
33. **The browser test reads a rule as a cell's own border.** Chromium computes each cell's border as it was given, not the one that wins where two meet, so the test holds the width, the style and the colour of the figure's own top and bottom border, and that the top one is wider than the bottom border of the cell above it.
34. **One-off scripts are Playwright files under `var/u6/once/`**, run by a config of their own in the `e2e` service, with `@playwright/test` named by its path in the `web` service's modules. None is committed.

### The join with one shared set of words

The sibling piece, `docs/specs/u3-one-set-of-words.md`, merges first, and this branch was joined on top of it (`87d4506`). Its spec says what the second to merge joins; these are the choices it left open.

35. **The day a month was reconciled is taken with `utcDay` of `packetText.ts`**, and the page's own cut of the time goes. The sibling's spec gives a day that comes from a time two ways: the UTC day, by the one cut, on a page that shows no time of day, so that it reads the same for every reader; and the reader's own day on a page that shows times in the reader's zone. The Bank page shows no time of day, and every other day on it is a day the server sent as a day. So it is the first: what the page shows is what it showed, no calendar object is built, and U6-4 holds as it did.
36. **"Reconciled" on green joins the table of states, as `RECONCILIATION.current`.** The table held the two states of a reconciliation that wait, which Work lists; the Bank page shows the third. The sibling's rule is that no page writes a state's words or its class, so the table gains the state, and the page does not call `pillOf("green")` beside a word of its own. Its key is the server's own word: the reconciliation's reading says whether it is `current`. The table then holds 56 states, and the test that holds it to the spec's has one row more. The sibling's spec lists two states under "A reconciliation (Work)": that sentence is the founder's to bring to the table, or the row is the founder's to take out again.
37. **`RECONCILIATION_TEXT` of `Bank.tsx` goes**, as the sibling's spec says of the second to merge, though this piece's spec kept its name: Work reads the table, and nothing else read the copy. A test holds that it does not come back.
38. **The list of the two pages is taken out of `states.test.ts`, and not left empty**: nothing would read a list of none. The test's check that its scan sees what it looks for stays, on the two lines the pages wrote before. `notRead` of `times.test.tsx` keeps `packetText.ts`, which holds the one cut and is no page.
39. **"In balance" stays the pages' own.** The sibling's spec says that a verdict is no state of its table: it is green by the style sheet on `p.in-balance`, with no class of a pill, on every page that has one.
40. **A count keeps its noun as the page writes it**: "36 items", "1 item", "2 lines". The sibling has no function for a count: each of its pages writes its own, in the same form.
41. **Five pages join the test of two zones**: the Bank page and each of the four statements, since each statement's heading writes days of its own. The reconciliation drawn there stands since a time that is the day before in Los Angeles.
42. **Where both pieces added to one place, the words' lines stand first**: in the photographs' file `38` to `41` and then `42` to `47`, each piece's test whole, and in the style sheet's test the words' test and then the money pages'. The merge commit holds that textual join and nothing else; the pages come under the words' rules in the commits after it, so that each can be read alone.
43. **The browser test of the sum reads the two pills' classes and the day beside "Reconciled"**, in this piece's own browser file. The sibling's browser file visits neither money page and was not changed.
