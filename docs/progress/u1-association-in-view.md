# Screens piece 1: the association in view, progress

Spec: `docs/specs/u1-the-association-in-view.md`. Branch: `u1-the-association-in-view`, cut from `main` at `37eb566`. Built in one run by one agent, in its own worktree, `homeagent-u1`, with its own two Compose projects, `homeagent-u1` and `homeagent-u1-prod`. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` was exported empty in the shell before every command. Choices the spec left open are in `docs/decision-logs/0056-u1-choices.md`.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec, decision log `0055`, the sibling's spec, the look spec as amended, `docs/specs/m2-2-work-in-view.md`, the repairs' spec and its progress file, `docs/specs/m0-foundations.md`, the rules of `docs/specs/m1-ledger.md`, and the code the brief names. What was read whole and what in part is under "Not verified".
- 2026-11-28: `make up` in this worktree's own project: exit 0, in 83 seconds. The world was then built by the six check scripts of `make check`, and every browser file was run once against it, on the code as the branch was cut, so that the world stands as `make check` leaves it.
- 2026-11-28: **The build began with the browser test of U1-18**, as part 4 of the spec asks: see "The test of U1-18 before the change". It failed, so part 4 was built.
- 2026-11-28: The two readings in `server/work/api.py`, `book_months` in `server/work/items.py` and `closing_cash` in `server/ledger/balances.py`, with `server/work/tests/test_associations.py`, ten tests. Commit `1490ae3`. `make types`, in a commit of its own, `bce85fa`. Two lines more in one of the ten tests, for two breaks that would not have been caught: `89a0cba`.
- 2026-11-28: Part 4, the header, the list, the lines of part 5, the style sheet's rules, and the Vitest tests with the edits rule 4 lists. Before any existing test was changed, the whole Vitest suite was run against the new screens: 46 tests failed, in 18 files, and each failing line was looked up in rule 4's list before it was touched; none was outside it. Commit `0e233ca`.
- 2026-11-28: The browser files: the edits rule 4 lists, the new file's five tests and the new test of photographs. The world was built a second time by the six check scripts and every browser file run in the order of its name: 39 passed. Commit `9da842e`.
- 2026-11-28: The photographs were looked at, with scratch photographs of the header and the list in states the gate's do not show. One thing was put right from them: see "The photographs".
- 2026-11-28: The sources of the header, the list and the marks are held to no colour and no HTML. Commit `c2636ed`.
- 2026-11-28: The deliberate breaks, 63, one at a time, each put back. One was caught by no test, and a test was added for it: see "Deliberate breaks". Commit `8748d3a`.
- 2026-11-28: Decision log `0056`, and this file. While the breaks ran the notes were kept under `var/scratch/`: the script that makes the breaks stops unless the working tree is as committed.
- 2026-11-28: The two gates from a clean state: see "The two gates, before the join".
- 2026-11-28: The join, on the word of the founder's session: the close desk's branch, which holds the gate that runs the server's tests side by side and the tracing, merged into this one, the close desk's page brought under the header, and the two gates run again: see "The join with the close desk, the gate and tracing" and "The two gates, after the join".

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
- **With part 4 built** the same test passes: after the click and Shift the tab's `outline-style` is `none`; the tab **Bank**, given the keyboard's place after the key, has `solid` and `2px`, and keeps both after Enter has led to its page.

## The statements the list sends (U1-6)

Counted once by `CaptureQueriesContext` in the test of U1-6, which compares the numbers and does not pin them. Each figure includes the five statements around the reading itself: the test client's savepoint and its release, the session, the company's fence and the staff member.

| The company holds | Statements |
|---|---|
| the fixture's two associations and 3 more without books | 15 |
| the same and 27 more without books, 32 in all | 15 |
| and one statement of an open month that is not reconciled | 16 |
| and three reconciled statements of open months, in two associations | 19 |

The ten of the reading itself, with 3 associations as with 30: two for the months (`book_months`), one for the proposals, two for the bills, one for the statements of open months, one for the bank accounts, one for the packets, one for the stored cash and one for the associations with their units. A statement of an open month adds the one that reads the reconciliations, for however many statements there are, and each reconciled statement of an open month adds the one that reads the bank's figures: 16 and three are 19. With no statement of an open month at all, the statement that reads the reconciliations is not sent, as for the board; the test's "with none" therefore holds one statement that is not reconciled (decision log `0056`, item 8).

The header's reading sends three statements that name the association, its units or its months: one for the association's row with the count of its units, and the two of `book_months`. With the session's three and the test client's two it is eight in all, for an association with books and for one without.

## The time of one read

On the full world as `make check` leaves it, fifty associations of which one has books, with the stack of this worktree and four other builds' containers running on the laptop. Each reading was asked twelve times in a row by a scratch browser file, signed in as the admin, from the `e2e` service through the screens' development server, and timed from the request to the whole answer:

| Reading | Twelve reads, in milliseconds | Middle |
|---|---|---|
| `GET /api/work/associations`, the list, 12,468 bytes | 31 to 50, and one of 165 | 35 |
| `GET /api/work/associations/{id}`, the header | 17 to 32 | 18 |
| `GET /api/work/board?scope=all`, for comparison | 32 to 54 | 38 |
| `GET /api/associations?limit=50`, which the list asked before | 16 to 32 | 24 |

So the list costs what the board costs, and some 11 milliseconds more than the reading it replaced. Nothing was measured beyond fifty associations, and nothing on a quiet machine.

## Edits to existing tests

Every changed line of an existing test, with the line it had on `37eb566`, the commit the branch was cut from, and the reason by the letters of rule 4: (a) the list asks `GET /api/work/associations` and a row has ten fields; (b) a row has one link to a page, the name; (c) a line of links is gone, or holds one link alone; (d) a page's own line with the name is gone; (e) the header asks, or has a heading of the association's name. For every file but `Shell.test.tsx` and `zz-look.spec.ts` that line is also the line on `beb450b`, which rule 4 counts by; those two gained lines at the repairs' merge, and the place rule 4 names is given beside them. No assertion was made weaker, no test was skipped or deleted, and no timeout, threshold, snapshot or suppression was touched.

Vitest:

1. `web/src/App.test.tsx:14`: `NO_ASSOCIATIONS` answers `{items: []}`, with no cursor (a).
2. `web/src/App.test.tsx:37`, `:52`, `:67`, `:89`, `:112`: the stub answers `GET /api/work/associations` (a).
3. `web/src/App.test.tsx:108`: the test's name says that the side navigation leads to the audit log (c).
4. `web/src/App.test.tsx:116`, five lines added after it, and `:118`: the test waits for the list, holds that `main` has no link **Audit log**, and follows the side navigation's (c).
5. `web/src/look.test.tsx:41`: the test's name, and three lines of comment after it (a, b, c).
6. `web/src/look.test.tsx:44` to `:62`: the stub answers `GET /api/work/associations` with three rows of ten fields and no cursor (a).
7. `web/src/look.test.tsx:65` to `:93`: the text of `main` is the list's new words, and two texts more are held: with a search that finds nothing, and reached by the header's link (a, b, c). "The list's text, line by line" has the old and the new.
8. `web/src/pills.test.tsx:411`, `:414`, `:416`: the stub, with the row's ten fields written out (a).
9. `web/src/pills.test.tsx:424` to `:429`: the name is the row's link and no pill, in place of the cell of five links (b).
10. `web/src/portal/PortalApp.test.tsx:1299` to `:1300`: the stub (a).
11. `web/src/pages/Vendors.test.tsx:413`: the stub (a). `:441`: the request the test lists (a).
12. `web/src/pages/Vendor.test.tsx:789`, three lines added after it: the header's request in the list of requests, with a comment (e). The test gives the header no answer; the header then says it could not load, outside `main`.
13. `web/src/pages/TrialBalance.test.tsx:488`: the test's name, and after it a comment and the five fields a row gained (a, b).
14. `web/src/pages/TrialBalance.test.tsx:490`, `:498`, `:505`, `:508`: the stub: the new endpoint, each row with the five fields, no cursor (a).
15. `web/src/pages/TrialBalance.test.tsx:515` to `:518` and `:522`: the page's links are the two names, each to its trial balance, and the name is its row's link (b).
16. `web/src/pages/Bills.test.tsx:942`, two lines of comment added after it; `:946`; `:954`, five fields added after it; `:957`: the stub (a).
17. `web/src/pages/Bills.test.tsx:961` to `:962`, and two lines added after `:963`: the list is drawn with `?tab=bills`, the name leads to the bills, and no link is named **Bills** (b).
18. `web/src/pages/Bank.test.tsx:195`, three lines added after it, and `:197` to `:198`: the page shows no name, no line of links and no link (c, d). Rule 4 names `:196-198`.
19. `web/src/pages/Bank.test.tsx:501`, two lines of comment added after it; `:503`, `:506`, `:510`, `:512`, `:514`: the stub (a).
20. `web/src/pages/Bank.test.tsx:517` and `:524` to `:535`: the list is drawn with `?tab=bank`, and the row's links are the name alone, to the bank page (b).
21. `web/src/pages/Bank.test.tsx:551` to `:559`: in the app `main` has no link, no line of links and no line with the name (c, d). Rule 4 names `:551-558`; the statement ends on `:559`.
22. `web/src/pages/Statements.test.tsx:489`: the comment. `:496` to `:498`: after the statement has come the page has no heading of level 2 and no name (d).
23. `web/src/pages/Statements.test.tsx:513` to `:514` and `:517` to `:525`: no line of links, no line with the name, no link, no name (c, d).
24. `web/src/pages/Statements.test.tsx:543` and `:546` to `:549`: the two selects stand right under the title (d).
25. `web/src/pages/Statements.test.tsx:993` to `:994`: the comment. `:1002` to `:1004`: the statement says the month's state and names no association (d).
26. `web/src/pages/Statements.test.tsx:1053`, three lines of comment added after it; `:1055`, `:1058`, `:1062`, `:1064`, `:1066`: the stub (a). `:1069` and `:1072` to `:1079`: the list is drawn with `?tab=statements` and the row's one link is the name, to the statements (b).
27. `web/src/pages/Statements.test.tsx:1093` to `:1097`: in the app `main` has no link, no line of links and no line with the name (c, d).
28. `web/src/pages/BoardPackets.test.tsx:236`, three lines of comment added after it; `:237`, one line added after it; `:242` to `:245`; `:248`: the line under the title holds **Drafted reports** alone, the headings of level 2 are "Make a packet" alone, and the page shows no name (c, d). Rule 4 names `:234-248`.
29. `web/src/pages/BoardPackets.test.tsx:346`: while it loads the page's one link is **Drafted reports** (c).
30. `web/src/pages/BoardPackets.test.tsx:490` to `:492`: for no such association the line holds **Drafted reports** alone (c).
31. `web/src/pages/BoardPackets.test.tsx:518`: the headings of level 2 are "Make a packet" alone (d).
32. `web/src/pages/BoardPackets.test.tsx:531` to `:533` and `:535`: with no ledger the one line stands under the line of links, and no heading of level 2 and no name is shown (d).
33. `web/src/pages/BoardPackets.test.tsx:940`, three lines of comment added after it; `:942`, `:945`, `:949`, `:951`, `:953`: the stub (a). `:956` and `:959` to `:972`: the list is drawn with `?tab=board-packets`, the row's one link is the name, to the packets, and the list says what a person is choosing for (b).
34. `web/src/pages/BoardPacket.test.tsx:149` and `:960`: a packet's line holds **Packets** alone, with a packet shown and with none (c).
35. `web/src/pages/BoardReports.test.tsx:315` to `:328`: no line of links and no line with the name; the first card follows the title (c, d). Rule 4 names `:313-328`.
36. `web/src/pages/BoardReports.test.tsx:414` to `:417`: while it loads the page has no link and no line of links (c).
37. `web/src/pages/BoardReports.test.tsx:441` to `:443`: with no draft the one line stands right under the title, and no heading of level 2 is shown (d).
38. `web/src/pages/BoardReports.test.tsx:457`: for no such association the sentence stands right under the heading (c).
39. `web/src/pages/BoardReports.test.tsx:1208` to `:1210`: the test of text with markup holds that the page shows no name; its other claims stay, and the name's is U1-7's (d).
40. `web/src/pages/BoardReports.test.tsx:1233` to `:1234`: the card of the test of the packets' line. `:1274`, `:1281`: a state's words lose the name. `:1309` to `:1313`, `:1316`, and one line added after `:1318`: the line holds **Drafted reports** alone, in every state, and no name is shown (c, d).
41. `web/src/pages/BoardReports.test.tsx:1361` to `:1362`: the way back from the drafted reports is the tab **Packets**; the page has no line of links (c).
42. `web/src/pages/Documents.test.tsx:296` to `:297`: no line of links and no link while the list loads (c).
43. `web/src/pages/Documents.test.tsx:302`, two lines added after it; `:304`; `:305`, four lines added after it: once the list is read the page shows it, with no heading of level 2, no line with the name and no line of links (c, d).
44. `web/src/pages/Documents.test.tsx:398`, and one line added after `:399`: after "Try again" the list is shown, with no heading of level 2 (d).
45. `web/src/pages/Documents.test.tsx:663` to `:665`: the test of text with a tag holds that the page shows no name; its other claims stay, and the name's is U1-7's (d).
46. `web/src/pages/Documents.test.tsx:771` to `:773`: with no document, no heading of level 2 and no line of links (c, d).
47. `web/src/pages/Owners.test.tsx:815`, three lines of comment added after it; `:819`, `:822`, `:826`, `:828`, `:830`: the stub, and with it an answer for the header's reading, since the test goes on into the association (a, e).
48. `web/src/pages/Owners.test.tsx:834` and `:836` to `:837`: the app is drawn at the list with `?tab=owners` and the name is followed to the owners (b).
49. `web/src/pages/Owners.test.tsx:841`, seven lines added after it, and `:843`: the owners page has no line of links, and the side navigation leads back to the associations (c).
50. `web/src/pages/InvoiceInbox.test.tsx:714`: the test's name, and two lines of comment after it. `:718`: the stub (a). `:723` to `:728` and `:730`: the list has no line of links, and the side navigation's link is followed (c).
51. `web/src/pages/Questionnaires.test.tsx:1924`: the test's name, and two lines of comment after it. `:1927`, two lines added after it: the list's stub, beside the form's own reading of `GET /api/associations`, which stays (a). `:1933` to `:1934` and `:1936` to `:1941`: the list has no line of links, and the side navigation's link is followed (c).
52. `web/src/shell/Shell.test.tsx:287` to `:288`: the card. `:290`: the test's name. `:295`, `:305`: the list's stub and request (a). `:311`; `:314`, one line added after it; `:344`, seven lines added after it; `:348`, one line added after it: a trial balance's requests are the session's two, the header's one and the page's two, and the header shows the name (e). Rule 4 names `:278-343` of `beb450b`, which is `:287-352` here.
53. `web/src/pages/Associations.test.tsx`: every test, as rule 4 allows for the page's own file. The five tests it had are kept in what they protect, each brought to the new reading: the loading words, the words for no association, the failure with "Try again", the rows, and the 401 that leads to sign-in. "Load more" is gone with the pages of the list.

Browser:

54. `web/e2e/zz-staff.ts:39`, two lines of comment added after it; `:41`; `:43`: `associationPath` reads the address from the name's link, whatever tab it leads to (b).
55. `web/e2e/trial-balance.spec.ts:38` and `:43`: the name is followed (b). `:45`: the heading of the association's name is looked for in `main` (e).
56. `web/e2e/bills.spec.ts:125`: the name, and then the tab **Bills** (b).
57. `web/e2e/bank.spec.ts:63` and `:68`: the name, and then the tab **Bank** (b).
58. `web/e2e/statements.spec.ts:120` and `:125` to `:128`: the name, and then the tab **Statements** (b).
59. `web/e2e/board-packet.spec.ts:149` and `:154` to `:157`: the name, and then the tab **Packets** (b).
60. `web/e2e/board-packet.spec.ts:339`, with a line of comment before `:338`: a packet holds at least two links (c).
61. `web/e2e/board-packet.spec.ts:385` and `:393` to `:396`: the printed statements page has no line of links and no link (c).
62. `web/e2e/board-report.spec.ts:90` to `:92`, with a line of comment before them: the trial balance's address is read from the name's link (b).
63. `web/e2e/documents.spec.ts:58` and `:64` to `:67`: the name, and then the tab **Documents** (b).
64. `web/e2e/documents.spec.ts:188` and `:190`: back to the associations by the side navigation (c).
65. `web/e2e/portal.spec.ts:163`: the name, and then the tab **Owners** (b).
66. `web/e2e/invoice-inbox.spec.ts:66` to `:67`, with a line of comment before `:65`: the side navigation's link to the inbox (c).
67. `web/e2e/invoice-inbox.spec.ts:124`: the name, and then the tab **Bills** (b).
68. `web/e2e/lender-questionnaire.spec.ts:88` to `:89` and `:91` to `:92`: the side navigation's link (c).
69. `web/e2e/smoke.spec.ts:35`: the side navigation's link to the audit log (c).
70. `web/e2e/zz-navigation.spec.ts:100` to `:101` and `:105`: into the association by its name (b).
71. `web/e2e/zz-look.spec.ts:14`: the head comment says thirty-one screens, three of them at 390 by 844.
72. `web/e2e/zz-look.spec.ts:52`, four lines added after it: `NAMES` gains `30-associations-by-waiting`, `31-change-association`, `32-association-header-small` and `33-tab-after-click`.
73. `web/e2e/zz-look.spec.ts:100`, and one line added after each of `:103`, `:108`, `:113`, `:118`, `:124`, `:131`, `:136`, `:143` and `:150`: the wait for the header's name before each of the photographs `03` to `11` (e). Rule 4 names `:95-146` of `beb450b`.
74. `web/e2e/zz-look.spec.ts:322`, one line added after it: the wait before `23-drafted-reports` (e). Rule 4 names `:307-318` of `beb450b`.
75. `web/e2e/zz-look.spec.ts:384`, a test added after it, before the last: "photographs the association in view".

Listed by rule 4 and not changed, because what they hold still holds: `Statements.test.tsx:1036`; `BoardPackets.test.tsx:350` and `:382`; `BoardReports.test.tsx:436`; `Documents.test.tsx:392` and `:792`; `invoice-inbox.spec.ts:115-118`. The first six ask that no heading of level 2 is shown, which now holds for another reason; the last follows the inbox's own link back, which the inbox keeps.

Lines of an existing test file that are not a test's:

- An import line that gains `associationRow`: `look.test.tsx:12`, `Bank.test.tsx:7`, `Statements.test.tsx:7`, `BoardPackets.test.tsx:9`, `Owners.test.tsx:13`. The spec's table gives `helpers.tsx` that function "for the tests' stubs".
- `Shell.test.tsx:4`, `:5`, `:9` to `:10`, `:13` and `:21`: imports, a second association's id, the header's route and its two answers, and a helper that finds the header, for the changed test and the new ones.
- `zz-look.spec.ts:74`, ten lines added after it: the helper `headerShows`.
- `web/src/test/helpers.tsx:7` and `:18`, lines added after each: an import and `associationRow`. Nothing it had changed.

New tests in existing files, where the Testing Plan puts them: `Shell.test.tsx` (the header at every route, Change association at five addresses, the header's requests, a tab's click), `styles.test.ts` (the header's and the list's rules), `Documents.test.tsx` and `Owners.test.tsx` (U1-14, one each), `zz-look.spec.ts` (the four photographs).

## Comments left as they were

Rule 4's list is closed, and a range of it often begins at a test's first line. A comment or a card that stands above such a range was not changed, as the repairs piece left one (decision log `0056`, item 21). These now say, in part, what is no longer so; a comment inside the range says what the test holds now:

- `web/src/App.test.tsx:107`: "The associations page links to the audit log".
- `web/src/look.test.tsx:1-5` and `:38-40`: the head comment and the card, "says what it said before the look".
- `web/src/pages/TrialBalance.test.tsx:486-487`, `Bills.test.tsx:939-941`, `Bank.test.tsx:498-500`, `Statements.test.tsx:1051-1052`, `BoardPackets.test.tsx:937-939`, `Owners.test.tsx:813-814`: "Each row of the associations page links to" a tab's page.
- `web/src/pages/InvoiceInbox.test.tsx:712-713`, `Questionnaires.test.tsx:1922-1923`: "The associations page links to" the inbox, the questionnaires.
- `web/src/pages/BoardPackets.test.tsx:233` ("the link back, and the association's name") and `:521-522` ("its name, one line").
- `web/src/pages/BoardPacket.test.tsx:942-943` and `:968-969`: "the two links".
- `web/src/pages/BoardReports.test.tsx:303-304` (the card: "the page's heading and links, the association's name"), `:406`, `:438` and `:451-452`.
- `web/src/pages/Documents.test.tsx:279-281`: the comment and the name of the test, "shows its heading, its link and the association's name once the list is read". The name stands on `:281`, outside the lines rule 4 lists.
- `web/e2e/bank.spec.ts:70` and `web/e2e/statements.spec.ts:130` are no comments: each finds a heading of the association's name anywhere in the page, and passes unchanged. The heading it finds is now the header's, since the page's own is gone.

## Paths changed, against the spec's table

By `git diff --name-only 37eb566`:

| Path | The table's row |
|---|---|
| `server/work/api.py` | the two readings and their schemas, appended; four imports. The board and the queue are as they are |
| `server/work/items.py` | `book_months` with `BookMonths`; `_Month` is `Month`; `_books` and `tally` take the months a caller has read, and read them themselves when given none |
| `server/ledger/balances.py` | the one function `closing_cash`, its imports and the module's first lines |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types`, in a commit of their own |
| `web/src/shell/Shell.tsx`, `web/src/shell/marks.tsx` | the header's place, `TABS` exported, the click of a tab; the arrow of a sorted column |
| `web/src/pages/Associations.tsx` | part 3 |
| `web/src/pages/Bank.tsx`, `Statements.tsx`, `BoardPackets.tsx`, `BoardReports.tsx`, `BoardPacket.tsx`, `Owners.tsx`, `Documents.tsx` | the lines of part 5, an import each line left unused, and a comment where a line stays |
| `web/src/styles.css`, `web/src/styles.test.ts` | rules for the header, the list's quiet lines, its search, its headings and paper, and for what follows a title that has no line under it, with no colour; one new test |
| `web/src/test/helpers.tsx` | the one function `associationRow` |
| the existing tests rule 4 names | as listed above |
| `web/src/shell/AssociationHeader.tsx` and its test, `server/work/tests/test_associations.py`, `web/e2e/zz-association-in-view.spec.ts` | new, as the spec names them |
| `docs/progress/u1-association-in-view.md`, `docs/decision-logs/0056-u1-choices.md` | new |

