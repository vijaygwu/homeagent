# 0072: Five items added to the plan after the competitor's industry report

Date: 2026-12-01
Decided by: the founder, in the session, in one answer ("all 5") to a list of five.

## Decision

The founder passed on the competitor's industry report of 2026 as a file, with no words. The founder's session read it (`docs/research/2026-12-01-competitor-industry-report.md`), said which of its figures bear on the product, and put five things to the founder, each with an estimate. The session recommended the first and then the second. The founder chose all five.

| # | Item | Milestone |
|---|---|---|
| 1 | Replies to owners' emails, drafted with the section of the documents each rests on, for a person to send | M4. It is agent 2 of the plan, now built next |
| 2 | A page for an owner on where the dues go and why they changed | M3, in the owner's portal |
| 3 | Three more kinds for the agent that reads photographs: weeds, mildew and mailboxes | M4, with agent 7 |
| 4 | A vendor's own view of where each of its invoices stands | M3, the first piece of the vendor's portal |
| 5 | Work that starts by itself when an email or a photograph arrives | M4 |

The plan is changed to match: the rows for M3 and M4, a new table "Added on 2026-12-01" with an estimate and a note for each, the total, and one open question.

## Why

The founder wants the product to cover what the competitor shows (`0020`, `0040`). The report is the first thing read that says how much of each kind of work there is and where the competitor's own agents are measured, and the five are where its figures meet something the product lacks.

- Item 1: the report's largest measured effect is on owners' requests, and the product answers none. The plan already called this the loudest pain in the research.
- Item 2: one owner in six says they are told enough, and most would accept an increase that is explained. The books and the adopted budgets already hold what such a page states.
- Item 3: the report's counts say the three kinds the inspections have are well chosen, and name the kinds cited most after them. A photograph settles weeds and mildew about as well as a lawn.
- Item 4: what service providers ask for first is to see where an invoice stands. The product shows that to staff alone.
- Item 5: the report ties its headline figure to work that starts when something arrives. Every run of the product is started by a person or a script.

## Effect on effort

These are the session's estimates, not measurements, in coding-agent time. Item 1 adds nothing to the plan's total: it is agent 2, moved forward, a build of about the size of the agent that reads photographs. The other four come to about two weeks: 1 to 2 days for item 2, 1 day for item 3, 2 days for item 4 and 1 week for item 5.

In model calls: item 1 about 10 dollars and item 3 a few. The spend ledger stood at 38.61 dollars of a limit of 60 on this day, the guard refuses past 54, and the agent that reads photographs is expected to use about 10. Item 1's calls would pass the guard. The limit is the founder's and is not raised without the founder's word.

**Build order.** The session recommended item 1 and then item 2, and the founder did not change that. The session's proposal for the rest: item 4, then item 3 once the agent that reads photographs is merged, then item 5. Each is specified before it is built, and each merge and each paid call still needs the founder's own word.

## Tradeoffs accepted

- Item 5 reverses a standing sentence of `CLAUDE.md`: "There is no job queue. Do not add one inside a task." The founder was told so and chose it. What runs the work, a command a host runs on a schedule, a second process or a queue, is settled with its spec, and touches the hosted demo, whose rules say not to add to it inside a task. The sentence of `CLAUDE.md` changes when that piece is merged and not before.
- Item 1 drafts and sends nothing. The product sends nothing (sign-off rule 6), a hosted copy holds no real email, and the emails it answers are the world's made-up ones. A person sends a reply by their own means and may record that they did.
- Item 2 states figures and gives no advice. Whether its words on why the dues changed are worked out by code from two years' budgets, or written by a person, is settled with its spec.
- Item 3 needs rule texts for the new kinds in the world's documents, and a recorded document is never changed (document rule 1): they come as an amendment or a new document. It needs a new version of the drawing as well, since what a version draws is fixed once it is on `main` (inspection rule 11).
- Item 4 is a third kind of login beside staff and owners. A vendor is shown its own invoices of one management company and nothing else, and how a vendor is invited is settled with its spec.
- The report is a competitor's marketing. Its comparison of companies with and without its agents is of 61 against 40 companies that were not chosen at random. The five were chosen for what the product lacks and not on the strength of that comparison.

## Revisit

When each of the five gets its spec. One that turns out much larger than estimated comes back to the founder before it is built.
