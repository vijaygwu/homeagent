# 0020: Ten items added to the plan after reading the competitor's product pages

Date: 2026-11-25
Decided by: the founder, item by item, in the session.

## Decision

The founder's session read the competitor's public pages on 2026-11-25 (`docs/research/2026-11-25-competitor-public-pages.md`) and found 13 things those pages show that the plan did not have. The founder decided each one:

| Item | Founder's choice | The session had recommended |
|---|---|---|
| Billing of the management company's own fees | Add to M2 | Add to M2 |
| Workload and overdue-work reports for the firm's leaders | Add to M2 | Backlog |
| Announcements and events | Add to M3 | Add to M3 |
| Amenity booking | Add to M3 | Backlog |
| Resident offers and perks, with made-up offers for now | Add to M3 | Leave out |
| Vendor spend dashboard | Add to M3 | Backlog |
| Drag-and-drop editor for community emails and websites | Add to M3 | Leave out |
| Mobile app for managers | Add to M3 | Backlog |
| Text messages to homeowners | Add to M4 | Later, after legal review |
| Agents reachable from Microsoft Teams | Add to M4 | Leave out |
| Lockbox payment files | Backlog, no date | Add to M5 |
| Vendor self-service (join by link, bank details, payment status) | Backlog, no date | Add to M3 |
| Managed accounting service | Backlog, no date | Leave out |

The comparison with other firms that the competitor sells beside its analytics is left out. It needs many customers.

The plan (`docs/plans/2026-11-23-agent-first-hoa-platform.md`) is changed to match: the rows for M2, M3 and M4, a new table "Added on 2026-11-25", the backlog line and the list of dependencies.

## Why

The founder wants the product to cover what the competitor shows. Where the founder's choice differs from the session's recommendation, the founder's choice stands.

## Effect on effort

These are the session's estimates, not measurements. In coding-agent time the ten additions come to about nine weeks: about 4 days in M2, 6 weeks in M3 and 2 weeks in M4. M0 to M4 on synthetic data rises from roughly 14-16 weeks to roughly 23-25.

The check on 2027-03-28 is about the demo month being shown to one firm owner. None of the ten additions is part of the demo month.

**Build order, decided by the founder the same day:** everything the demo month needs is built first, and the ten additions after it. The check keeps its date. The alternative was to build each addition inside its milestone, which would have put the demo month about nine weeks later.

## Tradeoffs accepted

- More to build before M0 to M4 is complete, most of it in the portals.
- Text messages to homeowners are built before the legal review the plan asked for. Consent is recorded per person before any text, and until a real sender is registered the channel runs only against a simulated provider.
- Four additions cannot be finished on synthetic data alone: the mobile app needs store accounts to release, Teams needs a Microsoft tenant to test, published websites need hosting, and real offers need brands, which need outreach.
- The plan said no more agents go into M4. Text messages and Teams are channels for agents already listed, not new agents, so that rule is kept in its words. M4 still grows by about two weeks.

## Revisit

When each milestone gets its spec: the additions that belong to it are specified then, and any that turns out much larger than estimated comes back to the founder.