No path is outside the table. Not changed: `server/tenancy/`, `server/actions/`, `db/`, every model and migration; `server/ledger/api.py`, `status.py`, `cash.py` and every command; `server/agents/`, `server/world/`, `server/conftest.py`; the `Makefile`, `scripts/`, both Compose files, both `Dockerfile`s, `docs/hosting/`; `web/src/App.tsx`; `web/src/pages/Bills.tsx`, `TrialBalance.tsx`, `Today.tsx`, `Work.tsx`, `AuditLog.tsx`, `InvoiceInbox.tsx`, `Questionnaires.tsx`, `Vendors.tsx`, `Vendor.tsx`, `statementTables.tsx`, `packetText.ts` and `board-packet-v1.sample.json`; `web/package.json`, `web/package-lock.json`, `server/pyproject.toml`, `server/uv.lock`; every spec and `CLAUDE.md`. No table, column, migration, command or write was added, and no font, image or icon file.

## The list's text, line by line

`web/src/look.test.tsx` holds the whole text of `main` at `/associations`. On `37eb566`, for its two rows:

| Line | Text |
|---|---|
| the title | Associations |
| the line of links | Audit log · Invoice inbox · Lender questionnaires |
| the headings | Name, Kind, State, Units, Ledger, People, Records |
| a row | Abbott Townhomes, townhome, TX, 84, Trial balance · Bills · Bank · Statements · Packets, Owners, Documents |
| a row | Baker Condominiums, condo, FL, 212, Trial balance · Bills · Bank · Statements · Packets, Owners, Documents |
| the button | Load more |

