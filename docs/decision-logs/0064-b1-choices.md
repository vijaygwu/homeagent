# 0064: Choices made while building the board's monthly list

Date: 2026-11-29
Decided by: the implementing agent, inside the room `docs/specs/b1-the-boards-monthly-list.md` leaves. Nothing here was put to the founder item by item. Items 1, 9, 17, 18, 24 and 30 are the ones to look at first: the name of the file that holds the rule of what a packet holds, since two names of the spec are one name on this laptop's disk, which the founder's session decided when the build was handed back; when the file's address is given up; that the register's statement names the cash accounts by their role, so that the association's condition is what keeps another association out; what a month past the limit shows of the register; which class the two rules for a day on one line are named by; and what `67` is a photograph of.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires. Item 1 was a finding as well as a choice; the founder's session decided it, and it is said first in the progress file.

### A name the disk takes for another

1. **The rule of what a packet holds stands in `web/src/pages/packetHolds.ts`, with its test `packetHolds.test.ts`, and `BoardPackets.tsx` takes the section by a plain import of `./BoardList`.** The spec named two new files that differ only in the case of their first letter and in their ending, `web/src/pages/boardList.ts` and `web/src/pages/BoardList.tsx`. The development stack reads the tree through a disk that takes two names that differ only in their case for one. There an import of `./BoardList`, and of `./BoardList.jsx`, was resolved by Vite 8.3.8 to `boardList.ts`: both were tried in a scratch test, which is not kept, and each gave the module that holds `packetHolds`. TypeScript refused `./BoardList` there for the same reason (TS1149) and refuses `./BoardList.tsx` without a compiler option the piece may not set (TS5097). A file under another name was outside the spec's closed list, so the build first kept both names and found the section's file by its whole name, with `import.meta.glob("./BoardList.tsx", { eager: true })`; the first gates ran on that form (`4cf4986`), and the build proposed the rename. **The founder's session decided it when the build was handed back**: `boardList.ts` became `packetHolds.ts` and its test `packetHolds.test.ts`, by `git mv`, the `import.meta.glob` went, and every place that named the old file names the new one. The spec still names the old file; the founder's session puts the new names into it at the merge.
2. **`BoardPackets.tsx` and `BoardList.tsx` each read the other**: the page takes the section, and the section takes `packetsKey` and `packetPath` from the page. Neither uses the other before a page is drawn, so the order in which the two are read does not matter. The same holds of `TrialBalance.tsx`, `reportCsv.ts` and `ledgerSheets.tsx`, which the spec's own design makes read one another: the Trial balance's page makes its file with `reportCsv.ts`, which takes `GROUP_TEXT` and `entryText` from the page.

### The two readings

