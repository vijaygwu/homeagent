# 0044: a vendor's page for staff first, and agent 4 next

Date: 2026-11-28
Decided by: the founder, in the session, in four answers; and the founder's session, where the founder left the choice to it.

## Decision

| Question | Founder's choice | The session had recommended |
|---|---|---|
| How to use what is free while three builds run | Write specs for two of the small additions now, and build each as a build ends | The same |
| Which work gets the free place, once asked which features have an agent | One small page, and the plan's agent 4 in place of the other | The same |
| What agent 4 writes for a board | A report with reasons: cash, the result against the budget, owners behind, the accounts well over budget with the bills that caused it, and the bills that wait | The same |

Left to the founder's session, and chosen by it:

- **The small page is the vendor's page (item 11 of `0040`), built first as a page a staff member opens about a vendor** (`docs/specs/m3-3-vendor-page.md`). The plan puts it in the vendor portal, which is not built. The figures and the endpoints are the ones a vendor would be shown.
- **Reports of activity (item 17) are put off.** In the demo nearly every audit entry is the system's and carries the time of the load, not a day of the made-up world, so a report of who did what would show one line.
- **The budget worksheet, the tax forms and the firm's contracts were not taken**: the first changes budget code the lender agent's data sheet reads while that piece is unmerged, the second needs a reading of the form's rules, the third belongs with the billing of the firm's fees.

## Why

- Builds are held to three at a time by the laptop: each runs a database, a server and a gate of about 35 minutes. Specs use none of that.
- The two pieces chosen read and write apart from the builds in flight: the vendor's page writes nothing, and agent 4 is built after the lender agent is merged, on the files that piece shares.
- Agent 4 is the nearest agent to what exists: packets are built, a packet has a note, and two of the seventeen items (the brief before a meeting, the packages of all associations) hang on it.

## Tradeoffs accepted

- A vendor does not see the vendor's page until there is a portal.
- Two pieces add links to the same navigation at once, the three screens and the vendor's page. The founder's session joins them at the second merge.
- Agent 4's report is held to what the books say. What staff and agents did in the month is not in it.

## Revisit

- Item 17, when the demo's audit log holds people's work on the made-up world's days, or when a firm uses the product.
- The vendor's page, when the vendor portal is specified: which of its figures a vendor may see.
