# 0057: Choices made while building the Bills page and the Trial balance page

Date: 2026-11-28
Decided by: the implementing agent, inside the room `docs/specs/u2-bills-and-trial-balance.md` leaves. Nothing here was put to the founder item by item. Items 9, 10, 11, 14 and 24 are the ones to look at first: when a confirmation counts as opened for several bills, how large the first check number may be once bills have left, that Cancel waits with the list after no answer, that a confirmation with no bill left closes with its message above the list, and that the three figures are asked with the list's first page.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The readings

1. **A bill's account has a schema of its own**, `BillAccountOut`, with the two fields of `CodeAndNameOut`. `CodeAndNameOut` stands in the bank's part of `server/ledger/api.py`, below the bills, and the spec's table says nothing of the bank's part changes: it is not moved.
2. **`BILL_WAITING_SQL` is `AND ((TRUE<open>) OR (TRUE<approved>))`**, written with the two fragments of `BILL_STATUS_SQL` as they are, each of which begins with `AND`. A test reads that what is left once the two fragments are taken out is ` AND ((TRUE) OR (TRUE))`.
3. **The list and the summary read both names when they are asked**, not when the module is loaded, so that the test of U2-3 can put another in their place, as `work/tests/test_one_rule.py` does for the list. The summary's statement is put together in `bill_summary_row`, the one function a test replaces for the figure too large.
4. **`waiting` in the summary is added up in Python** from the two counts and the two sums of the one statement. It is not a third pair of conditions.
5. **The cash finds a ledger by its cash accounts**, not by its funds as the list does: one statement reads the accounts whose role `CASH_ROLES` names, with their funds, in the funds' code order, and no account answers 404. A second reads the bank accounts behind them, and then one reads the journal for each. So the cash is four statements beside the session's own, for any journal.
6. **The day of the cash is `IsoDate`**, the type the commands take a day by, imported from `server/actions/registry.py` and not changed: a day is `YYYY-MM-DD` and nothing else. A plain `date` would also take a number of seconds and a time at midnight.
7. **The one name for a line's month is `LINE_IN_PERIOD_SQL`**, `e.entry_date BETWEEN p.first_day AND p.last_day`, for a statement that names the entry `e` and the period `p`. The trial balance's statement holds it twice, as it held the words, and the entries' statement joins the period it found as `p` so that it takes the same text.
8. **An account's entries: the four statements.** One finds the account and the month together; one, `entry_line_rows`, reads a page; `actor_labels` reads the staff's emails and the agents' names, each only where the page has such an actor. `actor_labels` is given the rows themselves: a row holds the line's id and the entry's actor under the names an audit entry has them, and the parameter's type is now `HasActor`, a protocol of those three. Its body is as it was. An entry's cursor takes any form of a day `date.fromisoformat` reads, as the bills' cursor does.

### The Bills page

9. **A confirmation is "for several" when it was opened with more than one bill.** A button beside the filter with one bill ticked opens the confirmation of one bill, with **Check number** or **Reference** among the fields and "Record payment", as a row's button does. One opened with several keeps the fields for several down to one row, as the spec says.
10. **The largest first check number, once bills have left.** The spec gives 999,999,999 less the number of bills after the first. A bill keeps its place when a bill before it leaves, so the numbers of those left can have gaps, and the last bill's number is the first's plus the places between them. The field's largest value is therefore 999,999,999 less those places, which is the spec's figure whenever no bill has left from between two that stay, and smaller where one has. No bill can then be shown a number a check may not have.
11. **Cancel and Escape wait with the list after no answer.** When a command had no answer and the list could not be asked again, the button that sends is disabled until "Refresh the list" has worked, as today; so is Cancel, as the row's Cancel was, and so Escape does nothing. A person could otherwise close the confirmation, open it again and send for a bill whose state the page does not know.
12. **A bill of several that has no place has no check number and is not sent.** It cannot happen while the list only loses bills. If the list ever showed again a bill that had left before the first number was last changed, that bill would have no number of its own, and the run does not start.
13. **While a run is sent the table holds the bills of that run**, as they stood when the button was pressed, whatever the list says meanwhile. The heading and the button count them. Once the run has ended the table holds what is left.
14. **A confirmation with no bill left closes, and its message stands above the list.** After a stop, the bills left are those the list still shows in the state the confirmation acts on. Where none is left, as when the one bill of a confirmation had no answer and the list then shows it paid, the confirmation closes, the message is an alert above the list, and the keyboard is put on it. Today the row said so beside the bill's new state.
15. **The line that says what was done** stands between the filter and the list, where the line about a failed refresh stands. It is `role="status"`, drawn with the green pair as a line and not as a pill, takes the keyboard's place with `tabindex="-1"` and shows no outline, since it is no stop of the Tab key. It goes when a confirmation is opened or the filter is changed.
16. **"Sending 2 of 5…" counts the commands of the press**: the second of the five bills this press sends. A second press after a stop counts its own.
17. **The sentences of a stopped run are one alert**, with a space between them. With no bill carried out the first reads "0 of 4 bills were paid."
18. **A run asks the balance again with the list**, as the spec says, and only where a day is chosen. What a fund's cash account holds is kept for no day once another is chosen (`gcTime: 0`), so a day chosen a second time is read again and the button waits for it.
19. **The cash card of a fund is shown from the answer for the day in the field**, and the button that sends is enabled only when the answer's own `on` is that day and holds every fund among the bills.
20. **The ticks are kept with the filter they were made under**, so changing the filter clears them, whichever way the address changed. A tick is counted only while its bill is in the list and is offered to the person, so "Choose all" has nothing to do with a row that has no tick box.
21. **`?status=` with nothing after it** is read as no status. `?status=waiting` is ignored as any other value that is no choice, and the address is left as it is.
22. **A vendor's name is text in the confirmation's table.** In the list it is a link; a link in the confirmation would lead away from it and lose it.
23. **The role's line is `p.bills-note`**, 13px in `--muted`. The sibling's quiet lines are `p.list-note` on its own page; the name is another so that the two pieces write no rule for the same class.
24. **The three figures are asked with the list's first page.** The spec has the page treat the two as one load and ask the summary whenever the list is asked again. One query function asks both for the first page and the list alone for a further page, so that they load, fail and are asked again together, and "Load more" asks for the list alone. The figures shown are those that came with the first page.
25. **The words of a refusal for one bill are today's**, from today's table, and a confirmation opened for one bill shows them alone.