On this branch, for three rows, one with a closed month, one with books and none closed, one with no books:

| Line | Text | Against `37eb566` |
|---|---|---|
| the title | Associations | as it was |
| the line of links | none | gone: the side navigation has the three |
| the sentence, with `?tab=bank` only | Choose an association to open its Bank page. | new |
| the field's label | Search associations | new |
| the headings | Name, Kind, State, Units, Waiting, Closed through, Operating cash, Reserve cash | Ledger, People and Records gone; four new |
| a row | Abbott Townhomes, townhome, TX, 84, 3, February 2025, 140,000.00, 0.00 | the seven links gone; the name is the link; four cells new |
| a row | Baker Condominiums, condo, FL, 212, 0, No month closed, and two empty cells | the same |
| a row | Cedar Court, hoa, AZ, 12, 0, No books yet, and two empty cells | the same |
| the note | Operating cash and reserve cash are the balances at the end of the month the books are closed through. | new |
| the button | none | "Load more" gone: the answer holds every association |

With a search that finds nothing the text is "Associations", "Search associations" and "No association matches.", and no more. The four other texts of `look.test.tsx`, the trial balance, the bills, the invoice inbox and the owner's home, are as they were: the header stands outside `main`.

## Test counts

For comparison, the commit the branch was cut from runs 2,080 server tests, 393 screen tests in 28 files, 33 browser tests and 27 photographs. This piece adds 10 server tests, 57 screen tests in one file more, 6 browser tests and four photographs. The gate's own counts are under "The two gates".

