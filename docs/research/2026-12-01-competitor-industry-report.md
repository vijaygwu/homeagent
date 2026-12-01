# Research note: what the competitor's industry report of 2026 says

Read on: 2026-12-01
Read by: the founder's session, in a file the founder passed on
Source: "State of the Industry 2026", a report Vantaca published, 32 pages, as a PDF the founder had on the laptop. The founder passed the file on with no words. The session read the file and nothing else: no page of the company's site was opened, and nothing needed a form, a login or any contact with the company.

## How to read this note

- This is a vendor's own report, written to sell. Its figures are its own: counts from its platform as of September 2026, and three surveys a research firm ran for it in June 2026 (470 homeowners, 195 of them board members; 84 executives of management companies; 100 service providers). Nothing was checked.
- Where it compares companies that use its agents with companies that do not, the two groups were not chosen at random, 61 against 40 companies in the main comparison, and the report itself says the gap shows no cause.
- Everything below is a summary in our own words. No sentence, chart, heading or name of the report was copied, its picture of four stages of how a company uses such software is not used, and the file is not kept in the repository (`CLAUDE.md`, clean-room rule). No build agent is shown it.
- "The plan" is `docs/plans/2026-11-23-agent-first-hoa-platform.md` as it stood before this note.

## Part 1: what the report says, and what we had

| # | What the report says | What we had |
|---|---|---|
| 1 | Answering owners is where its agents are measured doing the most. Of about 20,000 requests owners sent in, 47% were settled with no person. The first answer came in 5.5 minutes at the median, and a request that needed a person reached a manager in 2.7. By email, 17.6 minutes against 12 hours where no agent answers. One caller in 13 asked for a person. A home sends about 28 emails a year and makes 6 payments | Nothing built. The plan has agent 2, reply drafts with cited answers, and agent 3, the assistant in the portal |
| 2 | Violations are frequent: about five a minute across 6.5 million homes, against two work orders. One notice in nine is about a trash container, more than every kind about vehicles together. By state the kinds cited most differ: mailboxes, weeds, shutters, mildew | Inspections by hand are built, for lawns, trash containers and parked vehicles. The agent that reads the photographs is being built |
| 3 | Service providers want to see where an invoice stands. Three in four name slow approvals as a main trouble, 69% call an invoice's status critical, 28% are still paid by paper check and 58% wait 31 to 60 days. On its own platform an invoice is processed in five days at the median and 0.3% are paid late | A vendor's page for staff, with days to pay. Nothing a vendor can open |
| 4 | Owners feel uninformed. 16.8% say they get all the information they need on the association's money and work. 39% call their dues too high, and 73% would accept an increase that is explained. Board members rate their management company 8.0 of 10 and other owners 5.2 | The owner's portal shows a home's balance, charges and payments. Nothing on where the dues go |
| 5 | Its headline figure, 669 homes for each staff member against 436, is tied to work that starts when something arrives and not when a person opens a list | Every agent's run is started by a command a person or a script runs. The product has nothing that runs by itself (`CLAUDE.md`) |

## Part 2: in the report, and already in the plan

- Assessments rose about half in five years, insurance by three quarters, and policies moved to deductibles by percentage. The report rests on a set of policy documents it read. Reading an association's own policy is not in the plan; agent 9 reads vendors' certificates. Not added.
- About 40% of payments to associations arrive by check. Lockbox files from banks are in the backlog.
- A third of a board's approvals of invoices are made at night or on a weekend. The board's portal is in M3.
- Requests to the architecture committee that hold a picture made by a model went from 9 to 1,813 a year, and chargers for electric cars now lead the requests. Architectural requests are in M2, and their drafts with agent 7.

## What followed

The session put five things to the founder, each with an estimate, and recommended the first and then the second. The founder chose all five (`docs/decision-logs/0072`).