3. **A register line's `kind` is a text**, and no list of the eleven kinds. The condition names no kind, so that what a later command takes out of cash is listed without a change; a list of kinds in the answer's schema would refuse such a line with a 500 until the schema was changed. The page has words for five kinds and "Other entry" for any other text.
4. **Both readings take their month by `TrialBalanceParams`**, the trial balance's own schema, and not a copy of it.
5. **The register's statement names the cash accounts by their role**, `a.role = ANY(%s)` with the roles of `CASH_ROLES`, and holds the association's condition on the lines. It could have been handed the ids of the association's two cash accounts, which the reading has by then: but an id is the association's own, so the association's condition would then keep nothing out, and the spec asks that it be what keeps another association's books out (break 55). A line carries its account's code, and the reading puts it under the cash account of that code.
6. **The limit is two common tables.** `found`, or `month_lines`, holds the lines under a `LIMIT` of one past the limit, with no order, so that the scan stops there; `counted` counts them; and the lines are joined to the count only where it is within the limit. So one statement says how many it found and returns no line past the limit. Past the limit it says one more than the limit, whatever the month holds: it looked no further.
7. **`check_register_rows(association_id, period_id, limit)` and `general_ledger_rows(association_id, first_day, limit)`** each return `(found, rows)`. The register's rows are its lines; the general ledger's are one for each line and one for each account with none, each with the account's row of the trial balance, as `GeneralLedgerRow(account, line)`. The register always returns a row, which holds the number, so a month with no line is found 0.
8. **The general ledger's month is the common table's own.** The lines are joined to `p`, the association and the two days of the month the trial balance's statement was asked for, taken from its rows by `SELECT DISTINCT`. So the association's condition on the lines is that join, the statement takes the association and the month once, and no row of the trial balance means no line.
9. **The general ledger's figures are made by `build_trial_balance`**, from the account rows the statement returned: the function that makes the trial balance's answer makes the six figures and the funds' totals, so they are the trial balance's by the code as well as by the statement. The lines are put under the accounts of that answer. Where that function refuses a figure the reading answers 500, and the whole answer is then held by `largest_magnitude`, as an account's entries are.
10. **A line of the general ledger is written out in the reading**, with the eight names `AccountEntryOut` has. The entries' endpoint writes the same eight inline and may not be changed, so the two are held together by B1-3, field for field, and not by one function.
11. **The reading does not look at `complete` before it takes a line.** Past the limit the statement returned none. A second check there would drop what a broken statement fetched, and hide break 58 from the answer.
12. **The server's tests are eleven, six and five**, one for each criterion's part in each file, where the spec expected about eighteen. Each holds what its criterion asks.
13. **B1-5 is read on the fixture's first association**, whose February holds the fixture's one payment, check 1001: so each of the four roles reads a register with a line in it.

### The file

14. **A cell is `{ is: "text" | "amount" | "day" | "nothing" }`**, made by `text`, `amount`, `day` and `NOTHING` of `csv.ts`, so that a table says which of the four a cell is and never hands over an amount or a day as a text.
15. **A row of another length than the header is refused with a `RangeError`**, as an amount and a day are.
16. **A text of a table that is empty is written as nothing**: a number or a reference a line has not, a payee, an invoice, a bank account. Both are an empty field.
17. **The file's address is given up a minute after the press**, and not at once. Chromium has read the address by the time the press returns; another browser may read it later, and the spec's own limits say that no other browser was tried. The link is put into the page hidden for the press and taken out again.
18. **The words "Could not make the file." go when a later press works**, and the button's row is keyed by the view and the month, so that the words do not stay beside another table.
19. **On the Trial balance the row is drawn where a fund has an account.** The page shows no table without one.
20. **The words a table and its file share stand once, in `ledgerSheets.tsx`**: `paidByText`, `numberText`, `forText`, `TOTAL`, `OPENING_BALANCE` and `CLOSING_BALANCE`. `reportCsv.ts` takes them from there, and `GROUP_TEXT` and `entryText` from the Trial balance's page.

### The two reports on the page

21. **How the money left is read from the line**: a line with a method is a payment to a vendor, and reads "Check" or "Bank transfer"; any other line reads the words of its kind, or "Other entry". **For** is the bill's description where the line has one and the entry's memo otherwise.
22. **A count is written with `toLocaleString("en-US")`**, as the limit's number is, so that 1,204 payments have their comma.
23. **A line of the general ledger with both sides at nothing has both cells empty.** The books hold no such line.
24. **Past the limit the check register draws its heading, its lines and the one sentence**, and no section of a cash account: the spec says that the heading and its lines stay and that the page draws no table.
25. **A register's total that the answer does not hold is an empty cell**, and its count is not drawn: the page adds nothing, so it makes up neither. A whole answer holds both.

### The style sheet

26. **`.statements-page .sheet .sheet-text` has the least width the Bank page gives that class**, 14rem, for what a payment was for and what an entry was: at 390 by 844 the table is then wider than its fund's section, which scrolls.
27. **A day stays on one line in both reports, and an invoice number in the register**, by one rule of three selectors. Each names its report by the class its view has on `div.statement-view`, `statement-check-register` and `statement-general-ledger`, which the page gives every view by the form it had. No class is added, `MONEY_CLASSES` gains no name, and each selector begins with `.statements-page`. Without the rule a day stood on two lines wherever an entry's words were long.
28. **The list has five classes of its own under `.board-list`**: `board-list-note` for the two sentences, `board-list-packet` for the line about the packet, `board-list-where` and `board-list-held` for the two cells that keep a least width, and `board-list-more` for what stands under "In part". Its heading has no rule: a rule for `.board-list h2` after the money pages' `.sheet-head h2` drew a warning of the linter, which `main` has none of.
29. **"In part" and what stands under it are one cell**: the words, a space, and a `span` the style sheet draws as a line of its own. The cell's text reads "In part The packet lists…".