| Layer | New | Where |
|---|---|---|
| The list's answer; one rule with the board; cash; a figure too large; the header's reading; who may read; another company; nothing written; the list's statements; the header's statements (U1-1 to U1-6) | 10 | `server/work/tests/test_associations.py` |
| The header alone: its parts, five kinds of books and units, a name with markup, waiting, two failures, 404 and 422, a later reading that fails, its key; and the sources of the header, the list and the marks (U1-7) | 17 | `web/src/shell/AssociationHeader.test.tsx` |
| The header at each of the twenty-one routes; Change association at five addresses; the header's requests; a tab's click (U1-8, U1-9, U1-13) | 28 | `web/src/shell/Shell.test.tsx` |
| The list: its three states at two addresses each, its rows, a name with markup, the search, the order, the address, the tab, and the browser's Back (U1-9 to U1-11), in place of the five tests the file had | 9 more | `web/src/pages/Associations.test.tsx` |
| The header's and the list's rules (U1-15) | 1 | `web/src/styles.test.ts` |
| A document and the owners have no line of links (U1-14) | 2 | `web/src/pages/Documents.test.tsx`, `web/src/pages/Owners.test.tsx` |
| The list, the header, a tab after a click, a small window, paper (U1-16 to U1-20) | 5 | `web/e2e/zz-association-in-view.spec.ts` |
| Four photographs more (U1-21) | 1 | `web/e2e/zz-look.spec.ts` |

Each new test states its card: what it protects, when it fails, and what its passing does not show. A pytest test states it in its docstring, a Vitest or Playwright test in a comment above it.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose in 63 places, one at a time, and each was put back. Each break is one exact replacement in one committed file, made and undone by a script run in the `tools` service that stops unless its text is found exactly once; the script that runs them stops when a break does not apply, when a break cannot be undone, and unless the working tree is as committed before a break and after it. Before the run every break's text was counted in its file, and what it puts in place was checked to be found once, so that it can be undone. After a break of the server, the 31 tests of `server/work/tests/` were run; after a break of the screens, `tsc`, Biome's linter and all of Vitest, each by itself; after a break that needs a browser, all of Vitest and the five browser files `zz-association-in-view`, `zz-look`, `zz-print`, `zz-small-window` and `zz-navigation`, on the world as the gate's scripts and browser files leave it. Biome's formatter was left out, so that no break counts as caught for how it is laid out.

62 were caught at once. One, w39, was caught by no test, and a test was added for it. The twenty-three the spec names are s01, s02, s03, s04, s05, s06, w01, w02, w03, w04, w05, w06, w07, w08, w09 and w10, w11, w12, w13, w14, w15, w16, w18 and w19.

**The server, 16.**

| # | The break | Caught by |
|---|---|---|
| s01 | `waiting` counted from the bills alone | `test_the_list_holds_every_association_once_with_how_it_stands`, `test_the_list_and_the_header_read_the_rule_the_board_reads` |
| s02 | The latest closed month taken from the earliest | four tests of `test_associations.py`, and the board's and the packet's own tests in `test_board.py` and `test_items.py` |
| s03 | Cash read for the month before the latest closed: the month's stored opening balance, which is what the month before closed with | `test_cash_is_what_the_latest_closed_month_closed_with`, on January's figures where February's are due |
| s04 | Cash summed from the journal through every posted entry | the same test, on the line that holds the figures still after a payment dated in the open March: 152,000 where 154,000 is due |
| s05 | Another company's association not refused by the header's reading: the check that it was found is dropped. The fence cannot be taken away from the app's code, so the request fails where 404 is due | `test_the_headers_reading_answers_one_association_of_the_company`, `test_another_companys_association_is_in_no_list` |
| s06 | A statement for each association: the months are read again for every row | `test_the_list_asks_no_more_with_more_associations`: 79 statements with 30 associations more, 25 with 3 |
| s07 | The header's reading counts the work as well | `test_the_headers_reading_asks_three_statements_of_the_association`: six statements name the association, its units or its months |
| s08 | The stored balances are read with a lock | seven tests of `test_associations.py`. The database refuses the app role a lock on `period_balance`, so every read of the list fails; the test's own look for a lock was not reached |
| s09 | The earliest open month taken from the latest | two tests of `test_associations.py`, and `test_a_month_is_ready_to_close_when_every_bank_account_is_reconciled` |
| s10 | A cash figure too large as a credit is sent: its sign is not dropped | `test_the_list_answers_500_for_a_cash_figure_too_large` |
| s11 | The list in the order of the ids, not by name | three tests of `test_associations.py` |
| s12 | The items of no association counted too: the list reads the invoice inbox | `test_the_list_asks_no_more_with_more_associations`, by a line added for it: see below |
| s13 | The two cash figures changed places | `test_cash_is_what_the_latest_closed_month_closed_with`, `test_the_list_answers_500_for_a_cash_figure_too_large` |
| s14 | The months read twice: `tally` is not handed the months the list read | `test_the_list_asks_no_more_with_more_associations`, by a line added for it: four statements read a month of each association where two are due |
| s15 | The header's reading counts no unit: every association has one | `test_the_list_and_the_header_read_the_rule_the_board_reads`, `test_the_headers_reading_answers_one_association_of_the_company` |
| s16 | A cash account of an association with no closed month reads 0 and not null | `test_cash_is_what_the_latest_closed_month_closed_with` |

**The screens, 38.** Under each, the tests of Vitest named failed. `tsc` refused none; Biome's linter also refused w25.

| # | The break | Caught by |
|---|---|---|
| w01 | The header drawn at `/associations` and at every other place | `Shell.test.tsx`, thirteen tests, and thirteen more in the tests of Today, Work, the agents and the vendors, which list their requests |
| w03 | The first association's name kept while the second loads | `Shell.test.tsx`, "the header asks once for an association, for another one when the address names it, and again when one is entered again" |
| w04 | A packet's id carried by Change association: everything after the association's id | `Shell.test.tsx`, six tests |
| w05 | An unknown `tab` obeyed | `Associations.test.tsx`, "with a tab in the address each name leads to that tab, and any other tab is read as none" |
| w06 | The name linked to the bills | `Associations.test.tsx`, three tests; `TrialBalance.test.tsx`; `Shell.test.tsx` |
| w07 | A search that minds the letter case | `Associations.test.tsx`, four tests |
| w08 | Rows with no closed month, and with no value in any column, sorted first | `Associations.test.tsx`, "each heading sorts by its column, first in its own direction and then the other way" |
| w09 | The order and the search added to the browser's history, not put in the address in place | `Associations.test.tsx`, "typing and sorting replace the address, and the field follows a link and the browser's Back" |
| w10 | The order not kept in the address: a press on a heading leaves the address as it was | `Associations.test.tsx`, three tests |
| w11 | The line of links left on Bank | `Bank.test.tsx`, two tests |
| w12 | The name left on Statements | `Statements.test.tsx`, four tests |
| w13 | A packet's link to **Packets** taken out | `BoardPacket.test.tsx`, six tests; `BoardPackets.test.tsx`, two |
| w14 | A month written as it is stored in the header | `AssociationHeader.test.tsx`, four tests |
| w15 | The header's answer kept when the association is entered again | `Shell.test.tsx`, the header's requests |
| w16 | `blur` on a press with the keyboard as well | `Shell.test.tsx`, "a tab pressed with a pointer gives the keyboard's place up, and one pressed with Enter keeps it" |
| w19 | A colour written in the header's rules | `styles.test.ts`, "nothing after the first block writes a colour" |
| w20 | A missing month said in an amber pill | `AssociationHeader.test.tsx`, two tests |
| w21 | A cash figure of zero left empty | `Associations.test.tsx`; `look.test.tsx` |
| w22 | Nothing waiting drawn as a link | `Associations.test.tsx`, and the four tests of the pages that hold the name as their row's one link |
| w23 | Rows with equal values change places | `Associations.test.tsx`, two tests |
| w24 | A `sort` with no `dir` is A to Z, whatever the column's first direction | `Associations.test.tsx`, "the address holds the search, the order and the tab, and each keeps the others" |
| w25 | A name set as HTML in the header | `AssociationHeader.test.tsx`, the name with markup and the header's source; Biome's linter |
| w26 | The list's sentence names the tab by its address, not by its words | `Associations.test.tsx`, two tests; `look.test.tsx`; `BoardPackets.test.tsx` |
| w27 | A failed reading of the header said as an alert | `AssociationHeader.test.tsx`, two tests |
| w28 | An answer of 422 said as a failure, not as no such association | `AssociationHeader.test.tsx`, the answer of 422 |
| w29 | The line of links left on the drafted reports | `BoardReports.test.tsx`, three tests |
| w30 | The packets' line of links holds **Associations** again | `BoardPackets.test.tsx`, seven tests; `BoardReports.test.tsx` |
| w31 | The list holds its field for a company with no association | `Associations.test.tsx`, two tests, and five more in the tests that draw the app at an empty list |
| w32 | The field does not follow the address when a link or the browser's Back changes it | `Associations.test.tsx`, the browser's Back |
| w33 | The line of links left on Owners | `Owners.test.tsx`, two tests |
| w34 | The line of links left on Documents and on a document | `Documents.test.tsx`, three tests |
| w35 | The name left on Documents | `Documents.test.tsx`, five tests |
| w36 | The name left on Packets | `BoardPackets.test.tsx`, three tests; `BoardReports.test.tsx` |
| w37 | The name left on the drafted reports | `BoardReports.test.tsx`, three tests |
| w38 | The name left on Bank | `Bank.test.tsx`, two tests |
| w39 | The header keeps an earlier answer when a later reading fails: the failure is not said | **no test**, as the tests then stood: see below. Now `AssociationHeader.test.tsx`, "a later reading that fails is said, and the earlier answer is not kept" |
| w40 | The note on cash left under the line for no association that matches | `Associations.test.tsx`, two tests; `look.test.tsx` |
| b06 | The header drawn a second time, inside `main` | `Shell.test.tsx`, seventeen tests; `look.test.tsx`, the trial balance's and the bills' texts; `Bank.test.tsx`; `Statements.test.tsx` |

