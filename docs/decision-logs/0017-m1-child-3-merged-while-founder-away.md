# 0017: M1 child 3 accepted and merged, and one allowance given to child 4

Date: 2026-11-25
Decided by: the founder's session, while the founder was away. Accepted by the founder as it stands on 2026-11-25, on the session's summary, which named the two choices a user would notice: `period_closed` in place of `duplicate` for a repeat dated in a closed month, and a period label trimmed without an error.

## Decision

1. Child 3 (`docs/specs/m1-3-owner-vendor-ledgers.md`) is accepted as complete on branch `m1-3-owner-vendor-ledgers`, merged into `main` and pushed.
2. The implementing agent's 36 choices in `docs/decision-logs/0014` stand as it made them. Four of them a reviewer should look at first:
   - **One statement of a child 2 test was edited** (0014, item 2). `TRUNCATE journal_entry, journal_line` as the owner role is now refused by PostgreSQL before any trigger is asked, because the four new tables reference `journal_entry`. The statement that must reach the trigger now names the four document tables too, and the bare statement moved to the group refused before a trigger. Every statement is still tried and still refused.
   - **The shared fixture bills with no reserve share, and codes its invoice to tree service** (0014, item 1), so that two child 2 tests that read the fixture's balances did not have to change. The reserve split is tested by tests that build their own books.
   - **`server/ledger/owner.py`** (0014, item 3) is a file the spec's list does not name. It holds what the two owner commands share.
   - **A repeated period label or invoice number that is also dated in a closed month reports `period_closed`, not `duplicate`** (0014, item 14). The spec's order of work (post, then insert) gives that.
3. A `period_label` with spaces around it is trimmed before it is checked, like every other string in a payload (M0's rule in `server/actions/registry.py`). `"2025-01 "` is therefore accepted as `2025-01`. The spec's "anything else ends `validation_error`" is read as applying after trimming.
4. **An allowance for child 4 that the parent spec's table does not list.** Child 4's spec gives each test company's second association a ledger with its first month closed. Tests of children 2 and 3 use that association as "the one with no ledger" (`test_registry.py`, `test_checks.py`, `test_documents.py`, `test_commands.py`, `test_database_rules.py`). Child 4's agent may change such a test only so that it makes its own association without a ledger (the helper for that exists in `server/ledger/tests/books.py`), or only in a comment where the test's result does not depend on the ledger. Every assertion stays, and each edit is reported under rule 3. Any other change to an existing test still stops the agent.
5. Child 4 is started with a background agent on branch `m1-4-replay-close`, cut from `main` after this merge.

## Why

The founder's instruction for this stretch, given on 2026-11-25: "yes for all the next steps I will be away for the next 4 hours so go with the recommended options and do not ask any questions". The next steps the founder had just been shown were: finish checking child 3, merge it and push, start child 4.

Evidence for item 1, all observed by the session on 2026-11-25 on commit `509afc4`:

- `make check` exited 0 twice. The first run followed `git clean -Xdf -- server web` and a no-cache build: 622 pytest tests, 28 Vitest tests, 1 Playwright test, first full-scale load 51.012 seconds with 22,294 commands executed, second load 22,294 replayed, all 12 `verify_world` checks both times, working tree clean afterward. The second run gave the probes a fresh database: the same counts, first load 51.573 seconds.
- 161 of 161 probes written from the spec passed, with real requests as admin, accountant, manager and read-only staff and with raw SQL as the app and owner roles. They cover L3-1 to L3-11 with L3-9a, the roles of L3-17, the replay of L3-18, the database half of L3-14, L3-15, and a bill that would have needed an entry in a closed month and kept nothing.
- The 780 money events of `assoc-001` dated in January 2025 were run through the three commands in file order over HTTP, in 19.5 seconds. The trial balance as of January 31 equals the table in `docs/specs/m1-4-replay-close.md` account by account: 366,251.36 on each side of the operating fund and 848,791.47 on each side of the reserve fund, with 4 units owing and 198 in credit. Every unit's receivable and prepaid balance and every vendor's payable equal what the events alone give.
- A tie-out written by the session, sharing no code with `server/ledger/checks.py`, found no difference between documents and journal lines on any date in three associations. The agent's four checks found no problem on any date either.
- Calls that really overlap, 30 pairs each, in two connections: a bill and a payment for one unit; two payments against one charge; two bills over one prepaid payment; the same bill twice; the same vendor invoice twice. No money was applied twice and each repeat ended `duplicate`. The first, fourth and fifth pairs are ones the agent's report lists as untested. With the unit lock removed on purpose, the same script failed three of the five, and `owner_ledger_problems` reported the charges applied twice; the file was restored.
- 15 deliberate breaks of the application walk, the commands, the checks and the migration each failed a test. The tests passed again after the last restore (185 in `ledger/tests` and `test_fence.py`).
- The seven test cards match the spec's table word for word. The branch changes no file outside those the parent spec gives child 3, adds no suppression or skip, and its nine commits carry the repository's configured author.

Item 4: without it the agent would stop on the first of those tests, and the founder asked for no questions. The alternative, a third association in every test company, would change counts in many M0 tests and is the wider change.

## Not verified

- A full-scale replay in process, and its time against child 4's limit of 30 seconds. Over HTTP the 780 commands took 19.5 seconds, 25 ms each, which includes the request.
- The cost of the four checks on an association with two years of documents.
- Seeds other than 1.

## Tradeoffs accepted

- Item 2, fourth bullet: a caller's wrong date can hide a duplicate behind `period_closed`.
- Item 3: a label the caller typed with a stray space is stored without it and no error is shown.
- Item 4: a test of an earlier child is edited by a later child's agent, inside the narrow limits above.

## Revisit

When the founder is back: the four choices under item 2, and item 4.