### The list

30. **`67-board-list-small` is taken with the list brought to the top of the window.** The list stands last on its page, so the window at 390 by 844 would show the table of packets and nothing of the list.
31. **A read that failed wins over one that is on its way**, as on the page above it, and "Read the list again" asks both reads again. A null of either is a failed read.
32. **A fund's bank account is the one whose fund has that code**, `operating` or `reserve`, in the bank accounts' answer and in a packet's content alike.
33. **The list's first cell is a plain cell**, as the first cell of every table of the page is.
34. **`65` and `67` are opened with `?period=2025-02` in the address**, so that the photograph does not depend on which month is the latest closed.

### The tests

35. **A page test puts its own function in the place of `saveFile` with `vi.mock("../download")`** and a record made by `vi.hoisted`, in `TrialBalance.test.tsx`, `Statements.test.tsx` and `ledgerSheets.test.tsx`. No test makes a real file.
36. **`reportCsv.test.tsx` reads each table from the page and says from it what each field of the file must be**: a text, an amount in cents, an empty field, or a day whose words the cell shows. The trial balance is drawn by its page, with an account's entries open, and the six others by their own components.
37. **The browser test takes the order of two rows of one day from the page**, and everything else of a row from the world's files: the files do not say in which order two payments of one day were posted.
38. **Break 18 is made as an answer of nothing in place of 404.** The fence is the database's, and no code of a reading can leave it; what a reading can do wrong is to answer where it found no row.
39. **Breaks 26 and 54 are each made twice.** Each names two things joined by "or" or "and": a line feed alone and a mark before the header; the table named with the word and the section's heading written with it. One run for each half shows that each is caught.
40. **That a packet the page holds is not asked for again is shown by a person's way to the list**: the test opens a packet's own page, goes from it to the list of that packet's month, and counts one read of the packet in all. A test that draws the page of the packets alone cannot tell the key the packet's page keeps a packet under from a key of the list's own, which break 47 showed.

### The join with `u5`

41. **The merge commit holds the resolution of the conflicts and nothing else** (`c747bd4`), and the lines of `u5`'s tests the join changes stand in a commit of their own after it (`a0771ad`). Two of `u5`'s tests failed on the joined page between the two commits. So what git joined and what the build changed in another piece's tests can each be read by itself, and the second was made only once the founder's session had said yes to it.
42. **In each joined file `u5`'s additions stand first and this piece's after them**: its tests at the end of `BoardPackets.test.tsx` and of `styles.test.ts`, its names and its test in `zz-look.spec.ts`. `u5` merges into `main` first, and the photographs are taken in the order of their numbers.
43. **Photograph `59` leaves the bank accounts to the server and answers the packet's read itself.** The association of that photograph is the world's first, so its bank accounts are real and the list's links lead where they say. The packets of that photograph are written in the test and no world holds them, so the read of the latest one is answered there, with the content of the sample packet the screens' tests use, read from its file.
44. **Where a test of `u5` held what the page asks, it now holds a whole list, written out**: the page's two readings and then the list's reads, also where it held a length. A length of four would pass with any four requests.
45. **The list's seventeen breaks were made again on the joined tree, with the screens' tests alone.** The join changed the page the list stands on and the tests around its own, which is where a break of the list could have come to pass unseen. The server's breaks and those of the files touch nothing the join changed. The browser's halves were not made again: the world a finished gate leaves fails four of `u5`'s browser tests for a reason that is not a break, so a run by hand there would say little.