**The browser, 9.**

| # | The break | Caught by |
|---|---|---|
| w02 | The header asking at every tab: the tab is part of its query's key | `zz-association-in-view.spec.ts`, the header in the world; `Shell.test.tsx`, the header's requests |
| w17 | A clicked tab keeps the keyboard's place: no `blur` at all | `zz-association-in-view.spec.ts`, the outline after a click and a key; `Shell.test.tsx`, a tab's click |
| w18 | The header printed on a packet | `zz-association-in-view.spec.ts`, paper; `styles.test.ts`, the header's rules |
| b01 | On paper the header's pill, units, months and link are printed | the same two |
| b02 | The header does not wrap | `zz-association-in-view.spec.ts`, the small window; `styles.test.ts`, the header's rules |
| b03 | One photograph not taken, the header on a telephone | `zz-look.spec.ts`, "leaves every photograph of the list in var/look". Vitest passed |
| b04 | The list's table stands in no card: it moves the page sideways | `zz-association-in-view.spec.ts`, the small window; two tests of `zz-small-window.spec.ts`; `Associations.test.tsx`, the rows |
| b05 | Change association carries no tab | `zz-association-in-view.spec.ts`, the header in the world; `zz-look.spec.ts`, twice; `AssociationHeader.test.tsx` and `Shell.test.tsx`, twenty tests |
| b07 | The search is no wider than a third of the window | `zz-association-in-view.spec.ts`, the small window. Vitest passed |

**The one that showed a gap, and what was added.** Break w39 had the header keep the name and the months of an earlier answer when a later reading failed, and every test passed: each test of a failure began with one, and each test of a second reading had it answer. `AssociationHeader.test.tsx` now has "a later reading that fails is said, and the earlier answer is not kept": after an answer the key is invalidated, the reading fails, and the header says so, with "Try again", which brings the answer back. The break was made again and that test fails, and no other. Commit `8748d3a`.

**Two that would not have been caught, found while the breaks were written and before they were run.** s12 and s14 change no answer: each only has the list ask the database more. `test_the_list_asks_no_more_with_more_associations` compares the list with itself, so neither would have shown. It now also holds that no statement names `inbound_email` and that exactly two statements read a month of each association. Commit `89a0cba`.

Not held by any test, by the look's own rule that the look is judged by eye: that a photograph of a page of an association is taken once the header shows its name, and that the header is as tall while it waits as with the name in it. Not broken on purpose, because they are held by a command and not by a test: a dependency added, and a path outside the spec's table changed. Both are shown by `git diff --name-only 37eb566`, under "Paths changed".

## The photographs

The thirty-one are in `var/look/`, which git ignores. Each of the ones this piece changes or adds was looked at, as an earlier run of the browser files wrote it and again as the gate's own run did:

- `02-associations`. The side navigation with Associations filled; the title; the field "Search associations", 360px wide; the table in its card with the eight headings, **Name** with an arrow that points up; the rows by name, each name a link in the primary colour, the kind a grey pill, and for every row in view 0 and the grey pill "No books yet". No line of links under the title and no column of links.
- `05-bank` to `11-document` and `23-drafted-reports`. Above the tabs, on each: "Taylor Homeowners Association" at 20px, the grey pill HOA, "272 units", "Closed through February 2025", "Open from March 2025", and at the right "Change association". Bank, Statements, Owners, Documents, a document and the drafted reports have no line under their title, and what follows the title stands 18px under it. `05-bank` shows 264,032.93 as "Balance in the books", the figure of the spec. `07-packets` has the one quiet link "Drafted reports", and `08-packet` the one link "Packets" above its Print button and its cover, which still holds the name the packet saved.
- `03-trial-balance` and `04-bills` have the header; what is under it is the sibling's. The trial balance names the association twice in this branch, in the header and in its own line.
- `30-associations-by-waiting`. Taylor Homeowners Association first, with 25 as a link, "February 2025", 264,032.93 and 831,682.94; **Waiting** with an arrow that points down, and underlined, since the pointer still stands on it after the press.
- `31-change-association`. Under the title "Choose an association to open its Bank page."; "boone" in the field, which holds the keyboard's place; one row, Boone Townhomes, with "No books yet"; and the note on cash under the card.
- `32-association-header-small`, at 390 by 844. The header on three lines: the name and HOA; "272 units" and "Closed through February 2025"; "Open from March 2025" and, at the right, "Change association". The tabs' row under it runs on past the window's edge.
- `33-tab-after-click`. The Statements page with its tab marked in the primary colour and no box around it.

In scratch photographs, under `var/scratch/u1/`, which git ignores: the list at 390 by 844, at its top, reached with a tab and sorted, with its table moved to its end, and with a search that finds nothing; the header at 390 by 844 on the documents, with a made-up name of 104 characters at both sizes, while it waits, when its reading fails at both sizes, for no association, and for Boone Townhomes with "No books yet"; **Change association** and a sorted heading under the keyboard's outline; the Statements page, the Bank page, a packet and the list under print media; and Statements, Owners and the drafted reports at 390 by 844. The browser that takes them has one weight of its own font, so nothing in them is bold.

One thing was put right from them: **the header is as tall while it waits and when its reading fails as with the name in it** (`min-height: 28px`). Without it the tabs and the page under them moved down by six pixels when the answer came, and by two more for the failure's button.

Looked at and left: a name of 104 characters takes three lines at 390 wide and pushes the pill and the units onto the next; under print media a page that is not a packet keeps its selects and its filters, as before this piece, with the association's name above its title.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. Proposed, against the file as it is in the joined tree, after the merge of `m4-5-1-close-desk` at `9eff4ec`. That file's row of `make check` tells of six `zz-` files, of twenty-seven photographs and of the five runs of the three agents, and does not yet tell of the close desk's three lines at the gate's end: those words are the close desk's to propose, and "For the close desk's own words" below says what the join changes in them.

- **In the paragraph that begins "The current specs are"**, after the sentence on the look of the screens: "The association in view, the header above the tabs of an association and the list of the associations, is `docs/specs/u1-the-association-in-view.md`."

- **Look rule 4**, its first sentence, as the spec words it: "The staff's pages are drawn inside the shell of `web/src/shell/Shell.tsx`, which reads a person's place from the address. The shell asks the server one thing and no other: on a page of an association the header of `web/src/shell/AssociationHeader.tsx` asks `GET /api/work/associations/{id}`, which reads, to say which association a person is in."

- **Look rule 4**, two sentences more, as the spec words them, for when the sibling is on `main` as well: "Under its title a page of an association has a link only where neither the tabs nor the side navigation has it, but for a packet's link back to **Packets**. The header names the association, and a page does not name it again in a line of its own; a packet's cover keeps the name the packet saved."

- **Look rule 4**, three sentences more, which this build's work shows are needed: "A page that closes or opens a month invalidates `associationHeaderKey(associationId)` after its command, so that the header does not stand behind the page; the close desk does, once the steps of a card were sent. A tab that was pressed with a pointer gives the keyboard's place up, by `blur()` on a click whose `detail` is above zero, so that no outline stays on it; nothing else in `Shell.tsx` moves the keyboard's place. The list of the associations takes the tabs from `TABS` of `Shell.tsx`: whoever adds a tab there gives the list its `?tab=` with it." The rule's sentence on the row of links, "nothing there scrolls an element into view or moves the keyboard's place", stays true of the row: the click of a tab is another place of the same file.

- **Look rule 7**, one sentence more: "Of the header of an association the name alone is printed, and on a board packet's page nothing of it."

- **Look rule 9**, one sentence more: "The header above the tabs has a heading of the association's name: a test that finds a heading by that name looks in `main`, or in the region named **Association in view**."

- **Work rule 1**, its second sentence: "The board, the queue, the two endpoints for runs, the list of the associations and the reading for the header of one read."

- **Work rule 2**, one sentence more: "An association's earliest open month and its latest closed month are `book_months` of `server/work/items.py`, and which account is a fund's cash is `CASH_ROLES` of `server/ledger/cash.py`."

