# 0040: Seventeen items added to the plan after the competitor's pictures

Date: 2026-11-27
Decided by: the founder, in the session, in one answer to a list of seventeen.

## Decision

The founder passed on 31 pictures of the competitor's public pages and product videos and asked what they show that the plan and the specs lack. The founder's session found seventeen things (`docs/research/2026-11-27-competitor-pictures.md`) and offered three choices: add all seventeen to the plan and specify the first three next; add only those three; or keep the list as a note. The founder chose the first, which the session had recommended.

| # | Item | Milestone |
|---|---|---|
| 1 | A board of every association for the day | M2 |
| 2 | A staff member's own work queue | M2 |
| 3 | A page that shows an agent's run | M4 |
| 4 | A daily watch on each fund | M4, with agent 5 |
| 5 | A second look at a bank item after a set time | M4, with agent 5 |
| 6 | A manager's brief before a board meeting | M4, with agent 4 |
| 7 | The financial packages of all associations in one run | M4, with agent 4 |
| 8 | A budget worksheet | M1 |
| 9 | Year-end tax forms for vendors | M1 |
| 10 | A vendor's choice of how to be paid | M3 |
| 11 | A vendor's own page | M3 |
| 12 | A clean-up list for vendor records | M2 |
| 13 | Associations ranked by what they earn the firm | M2 |
| 14 | The firm's contract with each association | M2 |
| 15 | What onboarding sets up beyond the books | M5, with agent 10 |
| 16 | More for the owner | M3 |
| 17 | Reports of activity | M2 |

The plan (`docs/plans/2026-11-23-agent-first-hoa-platform.md`) is changed to match: the rows for M1 to M5, a new table "Added on 2026-11-27" with an estimate and a note for each, the total, and two open questions.

## Why

The founder wants the product to cover what the competitor shows, and had said so on 2026-11-25 (`0020`). The pictures show the product in use, which the pages read then did not, so they show more.

Items 1 to 3 come first because they are what makes agents visible: a board of all associations each morning and each run as a list of what was done. They read what the product already holds and write nothing, so they are cheap, and they are what a firm's owner sees first in a demo.

## Effect on effort

These are the session's estimates, not measurements. In coding-agent time the seventeen come to about thirteen weeks: 6 days in M1, 3 weeks in M2, about 3.5 weeks in M3, about 4 weeks in M4 and 1.5 weeks in M5. M0 to M4 on synthetic data rises from roughly 23-25 weeks to roughly 35-37. The human-team column of the plan was not worked out again.

**Build order, decided by the founder the same day:** items 1 to 3 are specified next and built once the screens have their new look (`docs/specs/d1-look-of-the-screens.md`, `0038`). The other fourteen are built after the demo month, with the ten of 2026-11-25. The check on 2027-03-28 keeps its date.

## Tradeoffs accepted

- About half as much again to build before M0 to M4 is complete.
- Two items need something the product does not have and `CLAUDE.md` says not to add inside a task: work that runs by itself at a set time (items 4 and 5). That is decided with the first of their specs.
- Item 4, as the pictures show it, has an agent post a correction to the books by itself under a limit by amount. Design rule 2 starts every command that moves money at Suggest. The item is in the plan as a watch that finds the cause and proposes the correction; whether it may ever post one by itself is decided with its spec and not here.
- Items 10 and 11 are a vendor's payments. They stay behind the processor (design rule 5) and are tested against a simulated one. A real one needs an account with a processor, which needs outreach.
- Item 9 can be built and checked on made-up data. Filing a real form needs a filing service and a reading of the form's rules.
- Item 6 needs minutes of meetings, which were in the undated backlog. They are now part of its estimate.
- The plan said no more agents go into M4 after agent 12. None of the seventeen is a new agent: items 4 to 7 are work of agents 4 and 5, and item 15 of agent 10. M4 still grows by about four weeks.

## Revisit

When each milestone gets its spec: the additions that belong to it are specified then, and any that turns out much larger than estimated comes back to the founder.
