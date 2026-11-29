# Screens piece 1: the association in view, progress

Spec: `docs/specs/u1-the-association-in-view.md`. Branch: `u1-the-association-in-view`, cut from `main` at `37eb566`. Built in one run by one agent, in its own worktree, `homeagent-u1`, with its own two Compose projects, `homeagent-u1` and `homeagent-u1-prod`. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` was exported empty in the shell before every command. Choices the spec left open are in `docs/decision-logs/0056-u1-choices.md`.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec, decision log `0055`, the sibling's spec, the look spec as amended, `docs/specs/m2-2-work-in-view.md`, the repairs' spec and its progress file, `docs/specs/m0-foundations.md`, the rules of `docs/specs/m1-ledger.md`, and the code the brief names. What was read whole and what in part is under "Not verified".
- 2026-11-28: `make up` in this worktree's own project: exit 0, in 83 seconds. The world was then built by the six check scripts of `make check`, and every browser file was run once against it, on the code as the branch was cut, so that the world stands as `make check` leaves it.
- 2026-11-28: **The build began with the browser test of U1-18**, as part 4 of the spec asks: see "The test of U1-18 before the change".
- 2026-11-28: The two readings in `server/work/api.py`, `book_months` in `server/work/items.py` and `closing_cash` in `server/ledger/balances.py`, with `server/work/tests/test_associations.py`, ten tests. Commit `1490ae3`. `make types`, in a commit of its own, `bce85fa`.

- 2026-11-28: Part 4, the header, the list, the lines of part 5, the style sheet's rules, and the Vitest tests with the edits rule 4 lists. Before any existing test was changed, the whole Vitest suite was run against the new screens: 46 tests failed, in 18 files, and each failing line was looked up in rule 4's list before it was touched; none was outside it.
- 2026-11-28: The browser files: the edits rule 4 lists, the new file's five tests and the new test of photographs. The world was built a second time by the six check scripts and every browser file run in the order of its name.

## The test of U1-18 before the change

The test was written first, in the new file `web/e2e/zz-association-in-view.spec.ts`, and run on the code as the branch was cut (`37eb566`; nothing under `web/src/` was changed yet).

- **It failed, as the spec expects.** After a click on the tab **Statements** and a press of Shift, the tab's computed `outline-style` was `solid`, where the test asks `none`: `Expected: "none"`, `Received: "solid"`, at the line after the press of Shift. `docker compose --profile e2e run --rm e2e npx playwright test zz-association-in-view` exited 1, `1 failed`. So part 4 is built.
- **What other keys did**, in a scratch file run beside it and removed since, on the same click on the same tab, at 1440 by 960 in Chromium:

  | After the click, the key | `outline-style` | `:focus-visible` |
  |---|---|---|
  | none | `none` | no |
  | Shift | `solid`, 2px | yes |
  | a letter key, `a` | `solid`, 2px | yes |
  | ArrowDown | `solid`, 2px | yes |
  | Meta | `none` | no |
  | Control | `none` | no |
  | Alt | `none` | no |

  The tab held the keyboard's place after the click in every case. A link of the side navigation, clicked and then given the same key, read the same in every row: that link is left as it is, by the spec.
- So the box comes with Shift, a letter or an arrow, and not with Meta, Control or Alt alone. A screenshot taken with Shift held, as macOS takes one, draws it.

## The statements the list sends (U1-6)

Counted once by `CaptureQueriesContext` in the test of U1-6, which compares the numbers and does not pin them. Each figure includes the five statements around the reading itself: the test client's savepoint and its release, the session, the company's fence and the staff member.

| The company holds | Statements |
|---|---|
| the fixture's two associations and 3 more without books | 15 |
| the same and 27 more without books, 32 in all | 15 |
| and one statement of an open month that is not reconciled | 16 |
| and three reconciled statements of open months, in two associations | 19 |

The ten of the reading itself, with 3 associations as with 30: two for the months (`book_months`), one for the proposals, two for the bills, one for the statements of open months, one for the bank accounts, one for the packets, one for the stored cash and one for the associations with their units. A statement of an open month adds the one that reads the reconciliations, for however many statements there are, and each reconciled statement of an open month adds the one that reads the bank's figures: 16 and three are 19. With no statement of an open month at all, the statement that reads the reconciliations is not sent, as for the board; the test's "with none" therefore holds one statement that is not reconciled.
