# 0074: choices of the build of where the assessments go (`m3-4`)

Spec: `docs/specs/m3-4-where-the-assessments-go.md`. Each is a choice the spec left to the builder, with its reason. None changes the reading's answer, who may read it or what a figure is beyond what the spec's words say.

1. **A `first_month` that names no budget is the year's 404 also for an association with no budget at all.** The spec: "A `first_month` that is no year of `years` is answered 404 with `{"detail": "No budget of that year"}`", and `years` is "empty where there is none". With an empty list every month is no year of it, so the sentence is built as it is written. The page then shows "No budget is on record for that year." and the link **The latest budget**, which leads to "No budget is on record for this association."

2. **The reading's work is five functions of `server/portal/dues.py`, and the endpoint keeps who may read and what is too large to send.** `budget_years`, `year_in_view`, `latest_closed_month`, `fund_lines` and `home_charges`, and `assessments` that puts them together. The endpoint asks `units_owned_today` first, reads the person's homes of that association, and only then calls the module; it checks the whole body against `MAX_SAFE_CENTS` with `largest_magnitude` of `server/ledger/api.py`, as the statements' endpoints do. The module reads no session and no clock: the database's date is handed in, read once through `server/portal/ownership.py`.

3. **A budget's sum is read through its budget, as the income statement reads `annual_budget_cents`.** `ledger_budget_line` repeats its budget's `first_month`, and the sum could be read from that column alone. The statement of `dues.py` joins `ledger_budget` to its lines by the budget's id instead, so that the two readings of one figure rest on the same rows in the same way; a test holds them equal.

4. **The lines of a fund are read from `ledger_fund` and `ledger_account`, in the income statement's own order, `f.code` and then `a.code`, and a fund with no revenue or expense account is listed with no line**, as the income statement lists it. `so_far_cents` is then found in the statement by the fund's code and the account's. A line the statement does not hold raises, and is no zero.

5. **A total of no line is zero for the budget, and null for a figure that is null on the lines.** The spec: "A total: the sum of its lines' figure, and null where the lines' figure is null." For a list of no line the second clause is decided by whether the year has a year before it and a closed month, and not by the lines.

6. **The groups of a home's charges are put in order in the server's code, not by the statement.** One statement reads the groups of every home with each group's earliest due date; the order by that date, then the amount, then the reserve part is a sort of those rows. The number of statements is the same either way.

7. **The schemas are named `PortalDues…`**, after the module, and the operation `portal_assessments`, after the address.

8. **The seed's look is a function of its own, `budget_stands`**, so that the test criterion 11 asks for can answer it as if no budget stood. The seed's own error is a class of its module: `server/world/` imports no other app's seed.

9. **The seed's line for a refusal `already_adopted` is the line `adopt_world_budget` would print, with ": a budget of that year was adopted first, and it stands" after it.** The spec has it print one line that says which it did; the line alone would read as a failure in a release's log.

10. **`scripts/check_prod.sh` reads every budget of the company, each with its association, its first month, the day it was adopted and who adopted it**, and holds the four to a list written out. That `assoc-002` holds exactly two and `assoc-001` and `assoc-003` one each follows, and so does that no other association holds one.

11. **`SignedOut`, `useLeaveWhenSignedOut` and `duesPath` are exported from `web/src/portal/PortalHome.tsx`.** The spec: "A 401 leaves the page as it leaves the home." The page takes the home's own class and hook, so that the two cannot drift; and the home's link and the page's links of the years write the page's address by one function. `PortalHome.tsx` is a file the spec's table names; `session.ts` and `client.ts` are not, and are as they were. The page's types are taken from the generated schema in the page's own file.

12. **The page's `main` has the class `portal-dues`, and its own classes begin `dues-`.** Every rule of the page begins with `.portal-dues`. The block stands after the owners' emails' rules and before the blocks for a small window: placed beside the owner's home it stood before less specific rules for links and drew 21 warnings of the linter, where `main` has none.

13. **The link on the owner's home has one rule of its own, `.portal-unit > .portal-where`**, which is the home's and no rule of the page: it sets the link close under the association's name and as far above the balance as the name was. With no rule of its own the link's paragraph would keep a paragraph's own room above and below it, under the room the name already keeps; that was worked out from the rules and not photographed. `web/src/styles.css` is a file the table names; its row says "the page's rules", so this one rule is listed in the progress file among the deviations.

14. **The page holds the reading to its columns before it draws.** The types let a figure be null. `holdsItsColumns` asks, once, that every line and every total holds a figure for the year before and for the change exactly where the reading names a year before, and for the column **So far** exactly where it names a closed month, and that the year before is one of `years`. A reading that does not is shown as the home's text for a failure, so that no cell of a drawn column is ever empty and none is filled with a figure the server did not send.

15. **The year before is named from `years`.** `previous` holds a first month alone; its last month is read from the entry of `years` with that first month, so that the page works out no month.

16. **Which of the three sentences a home reads is decided from the texts of the days**, as they arrive: `owned_since` against the year's first day, and its month against the year's last month. The page builds no calendar object (look rule 12).

17. **A count of one reads "1 assessment of $347.00 each, $60.00 of each for the reserve fund."** The spec: "A count of one reads "1 assessment", and the clause on the reserve fund is left out of a group whose reserve part is zero." The noun alone changes; "each" stays, as the sentence's form has it.

18. **A sentence for each group is a paragraph of its own**, and so is each of the page's other sentences, in one block under the links of the years.

19. **The two texts stand in `web/src/portal/texts.ts`, and the header in `web/src/portal/PortalHeader.tsx`.**

20. **The order of a home's groups has a function of its own, `groups_in_order`.** The statement that reads the groups puts its rows in no order, and the database hands them back sorted by the group's own columns, so a test through the reading could not tell an order that left the reserve part out from one that held it. The function is handed rows in every order by a test of its own. This follows item 6.

21. **Each column of figures takes 17% of a table's width, by one rule of the page.** As first photographed each of a year's four tables took its columns' widths from its own figures, and a figure did not stand under the figure of the table above it. With one share for each column of figures, and the rest for the account's name, the columns stand in line down the page; in a window too small for that a table is as wide as its figures need and its card scrolls, as before.

22. **The help of `load_demo` says which adoptions `--expect-replay` holds**: those of the budgets for 2025, by `adopt_world_budget`. The step of the second budget is given no `--expect-replay`, as the spec has it, and the help says that the flag does not hold it.

23. **The photograph is `109-owner-assessments`, and the look's file writes the name once**, as a line of its list; the test that takes it hands over the list's last name. The founder's decision of 2026-12-01 has two tests hold the name to stand in that file exactly once.

24. **In the tests of the demo a count is brought wherever it stands, in a constant, an assertion, a comment, a docstring or a test's name, and words that are no counts are left**, though some now say what is no longer so: the progress file lists them for the founder's session. The job's rule lets the builder bring a count or an exact list and nothing else in those files.

25. **The seed's tests stand in `server/world/tests/test_second_budget_demo.py`**, and the reading's in `server/portal/tests/test_dues.py` with a support module, `dues_support.py`, that is no test module.