### The Trial balance page

26. **A group is a `tbody` of its own**: a heading row whose one cell is `th[scope="rowgroup"]` across the seven columns, the accounts of the type, and the row of subtotals. The fund's "Total" stays the table's `tfoot`. An account whose type has no group in the answer is not drawn, since "a group the server does not send is not drawn"; the server makes a group for every type that has an account.
27. **The two links are `a.month-link` inside `.filters`**, before and after the field, and the pill of the month's state stays the last child of `.filters`.
28. **The entries of an account stand in a panel**, `div.entries-panel`, inside the one cell of the row under the account, set in from the code. The panel has a border and corners and does not scroll: the fund's card does. On paper the row is not displayed, and the panel is named in the block for paper as a card all the same.
29. **"Try again" after a further page of entries failed asks that page again**; after the first page failed it asks the entries again (see also item 42). While the line about a failure stands, "Load more" does not.
30. **Which accounts are open is kept with the month**, so another month closes them all, by the link, the field or the address.

### The look

31. **A row's acting button is filled under the pointer only while it can be pressed**: `td button.primary:hover:enabled`.
32. **No colour, no value and no pair was added.** The line that an account cannot cover a sum stands on `--amber-tint` in `--amber-ink`, as what needs a person does elsewhere; the line that says what was done on `--green-tint` in `--green-ink`.
33. **The style sheet has no warning.** Biome's rule against a selector of lower weight after one of higher weight for the same element counted against rules placed in the middle of the sheet. So the rules of a group stand after the statement's, and a tick box, a reference, a line of a cash card, a field of the confirmation and an entry's day and text each have a class of their own in place of a longer selector.
34. **The bills are set closer than other tables**, as a vendor's bills are: ten columns do not fit beside the navigation at 1440 otherwise. A cell is 14px with 8px at its sides; the invoice date and the account stay on one line; the description keeps a least width. Below about 1300px wide the table scrolls inside its card.
35. **The three figures stand apart from the title**, as the vendors' search does, since the page has no line of links under its title.
36. **The fields of a confirmation have one height**, so that their labels stand in one line; a bill in the confirmation's table stays on one line, and on a telephone the card scrolls.

### The tests

37. **The summary's and the cash's fences are tested in `test_entries_api.py`**, since the spec's plan puts U2-7 there.
38. **`look.test.tsx` holds the Bills page in four states**: the list, the confirmation to approve one bill, and the confirmation to pay one bill before a day is chosen and with the balance shown; and the trial balance with an account closed, open, and with a further page of its entries failed.
39. **The browser test of the photographs chooses 2025-03-14** as the day of payment and types 3001 as the first check number. Nothing is sent: the confirmation is cancelled.
40. **Two deliberate breaks were caught by no test, and the tests were strengthened**: Escape that closes the confirmation while the page sends, and Pay offered to a manager. The first test pressed the key with the keyboard on a field the page had disabled, where no listener hears it; it now presses it from the confirmation's heading. The second listed one approved bill, which the manager of the tests had approved, so the rule about the approver hid the role's; it now also lists a bill the system approved. See the progress file, "Deliberate breaks".

### Added after the deliberate breaks

41. **What the Bills page holds is one association's.** The ticks, an open confirmation and the line that says what was done are kept by a part of the page that is made anew when the association in the address is another. The route stays the same one when the browser's history leads from one association's bills to another's, and a confirmation opened for the first would otherwise stand, with no bill in it, over the second's list. It could not have sent anything: a bill is sent only while the list shows it.
42. **"Try again" in an account's entries asks for the further page only when it was the further page that failed** (`isFetchNextPageError`). After any other failure it asks the entries again from their start.

## Why

- The piece moves no money by itself, but it stands in front of the two commands that do. Where the spec left room, the choice was the one that cannot give a bill another bill's number or reference, cannot send before the balance was shown, and cannot send again for a bill whose state the page does not know (items 10, 11, 12, 18, 19).
- One rule, one place: the readings take a bill's state, a line's month and an actor's label from where each is written (items 2, 3, 7, 8).
- The two pages are read by people who approve, pay and close: what is said once is said in one place and in the words the other pages have (items 14, 15, 17, 25).

## Tradeoffs accepted

- After bills have left a confirmation the first check number can be bounded more tightly than the spec's sentence says (item 10).
- A person whose list could not be refreshed after a lost answer cannot leave the confirmation by Cancel; they can leave the page (item 11).
- The figures can be a moment older than a further page of the list (item 24).
- Two schemas of the same two fields stand in the API (item 1).
- Which accounts of a trial balance are open is not kept by association, only by month: led by the browser's history from one association's month to the same month of another, the accounts of the same codes stay open, each on that association's own entries.