- **Work rule 6**, its first sentence: "The board, the queue and the list of the associations ask the database a number of times that does not grow with the associations."

- **A work rule more**: "The list of the associations shows the cash a close stored, `period_balance.closing_cents` of the month the books are closed through, read by `closing_cash` of `server/ledger/balances.py`. It is never summed again from the journal, and no figure or order of the two readings comes from a time a row was written or from the day's date."

- **In the row of `make check`**, the sentence that begins "Last, six files named" becomes:

  ```
  Last, seven files named `zz-…`, which issue no command: as the admin they read the list of the fifty associations, hold the row of that association to 25 waiting, February 2025 and the two cash figures the trial balance of that month closes with, search the list and sort it, follow the header of that association through its eight tabs, which asks its one reading once, and by **Change association** to the Bank page of a second association, hold a clicked tab to no outline after a key, open the list and that association's Bank page at 390 by 844, read the header under print media on a page and on a packet, follow the eight links of the side navigation and the tabs of that association, read a packet under print media, open three screens at 390 by 844, hold the row of links there to the marked link on four places and after a link and the browser's Back, photograph thirty-one screens into `var/look/`, which git ignores, find a vendor in the list of the vendors, hold its page to figures worked out from the world's files, and open the list and that page at 390 by 844 and under print media, and read the board of every association, the work of that association and the five runs of the three agents, the invoice agent's approved one, the lender questionnaire agent's and the board report agent's each with its steps and its trail, on a wide window and at 390 by 844.
  ```

  The seventh file is `web/e2e/zz-association-in-view.spec.ts`. The photographs are `01` to `27` and `30` to `33`; `28` and `29` are the close desk's own file's.

- **In the same row**, nothing changes in what the earlier browser files do. They now enter an association by its name in the list and then by a tab, and reach the audit log, the invoice inbox and the lender questionnaires from the associations by the side navigation.

- **For the close desk's own words**, wherever its proposal for the row of `make check` tells of its browser file: the accountant opens Close of `assoc-003` by the association's name in the list and then by the tab; the header above the tabs says "No month closed" and "Open from January 2025" before the press and "Closed through January 2025" and "Open from February 2025" after it; and the list, reached by **Change association**, says January 2025 in that association's row. The photographs `28` and `29` show the header.

### Proposed text for the look spec and for the close desk's spec

Neither file is this build's to change.

- **`docs/specs/d1-look-of-the-screens.md`** holds every amendment `u1` lists but the one sentence that was to be added at the merge if part 4 was built. It was built. After "- Every link, button, field and select shows where the keyboard is, with an outline in `--primary`." add: " A tab that was pressed with a pointer gives the keyboard's place up, so no outline stays on it; a tab reached with the keyboard keeps its outline."
- **The same file**, "Photographs of the look": the close desk's own file still writes `28` and `29`; both now show the header of an association above the tabs, and neither shows a line of links or the association's name under the title.
- **`docs/specs/m4-5-1-close-desk.md:158`** says of the page: "Page links: "Associations · Trial balance · Bank". The association's name." Since the join the page has neither: after that sentence add " Since `u1` the page has no line of links and names no association: the tabs and the side navigation have the three links, and the header of an association, above the tabs, has the name and reads again once the steps of a card were sent."

## Where the code differed from the spec's "Current State"

Nothing that changes what is built.

- The spec's lines are of `beb450b`; the repairs' merge moved `Shell.tsx`, `Shell.test.tsx`, `styles.css`, `styles.test.ts` and `zz-look.spec.ts`, as the spec says. Rule 4's `Shell.test.tsx:278-343` is `:287-352` on `37eb566`, and its `zz-look.spec.ts:95-146` and `:307-318` are four lines further down.
- The look spec as amended tells of eight tabs and eleven routes, with **Close** among them: that is the close desk's, which is not on this branch. `TABS` holds seven, and this piece exports the seven.
- Rule 4 names `Bank.test.tsx:196-198`, `:551-558`, `BoardPackets.test.tsx:234-248` and `BoardReports.test.tsx:313-328`; the statements they hold begin or end a line outside those figures. Each change is of the statement the range names.
- `BoardPackets.test.tsx:350` and `:382`, `BoardReports.test.tsx:436`, `Statements.test.tsx:1036` and `Documents.test.tsx:392` and `:792` are in rule 4's list and needed no change.
- The spec says that by its rules "the outline appears on the clicked tab once a key is pressed". It appears for Shift, a letter and an arrow, and not for Meta, Control or Alt alone.
- The spec's estimate was 10 server tests, about 28 new Vitest tests and one new browser file of five tests. There are 10, 57 and 5, with one new test of photographs: `test.each` makes one test of the header for each of the twenty-one routes, and five of **Change association**.

## Deviations

- **The search field holds its own text** and the address follows it, where the spec says the address holds the text as it is typed. It does, at every keystroke; but the field is not drawn from the address, since the router commits a change of the address in a transition (decision log `0056`, item 14). Every criterion of U1-11 holds.
- **When an association is entered again within five minutes the header shows the last answer while it asks again** (item 9). The spec says it keeps no answer as fresh, which holds, and that it asks again, which it does; it does not say what is shown meanwhile.
- **A comment or a card outside the lines rule 4 lists was left as it was**, though it may say what is no longer so (item 21). They are listed under "Comments left as they were".
- **The formatter was run with `--write` in the `web` service** on this piece's files (item 24), in place of formatting by hand with the file tools.
- **One block was added to `server/work/api.py` by a shell's redirection on the host**, the two endpoints as first written, before the brief's rule that edits are made with the file tools was read again. Every later edit was made with them, and that block was changed with them since.
- **A password of the development database was printed once**: `grep` on a failed pytest run's log matched a line of psycopg's traceback that holds the connection's text. It is the value `.env.example`, which is tracked, gives for `HA_DB_APP_PASSWORD`; that `.env` has the same was seen from that line alone. No other part of `.env`, no environment and no output of `docker compose config` was read or printed. Two counts of lines of `.env` were printed, each 1: the Compose project's name, and the API key's line with nothing after it.
- **The world and the test database were built outside the gate**: the six check scripts and every browser file twice, to have the world to run the browser files against and to photograph; `scripts/test_db.sh` three times.
- **Temporary files under `web/e2e/` were written and removed, never committed**: `zz-association-scratch.spec.ts`, which read a tab's outline after each of seven keys, and `zz-scratch-u1.spec.ts`, which timed the readings and took the scratch photographs. Each signed in as the admin, which writes a session; the second answered the header's reading itself in some of its photographs. Neither issued a command.
- **The harness named another checkout as the working directory** throughout, `/Users/vraghavan/homeagent`, and during the join `/Users/vraghavan/homeagent-g1`, with a note to run every command there. Every command was run in this worktree, by its full path, as the brief and the join's instruction say. Nothing was read or run in another checkout.
- **During the join the merge commit's message was written a second time** (`git commit --amend`, on a commit made a moment before and shared with nobody): git had left its list of the conflicted files after the trailer, and every commit's message is to end with the trailer.
- **During the join the world was built once more outside the gate**, for the dry run of the close desk's browser file.
- **Commands run on the host**: git, docker, make and a shell, and `grep`, `sed`, `awk`, `cut`, `sort`, `wc`, `head`, `tail`, `cat`, `ls`, `cp`, `rm`, `mkdir`, `chmod` and `date`, to read files and command output and to move the scratch tests in and out of `web/e2e/`. Every Python and Node command ran in a Compose service, the script that applies a break among them.
- **Scratch files** are in `var/scratch/` of this worktree, which git ignores: logs, the scripts of the breaks and their results, and the scratch photographs.
- **The trailer of the commits** is the brief's and the ledger spec's, `Co-Authored-By: Claude <noreply@anthropic.com>`. The harness suggested a trailer that names a model; the brief was followed. No git configuration was changed.

## Not verified

