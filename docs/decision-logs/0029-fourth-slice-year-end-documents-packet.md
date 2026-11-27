# 0029: a fourth slice, built in parallel: year end, governing documents and the board packet

Date: 2026-11-26
Decided by: the founder for the choices in the table; the founder's session for the design that follows. The design is to be confirmed by the founder with the specs.

## Decision

Three more pieces are specified: `docs/specs/m1-9-year-end.md`, which is the "Year end" and the "All 24 months" children of M1 as one; `docs/specs/m2-1-governing-documents.md`, the first piece of M2; and `docs/specs/m3-2-board-packet.md`, the second piece of M3. The founder asked what else could be built in parallel worktrees once agent 1, the statements and the owner portal were merged, and chose all three of the pieces offered.

### The founder's choices

| Question | Choice | Alternatives offered |
|---|---|---|
| What to build in parallel | All three | One or two of them |
| Where the proof that all 50 associations close 24 months runs | In a check of its own | Inside the merge check, which would then take about an hour |
| What the governing documents piece delivers | Documents stored in the database, with a staff page to read and search them | Files only; also in the owner portal |
| When a board packet is made | Saved for a closed month | Put together fresh for any month, nothing saved |
| A note on the packet | Yes, a manager's note | Figures only |

The founder took the recommended option each time.

The three specs were read by independent reviewers with no knowledge of this session, eight to ten times each, and amended after every reading. The founder first set the bar at a score of 9 of 10 and then, with all three at 8 and only small findings left, said that 8 was good enough. The builds start from the texts as they stood then; what the readings still under way find is sent to the builders as an amendment.

### The design that follows

For year end:

1. **Opening months and closing a year are two commands.** January's charges are billed while December is still open, so the next twelve months must be openable before the year is closed. No more than 24 months are open at once, which is two years' worth, and the caller names the month it expects to be first, so that two people who each mean "next year" cannot open two.
2. **The closing entry is dated the first day of the next fiscal year.** Bookkeeping usually dates it the last day of the year it closes. Here every month of that year is locked by then and ledger rule 5 lets nothing post into a locked month. The three ways out were: an exception to rule 5; posting the entry inside the close of the year's last month, which would make that month's stored balances differ from its journal; or dating the entry one day later. One day later breaks no rule and changes no figure of a closed month. The trial balance of the new year's first month shows it, which is honest: it is the first thing that happened in the new year.
3. **A statement counts a `year_end` line as before the year it is dated in.** That is what makes the entry invisible where it should be: the income statement never shows it, and the balance sheet's total fund balance is the same before and after. Only the split moves, from "earlier years" into the fund balance account, as decision log `0026` item 4 said it would.
4. **The first month of a year waits for the year before.** This one refusal in `close_period` is what guarantees that the closing entry's month is open and that years close in order. `close_fiscal_year` needs no check of its own for the order.
5. **Only a person closes a year.** It cannot be undone, and it is the accountant's sign-off. An agent may open months, as it may close a month.
6. **No command for a prior-period adjustment.** A general entry that names a fund balance account already does it. The spec proves that it stays out of the new year's result.
7. **The oracles expect an ended year to be closed, from the calendar alone.** Reading the database to decide would make the check depend on what it checks. The second oracle keeps taking its balances from the first, as it does today, so the rule is written once.
8. **The proof for the whole company is a check of its own.** It issues about 250,000 commands. Run month by month through `docker compose run`, the container starts alone would take hours, so one process handles an association from start to end, reads its events once, and several run side by side. The merge check gains one association of the small world through one year end and one month more, inside pytest and through the same function the long check runs, which is some minutes, to be measured; a run of all 24 months there would be far more. The same proof on the small world's three associations, `make check-years SCALE=small`, takes a few minutes and is what shows the proof's program whole before the long run.
9. **The fixture gets a closed year cheaply.** Its second association's fiscal year starts in February, so the January it already closes is the last month of a year. Closing twelve more months in a fixture every test builds would add minutes to the gate.

For governing documents:

10. **A document is numbered sections of plain text.** A section is what an agent cites and what a link opens. Files, PDFs and formatting come with the documents module proper.
11. **Never changed.** A change to the rules is an amendment, which is how associations do it. That also gives the later agents the hard case: the original says one thing and the amendment another.
12. **Only a person records one,** because every later answer is checked against these papers.
13. **The world's documents come from a module and a stream of their own,** the way the invoice golden set does, so no existing file or hash moves.
14. **An answer key beside the documents.** Each fact names the section that states it and carries the words it is stated in, a clause that belongs to that fact alone, so that a fact can be found in its section by a test today and by a grader of an agent's answer later. Two facts are stated nowhere, and five can be absent, so that "not found" is a right answer somewhere. The golden sets of agents 2, 3 and 6 will be cut from this key.
15. **Made-up text.** Written for this project, with no statute cited and nothing copied. The documents are not legal texts and follow no state's law. A buyer will see that; real documents come with a real customer.
16. **Search is Postgres full-text search with no index.** An association has about sixty sections.
17. **Loading is its own step,** as adopting the budget is, so the loader's counts stay.

For the board packet:

18. **The figures are saved, not pointed at.** A budget can still be adopted after a month is closed, a bank statement can be reconciled again, a vendor can be renamed, and the way a statement is worked out can change in a later release. What a board was given must not move.
19. **Versions, never replacement.**
20. **The summary is worked out from the parts saved beside it,** so it cannot disagree with them.
21. **An agent may make a packet.** It moves no money and changes nothing in the books, and making it is the plan's agent 4.
22. **Print from the browser.** A print style gives a new page per section, but for the note, which follows the cover, and keeps a table row whole; a table's heading repeats on each page by the browser's own default. A PDF file needs a renderer on the server, which is a dependency for later.
23. **Money only.** Violations, work orders and requests join when those modules exist.

For building in parallel:

24. **Three worktrees, three Compose projects.** The laptop's Docker has 8 GB, which holds about three stacks, so the main checkout's stack stays down while they build.
25. **Each piece states its fixture counts from `main`'s,** and the founder's session adds them up at merge, as it did for the third slice.
26. **Expected figures come from scripts of the founder's session** that read only `world.json` and `events.jsonl`: each year's result by fund, and the February figures of the first association.

## Why

The plan's success line for M1 is that the whole company closes 24 months, and the books stopped at twelve. The demo month needs a board packet. Four of the plan's agents need documents to cite. None of the three needs a model, and none needs another's code.

## Revisit

- When the corrections child lets a month reopen: a reopened month of a closed year, and the closing entry's date.
- When a real customer's accountant reads a trial balance of January: whether the closing entry should show on the last day of the old year.
- When CI exists: running `make check-years` there.
- When agents 2, 3 and 6 are specified: whether the answer key has the facts their questions need, and search by meaning.
- When a real customer's documents arrive: uploads, PDFs and state law.
- When board members can sign in: who may read a packet, and sending one.
- When a statement's shape or its table next changes: the copy that packets of version 1 keep.
- When M2's modules exist: the parts of a packet that are not money.
