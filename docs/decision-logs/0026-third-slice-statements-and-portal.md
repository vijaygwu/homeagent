# 0026: a third slice, built in parallel: budgets and statements, and the owner portal

Date: 2026-11-26
Decided by: the founder for the choices in the two tables; the founder's session for the design that follows. The design is to be confirmed by the founder with the specs.

## Decision

Two more pieces are specified: `docs/specs/m1-8-budgets-statements.md`, which is the "Budgets and statements" child of M1, and `docs/specs/m3-1-owner-portal.md`, the first piece of M3. The founder asked what could be built in other worktrees while agent 1 (`docs/specs/m4-1-invoice-agent.md`) was still being built, and chose both of the two pieces of the demo month that do not need agent 1's code. The three other pieces of the demo month (the lender questionnaire, the board packet and the work order) reuse agent 1's model client and spend guard, and wait for it to merge.

### The founder's choices

| Question | Choice | Alternatives offered |
|---|---|---|
| What to build in parallel | Both: statements with budgets, and the owner portal's sign-in and balance | One of the two; nothing until agent 1 merges |
| How an owner gets a login | Staff make an invite link and the owner sets their own password | Demo logins made by a script only |
| What an owner sees | The balance of each home and the charges and payments behind it | The balance only |
| Statements | On screen only | Also a CSV download; also a PDF |
| The made-up world's budget | Twelve equal months | Seasonal months |

The founder took the recommended option each time.

### The design that follows

For budgets and statements:

1. **A budget is a plan beside the books.** It posts nothing, is adopted once per fiscal year, and is never changed. An agent may propose one and no more, because the plan gives budget adoption to the board.
2. **A fiscal year is named by its first month.** `Association.fiscal_year_start_month` already exists, so the statements honour it from the start, and no year needs a label that means one thing in January associations and another in July ones.
3. **Statement figures are signed on their natural side.** The parent's rule that a response never shows a sign was made for journal lines, which have a side. A net loss or a "due to" that has turned into a "due from" is a negative figure a reader must see.
4. **The fund balance is shown in three parts** because nothing is closed at year end yet: the fund balance accounts, the results of earlier years, and the year so far. When the year end child closes the earlier years into the accounts, the total does not move.
5. **Age is counted from a charge's due date and a bill's invoice date,** in four columns ending at 30, 60 and 90 days. A bill has no due date yet.
6. **Each statement is one SQL statement,** as the trial balance is, so that a statement is one moment of the database.
7. **The world's budget is worked out, not generated.** It is a rule over figures `world.json` already holds: the month's income, the share of it the association plans to spend spread evenly over nine trades, half of the reserve income spread over three, the bank's fee and a month of interest on the opening reserve cash. So the generator, the two files and every pinned hash stay as they are, which also keeps this piece from colliding with agent 1's golden set. The rule is written twice, once for the adoption and once in the oracle, so that a mistake in one shows.
8. **Adopting the world's budget is its own step,** like reconciling and closing, not part of the replay. The replay's command counts do not change.
9. **A second oracle,** in a file of its own, so that the first is not edited by two branches at once.

For the owner portal:

10. **A new app, `server/portal/`,** and two small changes to the staff sign-in, in its backend and its view. Owners are a second model that signs in, with Django's `authenticate` and `login` and django-axes, not a session or a lockout written by hand.
11. **The invite link is stored nowhere.** A command's result and payload are both stored, so the command returns only the invite's id. The link is the id signed with the server's secret, worked out when an admin or a manager takes it. The row's own expiry and "newest unused" rule decide whether it still works. The token sits after `#` in the address, which a browser never sends to a server, so no server log holds it.
11a. **Taking a link is recorded.** Whoever holds a link can set the owner's password, so each taking writes an audit entry naming the staff member. It is a `POST` for that reason.
12. **Setting a password is outside the action layer,** as creating staff is, because a command's payload is audited and a password must never be. It writes its own audit entry without it.
13. **One browser, one session.** Staff and owners share the session cookie, and each kind of endpoint accepts only its own kind of user. A test takes the list of endpoints from the exported schema, so an endpoint added later is covered.
14. **Lockout is counted apart,** under `portal:<company id>:<email>`, and the staff sign-in refuses a name that starts with `portal:` however it is typed, so that nobody can lock an owner out through the staff page or a staff member through the owners' page.
15. **An owner sees a unit only while they own it,** and its history only from the day their unbroken ownership began. What came before is one brought-forward figure. The account stays per unit, as M1 decided.
16. **The balance is read as of the database's date.** A charge dated ahead is not shown until its day.
17. **Access can be shut, and shutting is final for what existed.** An invite can reach the wrong person, and a password can leak. Shutting throws the password away, which ends every session for good, and kills every link made before it, also for a person who has not set a password yet. Opening access again restores nothing: the owner needs a new link. A first review of the spec found that flipping one flag would have brought old sessions, the old password and old links back to life.
17a. **A login's email is unique within a company, and each company has its own sign-in address.** A second review found that a staff member, who can create a person with any email and take that person's link, could otherwise learn whether an email is a login at another company and occupy it there for good. A third found that one shared sign-in page still let a login at one company reset the lockout count of the same email at another, and showed in its timing how many companies held it. So the sign-in address carries the company's id, sign-in looks only at that company's logins through the fence, the lockout count is per company and email, and nothing crosses companies: no lookup function, and no table fenced without `FORCE`.
17b. **Opening access throws the password away again,** so that a login turned off by some other route than the command cannot come back with its old password.
17c. **The page takes the token out of the address** as soon as it has read it, so that it is not left in the address bar or in the back and forward history, and every answer of the portal's endpoints is marked not to be stored.

Both specs were read by an independent reviewer with no knowledge of this session before they were confirmed, because the usual outside reviewer could not run that day. The portal spec changed most: items 11, 11a, 14 and 17 are from that review, 17a to 17c from a second, and the sign-in address per company from a third.

For building in parallel:

18. **Each piece keeps its progress in a file of its own** and adds lines to shared files without moving what is there. The founder's session resolves what overlaps at merge and runs the gate on `main` after each.
19. **Expected figures come from a script of the founder's session** that reads only `world.json` and `events.jsonl`. They agree with the trial balances child 7 produced.

## Why

The demo month needs a board packet and a homeowner's balance. Both rest on figures the books already hold and nobody can read. Neither needs a model, so neither waits for agent 1.

## Revisit

- When the year end child closes a year: the three-part fund balance, and budgets for a second year in the replay.
- When email exists: sending the link, and an owner asking for one.
- When a processor exists: paying from the portal.
- If owners turn out to share an email within one company: the one email, one login rule.
- When companies have names of their own in an address: the company's id in the sign-in address.
- When owners can be told by email: telling them that a link was made or a password replaced.
