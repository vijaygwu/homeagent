# Research note: what 31 pictures of the competitor's public pages and videos show

Seen on: 2026-11-27
Seen by: the founder's session, in pictures the founder took and passed on
Sources: 31 pictures of Vantaca's public site and of the product videos shown on it. The founder took them in a browser. None needed a form, a login or any contact with the company. The session saw the pictures and nothing else: no page was opened and no video was played by it.

The founder passed the pictures on twice that evening: first to say what look was wanted (`docs/decision-logs/0038`), then to ask what they show that the plan and the specs lack. This note answers the second.

## How to read this note

- These are a vendor's own marketing pictures and demonstrations. What a screen shows in a video is what the vendor chose to show. Nothing was checked.
- Everything below is a summary in our own words of what the product does. No text, screen, layout, name of an agent or image was copied, and the pictures are not kept in the repository (`CLAUDE.md`, clean-room rule).
- A picture shows a moment. Where a feature is named from one screen, how it works behind the screen is not known.
- "The plan" is `docs/plans/2026-11-23-agent-first-hoa-platform.md` as it stood before this note. "The specs" are the files of `docs/specs/` on that day.

## Part 1: in the pictures, and in neither the plan nor a spec

| # | What the pictures show | What we had |
|---|---|---|
| 1 | A board of every association for the day, one square each: done, in progress or needs review | Nothing. The plan has workload reports, not a board for the day |
| 2 | A staff member's own work: counts by kind (bank accounts to reconcile, associations out of balance, lockbox files, resale requests) and the items under each | Nothing |
| 3 | An agent's run as a page: what started it, a list of each task and its result, how far it is, and what it left for a person | The invoice agent's one proposal, and the audit log |
| 4 | A daily watch on each fund: an agent notices a fund out of balance, finds the entry that was coded to the wrong fund, and posts the correction under a limit by amount, with a copy to a supervisor | Agent 5, the month-end assistant, is planned. Watching every day, finding the cause and limits by amount are not |
| 5 | A bank item that matches nothing is looked at again after 48 hours | Nothing. It needs something that runs later by itself, which the product does not have |
| 6 | A brief for the manager before a board meeting: the month's key figures, a short summary, the variance to mention, and what each board member is likely to ask, from earlier minutes | The board packet. Minutes and a meeting calendar are in the undated backlog |
| 7 | The month's financial packages for every association made in one run, as files, sent by email with a cover page | One packet at a time, on screen and in print |
| 8 | A budget worksheet: accounts down, months across, by fund and year; proposed and then approved; actuals refreshed; an account added; exported | A budget is adopted by a command and cannot be changed |
| 9 | Year-end tax forms for vendors (1099): made, reviewed, exported for filing | Nothing |
| 10 | A vendor chooses how to be paid: an ordinary bank transfer, one the same day for a fee, a card, or a mailed check. A code sent by email is asked for before bank details change | Vendor self-service is in the backlog, without these |
| 11 | A vendor's own page: earned this month, paid, waiting, how long payment takes, across the firms it works for | The planned vendor portal covers submitting invoices |
| 12 | A list of vendor records with something wrong (no email, a bad address) and a way to fix each; how many vendors were invited and how many joined; staff seeing the portal as a vendor sees it | Nothing |
| 13 | Associations ranked by what they earn the firm, in bands, with the direction of change; homes and associations under management over time | Billing of the firm's fees is planned. Ranking and growth are not |
| 14 | The firm's contract with each association, with administrative fees and management fees billed apart, and the share paid | Fee billing is one line of the plan, with no contracts |
| 15 | At onboarding: fields of the firm's own on an association and on an owner, groups of settings applied together, a vendor's service contracts, a standard chart of accounts for the firm that remembers how earlier associations were mapped to it, and an association that is not live yet | Agent 10 is planned without these |
| 16 | For the owner: charges to come, automatic payment, more than one home, a directory, questions and answers, and an inbox sorted by kind with what needs attention first | The owner's portal shows a balance and activity |
| 17 | Reports of what staff, homeowners and vendors did | The audit log |

## Part 2: in the pictures and in the plan, not yet specified

- M2: the workflow engine with a drawing of its steps and branches, violations, architectural requests, work orders, mailed letters, the steps of delinquency, billing of the firm's own fees.
- M3: paying online, requests and documents for the owner, announcements and events, booking of shared spaces, offers, a board member's approvals, the vendor portal and the dashboard of vendor spend, the editor for emails and websites.
- M4: the onboarding, month-end, packet, inbox and homeowner agents, with voice, text messages and Microsoft Teams as channels.
- Backlog: lockbox files, resale ordering, minutes of meetings.

## Part 3: in the pictures and built

The ledger with its funds, bank reconciliation, the statements, the governing documents, the coding of invoices by an agent with a person's approval, and the owner's balance.

## What stands out

- The pictures sell the agents by showing their work: a board of all associations each morning, and each run as a list of what was done. We have agents and an audit log, and no page that shows either as work done. Rows 1 to 3 are that page, and they read what the product already holds.
- Their agents post corrections to the books by themselves under a limit by amount. Ours start at Suggest for anything that moves money (design rule 2). Row 4 has to be specified inside that rule.
- Much of the vendor product is about how a vendor is paid and how fast. That is the processor's part in our plan (design rule 5).

## What happened next

The founder added all seventeen to the plan and asked for rows 1 to 3 to be specified next: `docs/decision-logs/0040`.
