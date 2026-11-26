# 0019: M1 child 4 accepted and merged, which completes the M1 goal

Date: 2026-11-25
Decided by: the founder's session, while the founder was away. Accepted by the founder as it stands on 2026-11-25, on the session's summary.

## Decision

1. Child 4 (`docs/specs/m1-4-replay-close.md`) is accepted as complete on branch `m1-4-replay-close`, merged into `main` and pushed.
2. With it, the M1 target is met eleven days early: one synthetic association (`assoc-001`, 272 units) closes one month (January 2025), and its books agree to the cent with a calculation that shares no code with the ledger. The target date was 2026-12-06.
3. The implementing agent's 41 choices in `docs/decision-logs/0015` stand as it made them. Items 1 and 36 were not choices but the two points it stopped on, which `0018` settles. Four others a reviewer should look at first:
   - **The fixture's second ledger has no opening cash** (0015, item 2), so its 24 stored balances are all zero. Stored balances with figures in them are tested by tests that build their own books.
   - **`closed_at` is the time of the closing statement, not of the transaction** (item 4). The two differ by milliseconds inside one command.
   - **The database does not require a stored balance to belong to a closed month** (item 6). Only `close_period` writes the table, and the app role can still insert a well-formed row around it.
   - **`verify_ledger` prints one line per list, not one per row** (item 29): 40 checks without a flag.
4. The agent's proposed rows for `make check` and `make replay` were added to `CLAUDE.md`, word for word.
5. `web/src/styles.css` gained the page's styles. The spec's file list does not name it. It is not a shared path.

## Why

The founder's instruction for this stretch, given on 2026-11-25: "yes for all the next steps I will be away for the next 4 hours so go with the recommended options and do not ask any questions". The founder had been told that child 4 would be checked like child 3 and merged if clean.

Evidence, all observed by the session on 2026-11-25 on commit `dada395`:

- `make check` exited 0 after `git clean -Xdf -- server web` and a no-cache build: 692 pytest tests, 44 Vitest tests, 2 Playwright tests. First full-scale load 52.308 seconds with 22,294 commands. First replay of `assoc-001` through 2025-01-31: 781 commands executed in 4.475 seconds, against a limit of 30. Second replay: all 781 replayed. `verify_ledger` passed all 43 checks both times. Working tree clean afterward.
- 108 probes written from the spec passed, with real requests as admin, accountant, manager and read-only staff and with raw SQL as the app and owner roles. Four of them first failed on the session's own mistakes (a `period_label` that is not a month, and the error code of a refused permission, which is `forbidden`) and passed once the probe was corrected.
  - The trial balance of `assoc-001` for January 2025 equals the table in the spec account by account: 366,251.36 on each side of the operating fund, 848,791.47 on each side of the reserve fund. It equals the 24 stored balances and the session's own sums of the journal lines. 4 units owe and 198 are in credit.
  - The February figures of L4-7a, written out by hand in the probe, are exactly what the endpoint shows while the month is open and what the 24 stored balances hold after it closes.
  - Every refusal answers as specified and writes nothing: commands dated in a closed month, a second close, a close out of order, a month with no period, an association with no ledger, a manager and a read-only user closing, no session, months that are not months.
  - `period_balance` refuses `UPDATE`, `DELETE` and `TRUNCATE` for both roles, refuses a second row for one period and account, a closing figure that does not add up, and an account or a period of another association, and shows nothing without the company set. A closed month cannot be reopened by raw SQL.
  - An application of one cent with no lines behind it, inserted by raw SQL, makes `close_period` end `not_tied` with the problem named, and the month stays open.
- Closes and posts that really overlap, in two connections with no forced order, 56 pairs with three timings: every time the post was either in the stored balances or refused with `period_closed`. Both results occurred. Two closes of one month at once, 10 pairs: one executed, the other found the month closed. With the period lock removed on purpose, the same script failed 11 of 16 pairs: a post landed in a closed month and was missing from its stored balances. The file was restored.
- 31 deliberate breaks each failed a test: 9 of the close, 4 of the endpoints, 5 of the replay, 2 of the oracle, 3 of `verify_ledger`, 4 of the migration and 4 of the page. The tests passed again after the last restore (255 pytest in the folders used, 44 Vitest).
- `verify_ledger` for January still passed after a charge and a payment dated in February were recorded (L4-12a at full scale).
- The ten test cards match the spec's table word for word. The branch adds no suppression or skip and no dependency, its commits carry the repository's configured author, and a scan of its documents found no secret.
- Every edit to an existing test was read. Each is one the parent's table, decision log 0017 item 4, or decision log 0018 allows, and none removes or loosens an assertion.

Beyond the spec, which rules out more than one association and month at full scale: `assoc-003` (206 units) was replayed through 2025-02-28, 1,028 commands in 6.501 seconds, January and February were closed in turn, and `verify_ledger` passed all 40 checks for each.

## Not verified

- The page by eye. Vitest and one Playwright test exercise it.
- Seeds other than 1, and quarterly or annual billing at full scale. The small-scale test covers one association of each kind.
- The cost of the close's four checks after many months of documents. It was not measured.
- The overlap tests on any machine but this one.

## Tradeoffs accepted

- Item 3, third bullet: a stored balance written around the command would be caught by `verify_ledger` and the tests, not by the database.
- A merge into `main` that the founder did not look at first. It can be reverted: the migration has reverse SQL.

## Revisit

When the founder is back, together with `0012` to `0018`.
