# 0018: Two edits to existing tests that child 4's spec forces are allowed

Date: 2026-11-25
Decided by: the founder's session, while the founder was away. Accepted by the founder as it stands on 2026-11-25, on the session's summary.

## Decision

Child 4's agent stopped on two existing tests that fail with what its spec asks for (`docs/decision-logs/0015`, items 1 and 36). It built everything else and left both tests as they were. The founder's session makes the two edits, exactly as the agent described them:

1. `test_funds_and_accounts_do_not_change_under_posted_lines` in `server/ledger/tests/test_database_rules.py`: `assert Fund.objects.count() == 2` becomes `== 4`, with a comment. The count is of the whole test company's funds. The spec gives the company's second association a ledger, so there are two more.
2. `renders the loaded rows and appends the next page on Load more` in `web/src/pages/Associations.test.tsx`: each of the three rows it expects gains a fifth text, `"Trial balance"`, and the comment above the test names the link. The spec gives each row of the associations page that link.

## Why

The founder's instruction for this stretch, given on 2026-11-25: "yes for all the next steps I will be away for the next 4 hours so go with the recommended options and do not ask any questions".

Both edits change an exact expectation to another exact expectation. Neither removes an assertion or makes one looser: the first still fails if a fund is deleted or added, and the second still lists every cell of every row. Each follows from a sentence of `docs/specs/m1-4-replay-close.md` ("Fixture", and "Each row of the associations page gains a link"). They are the same kind of edit as the counts in `FENCED_TABLES`, which the parent spec lets every child change.

## Alternatives considered

- Leaving the merge for the founder. The edits are mechanical and the founder asked for no questions.
- Counting only the first association's funds in the first test. That would assert less than before about the company.
- Building the link so that the old test does not see it (hidden from the accessibility tree, or as a row header). The agent rejected both as worse for a person using a screen reader, and so does this session.

## Tradeoffs accepted

A later child's needs changed two expectations in tests of earlier work, without the founder seeing the change first.

## Revisit

When the founder is back, together with `0015` and `0017`.
