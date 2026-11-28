# 0042: the demo gains a closed year and a packet

Date: 2026-11-27
Decided by: the founder, in the session, in two answers.

## Decision

The hosted demo's load gains two things the product can already do and the demo did not show (`docs/specs/h2-demo-year-and-packet.md`):

| Question | Founder's choice | The session had recommended |
|---|---|---|
| Which finished feature goes into the demo | The board packet of February 2025 of `assoc-001`, and a whole closed year | The packet alone |
| Which association gets the closed year | A second one, `assoc-002`, Boone Townhomes | The same |

## Why

- A packet is what a board is given each month. The feature was built and merged, and a visitor to the demo had to make one by hand to see it.
- Closing a year, with its twelve reconciled months, is the proof that the books hold together. The demo closed two months.
- The year is not Taylor's. The founder's session first offered Taylor's year and then found that the invoice waiting in the demo's inbox is Taylor's and is dated 2025-03-10. Nothing posts into a closed month (ledger rule 5), so a visitor approving that invoice would be refused. The other ways were to move the demo's three emails into 2026, which changes one of the merge gate's scripts and a browser test, or to accept the refusal. The founder chose a second association.
- Boone Townhomes has 20 homes, so its year loads quickly, and `make check-years` already takes it through both years twice.

## Tradeoffs accepted

- The first release after the merge runs forty new steps on the hosted database, once. The app serves meanwhile.
- A fresh start of the hosted copy takes longer than before, each time.
- Hosting rule 4 of `CLAUDE.md` said the demo is what the four scripts of `make check` leave. The demo now holds more than that, and the rule's words change with this piece.

## Revisit

When the board of every association is built (`0040`, item 1): two associations with books out of fifty is still few, and giving more of them books is a change to this list of steps.