- **The gates on the commit that records them.** Both gates ran on the commit named under "The two gates". The commit after it changes this file alone and was not gated.
- **`make check-years`.** Not run. The piece changes no command, no oracle and nothing of the replay; `_books` and `tally` answer what they answered, by the existing tests of `server/work/tests/`, which pass unchanged.
- **The hosted demo.** Nothing was pushed, and the host was not touched. What the list and the header show there is what the code shows for the demo's data; nobody has looked at a hosted copy.
- **The sibling piece.** Its spec was read; its branch was not, and the join was not tried. "For whoever merges second" says what this build knows of it.
- **A page that closes or opens a month.** No page on this branch does. `associationHeaderKey` is held by a test that invalidates it itself.
- **Another browser than Chromium.** In particular a browser that limits how often a page may replace its address: the list replaces it at every keystroke of a search.
- **A screen reader.** The region, the headings and `aria-sort` are held by role and attribute, not heard.
- **The keyboard, by hand.** The tests give the keyboard's place to a tab, to **Change association** and to a heading; the order in which Tab goes through the header, the tabs and the page was not walked.
- **Widths between 390 and 1440** other than those two.
- **More than fifty associations.** One read was timed on the full world, on a busy laptop.
- **A name the server orders otherwise than the browser would.** Name is sorted by the server's order, so nothing was compared.
- **The other photographs of the gate's run** than `02` to `11`, `23` and `30` to `33`.
- **What was read in part.** Read whole: the brief, `CLAUDE.md`, the spec, decision log `0055`, the sibling's spec, the look spec, `docs/specs/m2-2-work-in-view.md`, the repairs' spec and its progress file, `docs/specs/m0-foundations.md`; `Shell.tsx`, `marks.tsx`, `App.tsx`, `Associations.tsx` with its test, `Shell.test.tsx`, `look.test.tsx`, `styles.test.ts`, `App.test.tsx`, `helpers.tsx`, the API client; `server/work/api.py`, `items.py`, its tests' `conftest.py`, `support.py`, `test_access.py` and `test_board.py`, `server/ledger/balances.py`, `status.py`, `cash.py`, `server/tenancy/api.py`, `server/conftest.py`, `server/actions/tests/world.py`, `server/ledger/tests/books.py`, `payments.py` and `closing.py`; the browser files `zz-staff.ts`, `zz-look`, `zz-navigation`, `zz-small-window`, `zz-print`, `smoke` and `trial-balance`. Read in part: `docs/specs/m1-ledger.md` (its rules); `web/src/styles.css` (its first 820 lines, the packets' rules, and from the work's pages to its end); `server/ledger/api.py` (to the end of the trial balance, and the figure too large); `server/ledger/models.py` (the account and the stored balance); the seven pages of part 5 and their tests, and the other tests rule 4 names, each around the lines it names; the other browser files, around the lines rule 4 names; `server/ledger/tests/banking.py`, `documents.py` and `test_api.py`, `server/work/tests/test_one_rule.py` and `test_items.py`. Not read: the other pages and their tests, `Today.tsx`, `Work.tsx`, the agents' code, and the other tests of the server. None of those is changed, and every test of them passes.

## For whoever merges second of `u1` and `u2`

The spec's "Where this piece meets the others" lists the files. What this build adds to it:

- **The trial balance's own line with the name** goes, on a screen and on paper, with its text in `look.test.tsx`. `web/e2e/trial-balance.spec.ts:45` then looks for the heading in the header: `page.getByRole("region", { name: "Association in view" })`.
- **What follows a title.** `styles.css` has one rule for a page of an association that has no line under its title, `.tabs ~ main h1 + …`, which names the filters, an error, the owners' address, the documents' search and a drafted report. The sibling's two pages lose their lines: whatever then stands first under their titles is added to that rule, or stands against the title.
- **`zz-look.spec.ts`**: the head comment's count, `NAMES` with `34` to `37` after `33`, and `headerShows(page, name)` before the sibling's photographs of its two pages.
- **`Vendor.test.tsx:787-792`** lists the header's request third, after the session's two; the sibling adds the summary's.
- **`Bills.test.tsx:942-964`**: this piece draws the list with `?tab=bills` and holds the name's link; the sibling brings the second half to its new requests.
- **`web/openapi.json` and `web/src/api/schema.d.ts`**: `make types` again.
- **With the close desk**: done in the join, which "The join with the close desk, the gate and tracing" records. What is left for the sibling is every bullet above.

## For the founder to decide

1. **The text for `CLAUDE.md`** above, and the sentence of amendment 4 to the look spec about a tab, which is due since part 4 was built.
2. **What the header shows when an association is entered again** (decision log `0056`, item 9): the last answer while it asks again, as built, or "Loading the association…" at every entry.
3. **The comments left as they were**, listed above. Each is a line or two; rule 4 did not list them.
4. **The header's look**: no card, the name at 20px, one row that wraps (item 10), and 28px tall in every state.
5. **A heading under the pointer is underlined** (item 18), which `30-associations-by-waiting` shows on **Waiting**, since the pointer still stands there. Another ink would be a pair the look's test does not hold.
6. **The search replaces the address at every keystroke**, as the spec asks. A browser that limits how often a page may do that was not tried.
7. **`bank.spec.ts:70` and `statements.spec.ts:130`** find the header's heading now, and pass. They could be pointed at the header by name.
8. **The hosted demo** changes with the push of `main`: the list and the header are as on the laptop, and Boone Townhomes shows December 2025 and its cash.

## The join with the close desk, the gate and tracing

On the word of the founder's session, after the first hand-back: `git merge --no-ff m4-5-1-close-desk`, at `9eff4ec`, in this worktree alone. That branch holds `main` at `6f999e6`, with the gate that runs the server's tests side by side (`g1`) and the tracing (`t1`), and the close desk (`m4-5-1`). A merge, not a rebase; nothing pushed. The merge commit is `c74ad82`.

**Conflicts, two.** The other six files changed on both sides merged by themselves: `Shell.tsx`, `Shell.test.tsx`, `pills.test.tsx`, `styles.css` and the two generated files.

- `web/e2e/zz-navigation.spec.ts:101-107`: one comment. This side said "by its name on its row: the seven tabs", the other "by its row: the eight tabs". It now says "by its name on its row: the eight tabs".
- `web/src/styles.test.ts:633-781`: each side added a test at the end of the file. Both are kept whole, this piece's first, then the close desk's.

**`make types` after the merge** changed neither generated file: `git status` showed neither.

**What the join changed after the merge, and why.** Commit `6991e76`:

- `web/src/pages/CloseDesk.tsx`: the page's `p.page-links` is gone, since its three links, **Associations**, **Trial balance** and **Bank**, are the side navigation's and the tabs'; its `h2.association-name` is gone, since the header above the tabs names the association; and once the steps of a card were sent, the page invalidates `associationHeaderKey(associationId)`, by a second callback of the card, `onApproved`, beside `onRefresh`. No word of a step, no figure, no button and no rule of who may approve is changed. A rejection closes no month and marks nothing.
- `web/src/styles.css:2429`: `.tabs ~ main h1 + .close-month` joins the rule that sets what follows a title 18px under it.
- `web/e2e-close/close-desk.spec.ts` and `web/src/pages/CloseDesk.test.tsx`: as listed below.

Commit `a1e5769`: `web/src/pages/Associations.test.tsx` and `web/e2e/zz-association-in-view.spec.ts` count the eighth tab, as listed below. The browser file of this piece reads the header on the Close page of `assoc-001` and presses nothing there; it holds none of the words `web/src/closeDeskFiles.test.ts` forbids under `web/e2e/`.

