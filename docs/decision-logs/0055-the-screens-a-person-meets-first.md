# 0055: the screens a person meets first are made to say more

Date: 2026-11-28
Decided by: the founder, in the session, in one answer ("2") after looking at three screens of the hosted demo; and the founder's session, where the founder left the choice to it.

## Decision

| Question | Founder's choice | The session had recommended |
|---|---|---|
| Which of five improvements to the list of associations, the trial balance and the bills are built | All five | The first three |

The five, as they were put to the founder:

1. Every page of an association says which association it is, in one header above the tabs, with a way to change to another.
2. The list of associations says what waits and how the books stand: the name is the link, the repeated links go, and it can be searched and sorted.
3. Bills is a list of what needs a person: it opens on those bills with counts and totals, its buttons look like buttons, paying asks first and shows what the account holds, each bill shows its account, and several can be approved or paid together.
4. The trial balance stands in groups with subtotals and totals, names its month in words, and opens an account's entries.
5. Dates are written in words, a clicked tab has no box around it, and the rows of links under a title go.

Left to the founder's session, and chosen by it:

- **Two pieces side by side**, cut from `main` once the round of repairs is on it: `docs/specs/u1-the-association-in-view.md` (1, 2 and the tab's box and the rows of links) and `docs/specs/u2-bills-and-trial-balance.md` (3, 4 and the dates of those two pages).
- **Changing association is a link to the list, which keeps the tab**, and not a select: the list can be searched and shows what waits.
- **No command is added or changed.** Approving and paying stay the ledger's commands, one for each bill, also when several bills are chosen.
- **A day is written in words on the two pages of `u2` only for now.** A month is written in words there, and in the header and the list of `u1`. The other pages, Today and Work among them, follow in one later piece, once the pieces in flight are on `main`.

## Why

- On the Bills page nothing named the association, and on the trial balance its name was a small line under the title.
- Each of the fifty rows of the list repeated seven links that the tabs give once inside, and said nothing of what needed a person.
- "Pay" and "Approve" looked like the pill of the status beside them, a payment was one press, and nothing showed the account a bill was coded to, which is what a person who approves checks.

## Tradeoffs accepted

- The two pieces change many existing tests: the links and lines they remove are what those tests entered by.
- For a time two pages write a day in words and the others do not.
- A person changes association in two steps, by way of the list.