Needed no change: `Shell.tsx` (the header's place, `TABS` exported with **Close**, the click of a tab, each as merged); `Shell.test.tsx` (`ROUTES` has 22 rows and its own test holds that number; this piece's test of the header runs once for each row, the close desk's among them, and holds **Change association** there to `?tab=close`); `Associations.tsx`, which takes its tabs from `TABS`; `zz-look.spec.ts`, whose head comment and `NAMES` hold thirty-one, `01` to `27` and `30` to `33`, with `28` and `29` the close desk's own file's; `pills.test.tsx`, `look.test.tsx`, `styles.test.ts` and `zz-small-window.spec.ts`, which pass as merged.

**The header's facts on the close desk's association.** Held by lines in the close desk's browser file, the smaller of the two ways, and by one Vitest test: before the press the header of Gallagher Townhomes says "No month closed" and "Open from January 2025", and its row of the list says "No month closed"; after the press, and before the second photograph, the header says "Closed through January 2025" and "Open from February 2025"; and at the end the list, reached by **Change association** from the trial balance, says "January 2025" in that row.

**The gate's rules for the server's tests.** `server/work/tests/test_associations.py` holds ten tests, each rolled back (`@pytest.mark.django_db`, none with `transaction=True`), starts no thread, and has no marker `serial`. `server/homeagent/tests/test_gate.py` passes on the joined tree. No test of this piece is skipped.

**Edits to existing tests made in the join.** None weakened, skipped or deleted. Lines of the close desk's files are those of `9eff4ec`; lines of this piece's files those of `3516877`.

1. `web/src/pages/CloseDesk.test.tsx:317`: the card's first line says that the page has no line of links and no name of the association.
2. `web/src/pages/CloseDesk.test.tsx:327-341`: in place of the line of links with its three addresses and the heading of level 2 with the name, the page has no `.page-links`, no `.association-name`, no link, no heading of level 2 and no name in its text.
3. `web/src/pages/CloseDesk.test.tsx:343-345`: the month's section is the title's next element.
4. `web/src/pages/CloseDesk.test.tsx:500`, `:508-512`: while it loads the one line stands right under the title, and the page has no link and no line of links.
5. `web/src/pages/CloseDesk.test.tsx:556-558`: with no open month, no heading of level 2, no name and no line of links.
6. `web/src/pages/CloseDesk.test.tsx:716-720`: the test of text with markup holds that the page shows no name; its other claims stay, and the name's is the header's own test's.
7. `web/src/pages/CloseDesk.test.tsx:12`, one import line; after `:1029`, one new test: "after Approve and close the header of the association is read again".
8. `web/e2e-close/close-desk.spec.ts:167-168`, `:178`: the association is entered by its name in the list; the row says "No month closed" first.
9. `web/e2e-close/close-desk.spec.ts:190`, and fourteen lines after `:193`: the heading of the association's name is looked for in the header, which says "No month closed" and "Open from January 2025"; `main` has no line of links and no heading of the name.
10. `web/e2e-close/close-desk.spec.ts`, four lines after `:284`: after the press the header says "Closed through January 2025" and "Open from February 2025", before the second photograph.
11. `web/e2e-close/close-desk.spec.ts`, six lines after `:322`: by **Change association** the list says "January 2025" in the association's row.
12. `web/src/pages/Associations.test.tsx:704`, and one line after `:719`: the list leads to the Close page with `?tab=close`; the comment says eight tabs.
13. `web/e2e/zz-association-in-view.spec.ts:23`, one line after `:27`, `:227`, `:249`: `TABS` holds **Close** after **Bank**, and the comments say eight.

**A dry run before the gate**, on the joined tree with the changes above: the six check scripts, the browser files, `scripts/check_close_desk.sh`, the close desk's browser file and `scripts/check_close_desk_closed.sh`, each exit 0; 39 browser tests passed and then the close desk's 1. Before it: `tsc` clean, Biome "Checked 104 files", Vitest 486 passed in 31 files, ruff, the formatter and mypy clean on 462 files, and the 31 tests of `server/work/tests/` with the 5 of `test_gate.py` passed, one after another. The photographs `28` and `29` of that run were looked at: on each the header stands above the eight tabs with **Close** marked, the title has the month 18px under it and no line between, and `29` says "Closed through January 2025" and "Open from February 2025".

## The two gates, before the join

Run on 2026-11-28 on commit `cf41545`, which holds everything but this section, with the working tree as committed and `ANTHROPIC_API_KEY` exported empty, one command after the other by a script that stops at the first that fails. The laptop was busy with other builds throughout: its load average was between 9 and 12 while the server's tests ran.

| Command | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 3 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 47 |
| `make up` | 0 | 22 |
| `make check` | 0 | 3,309 |
| `make check-prod` | 0 | 218 |

`make check`, 55 minutes, of which the server's tests took 48:

- the two generated files are as committed; ruff "All checks passed!"; "437 files already formatted"; mypy "no issues found in 437 source files";
- pytest: **2,090 passed** in 2,877 seconds, where the commit the branch was cut from runs 2,080;
- Biome: "Checked 99 files", no fixes applied; `tsc --noEmit` clean;
- Vitest: **450 passed, in 29 files**, where that commit runs 393 in 28;
- the six check scripts each ended well; the third run of the replay executed no command, 1,507 of 1,507 replayed;
- Playwright: **39 passed**, one worker, in 43 seconds, where that commit runs 33;
- **31 photographs** in `var/look/`, `01` to `27` and `30` to `33`, each written by this run, where that commit writes 27. `33-tab-after-click.png` is byte for byte `06-statements.png`: the Statements page after a click on its tab and a press of Shift is drawn as the page reached by its address.
- the working tree was as committed after it.

`make check-prod`: exit 0 in 218 seconds. The demo loaded in its 55 steps, the database held what the script says it must, the probe answered, and `web/e2e/smoke.spec.ts` passed in Chromium, 1 of 1. The working tree was as committed after it, and no container of the project `homeagent-u1-prod` was left.

No timing check failed, so none was run a second time. The photographs `02` to `11`, `23` and `30` to `33` of this run were looked at once more; they are as "The photographs" says.

The commit after `cf41545` changes this file alone. `make down` was run last.

## The two gates, after the join

Run on 2026-11-28 on commit `484cf7f`, the joined tree with everything but this section, with the working tree as committed and `ANTHROPIC_API_KEY` exported empty, one command after the other by a script that stops at the first that fails. The server's tests ran in 4 workers, the gate's own number; another project's gate ran on the laptop at the same time. No container was killed, and no Docker setting was changed.

| Command | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 3 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 51 |
| `make up` | 0 | 22 |
| `make check` | 0 | 1,463 |
| `make check-prod` | 0 | 220 |
| `make down` | 0 | 3 |

`make check`, 24 minutes:

- the two generated files are as committed; ruff "All checks passed!"; "462 files already formatted"; mypy "no issues found in 462 source files";
- `server tests: 2206 collected, 2177 passed side by side, 29 passed one after another`: the side-by-side run "2177 passed in 923.76s", the marked ones "29 passed, 2177 deselected in 46.25s". The close desk's branch has 2,196, and this piece adds its 10. None failed side by side, none was skipped, and none was run a second time;
- Biome: "Checked 104 files", no fixes applied; `tsc --noEmit` clean;
- Vitest: **486 passed, in 31 files**: the close desk's 427 in 30, this piece's 57 with its one file, one more row of `ROUTES` for this piece's test of the header at every route, and the join's one new test;
- the six check scripts, and after the browser files `scripts/check_close_desk.sh` and `scripts/check_close_desk_closed.sh`, each ended well;
- Playwright: **39 passed** in the first run, one worker, in 42 seconds, and then **1 passed**, the close desk's own file, in 3 seconds;
- **33 photographs** in `var/look/`, `01` to `33`, each written by this run: 31 by `zz-look.spec.ts` and `28` and `29` by the close desk's file. `29` of this run was looked at: the header says "Closed through January 2025" and "Open from February 2025" above the eight tabs, with **Close** marked.
- the working tree was as committed after it.

`make check-prod`: exit 0 in 220 seconds. The demo loaded in its 59 steps, the database held what the script says it must, eleven proposals waiting among it, and `web/e2e/smoke.spec.ts` passed in Chromium, 1 of 1. The working tree was as committed after it, and no container of the project `homeagent-u1-prod` was left.

The commit after `484cf7f` changes this file alone.

Not verified in the join: the gates on that last commit; `make check-years`; the join with the sibling, `u2`; the close desk's page by hand, at 390 by 844 and on paper, beyond what its own tests and the two photographs show; a rejection from the desk in a browser, which marks nothing for the header by the code and is held by no test; and the photographs of this run other than `29`: `28` and `29` were looked at as the dry run wrote them, and the others as the gate before the join did.

## Merged

Merged into `main` on 2026-11-29 as the merge of `5444167`, by the founder's session, on the user's word that each waiting piece is merged as it passes the founder's session's checks. `5444167` holds the close desk, on top of which this piece was joined; the merge differs from it in two files of record alone, `CLAUDE.md` and the close desk's progress file, which `main` gained when the close desk was merged.

**The founder's session's own checks, on `5444167`:**

- Fifteen breaks, one at a time, each restored, all caught. Eight on the server, through `work/tests`: the cash a close stored with its sign turned; what waits counted by kinds and not by items; the list not in the order of names; "closed through" and "open from" changed places; a figure too large sent; the header read with no session; the earliest closed month for the latest; the reserve column holding operating cash. Seven on the pages: the search minding capitals; a column sorting the wrong way; "Closed through" naming the open month; "No books yet" for books with no closed month; the reserve cell showing operating cash; **Change association** forgetting the tab; a close leaving the header behind.
- The gate from a clean state, with `ANTHROPIC_API_KEY` exported empty and another piece's gate beside it: `make check` exit 0 in 1,646 seconds. `server tests: 2206 collected, 2177 passed side by side, 29 passed one after another`; 486 Vitest in 31 files; 39 Playwright and then 1 for the close desk; the tree unchanged after it.
- `make check-prod`: exit 0 in 216 seconds on the branch, and again on `main` after the merge.
- The edits to existing tests were read. Where an assertion left, the thing it held left with it by this spec: a row's cell of links, a page's line of links, a page's own line with the association's name. Each such test now enters an association by its name and a tab and holds that the page has no such line. A packet is held to two links where it was held to three, as the spec says. Nothing is skipped.
- The photographs `30` to `33` were looked at: the list sorted by what waits, the list searched, the header on a small window, and a tab after a press. They read well.

**Recorded with this merge:** `CLAUDE.md` takes the proposed text but for two sentences of look rule 4 that are true only once the sibling piece is on `main` as well, which go in at that merge; the look spec takes the sentence on a tab pressed with a pointer; the close desk's spec says that its page has no line of links and no name line since this piece.

**What stays open:** a rejection from the close desk marks nothing for the header, which no test holds; the trial balance keeps its own name line until the sibling piece takes it out.
