# Screens piece 3: one shared set of words, progress

Spec: `docs/specs/u3-one-set-of-words.md`. Branch: `u3-one-set-of-words`, cut from `main` at `6fcc785`. Built by one agent in its own worktree, `homeagent-u3`, with its own two Compose projects, `homeagent-u3` and `homeagent-u3-prod`. No other checkout was read, no website was opened, and nothing calls a model: `ANTHROPIC_API_KEY` is empty in `.env` and was exported empty in every shell. Choices the spec left open are in `docs/decision-logs/0059-u3-choices.md`.

This file is kept up to date as the work goes, so that the work can be picked up from it.

## Where it stands

**The piece is built, with one stop, and both gates pass from a clean state.** On `301d82c`, `make check` ended with exit 0 in 1,450 seconds and `make check-prod` with exit 0 in 259: `server tests: 2223 collected, 2194 passed side by side, 29 passed one after another`, 567 screen tests in 36 files, 48 browser tests and the close desk's one, and 41 photographs. Every criterion from U3-1 to U3-26 is shown by the test it names, U3-16 with the exception of "The stop". The 66 deliberate breaks were each made and each caught when first made. Nothing is merged into `main` and nothing is pushed: that is the founder's. The working tree is clean and the stack is down.

**The one stop** is a line of the sibling's Bank page that cuts a stored time, which U3-16 forbids in every page and this piece may not change. The test leaves the sibling's two files out, as U3-9 does, and whoever owns the spec decides. See "The stop".

## The stop: U3-16 cannot hold for one line of the sibling's Bank page

**One criterion is met with an exception the spec does not give it, and the line it needs is not this piece's to change.** U3-16 says that no file under `web/src/pages/` that is not a test holds `.slice(0, 10)` or `.slice(11, 19)`. On `main`, and so on this branch, `web/src/pages/Bank.tsx:73` reads:

```
        on {reconciliation.reconciled_at.slice(0, 10)}
```

It cuts the day of a reconciliation from a time. `Bank.tsx` is the sibling piece's (`docs/specs/u6-money-pages.md`), and this piece changes nothing of it: the spec says so under "Where this piece meets the others", and the brief's rule 11 says so again. The spec's table of the places that print what is stored leaves the sibling's three files out, and U3-9 names `Bank.tsx` and `Statements.tsx` as its exceptions; U3-16 names none.

- **What was not done.** `Bank.tsx` was not changed.
- **What was done in its place.** The test of U3-16, in `web/src/times.test.tsx`, does not read `Bank.tsx` and `Statements.tsx`, by the same list of two that U3-9 has, and says so in a comment. It also leaves out `packetText.ts`, which stands under `web/src/pages/` and holds `utcDay`, the one cut the spec keeps; the test holds that function's body to what it was.
- **What it needs.** One of two, by whoever owns the spec: the two files named as exceptions of U3-16 until the pieces are joined, as they are of U3-9; or the sibling's page taking that day with `utcDay`, which its own spec may already ask. When the two pieces are joined, `Bank.tsx` and `Statements.tsx` come out of the list in `times.test.tsx`, beside the two things "Where this piece meets the others" already gives the second of the two to merge.
- **What does not depend on it.** Everything else. The rest of U3-16 holds: one file builds a calendar object, and no page this piece owns cuts a time.

## Steps

- 2026-11-29: Read the brief, `CLAUDE.md` whole, the spec twice, the look spec, and the progress file of the Bills and Trial balance piece. What was read of the code is under "What was read".
- 2026-11-29: The three tables: `web/src/commands.ts` with its test (`2d99bfd`), `web/src/states.ts` (`62df4a5`), and `web/src/times.tsx` with its test, the one line of `web/vite.config.ts` and `zoneForThisTest` (`dca28b7`). The config's line moves the zone of this Vitest: the first run of `times.test.tsx` showed it, and a test holds it. So there was no stop there, and nothing went to `setup.ts`.
- 2026-11-29: The pages and their tests: the Audit log and the Agents page, with the style sheet's rules and `phrases.typecheck.ts` (`7d1c802`); Today and Work (`b63d38d`); Bills, a vendor's page and Vendors (`cc4c44d`); the four agents' pages (`1d99d8f`); the packets, the owners, the documents, and the classes of the trial balance, the list and the header (`734db52`); the tab's name (`465cd9c`); `look.test.tsx` and `pills.test.tsx` (`86771d3`). From `86771d3` on, Biome, `tsc` and every Vitest test pass.
- 2026-11-29: The tests of the tables and of the words: `states.test.ts` (`d005e9d`), `styles.test.ts` (`617d679`), `words.test.tsx` (`d11a16a`), and each choice of **Status** on three pages (`85aa645`).
- 2026-11-29: The browser files: the edits to twelve (`ef4e9f3`), `zz-work.spec.ts` (`51f4fa2`), the photographs (`8b8e34c`) and the new file `zz-words.spec.ts` (`4409b84`). The hosting procedure's three lines (`24079ca`).
- 2026-11-29: A first run of `make check`, not from a clean state, to meet the browser files in the world. While it ran, the deliberate breaks were made in a copy of the tree: see "Deliberate breaks".
- 2026-11-29: The first run of `make check` ended with exit 0. The photographs were looked at, four comments and one title of tests were brought to the new words (`b7d7cac`), and this file and decision log `0059` were written (`301d82c`).
- 2026-11-29: The two gates from a clean state on `301d82c`: `make check` exit 0, `make check-prod` exit 0. Then the two breaks of the types, in the worktree; two of the new photographs were looked at again; this file was brought up to date, and the stack was left down.

### What was read

Read whole before the first change: `CLAUDE.md`, the spec, `docs/specs/d1-look-of-the-screens.md`, `docs/progress/u2-bills-trial-balance.md`; of the screens `pages/Today.tsx`, `Work.tsx`, `AuditLog.tsx`, `AgentRuns.tsx`, `Vendor.tsx`, `AuditLog.test.tsx`, `dates.ts`, `money.ts`, `packetText.ts`, `test/helpers.tsx`, `test/setup.ts`, `vite.config.ts`, `closeDeskFiles.test.ts` and `e2e/zz-staff.ts`. Read in the parts this piece touches, found by search: every other page this piece changes, `shell/Shell.tsx`, `shell/AssociationHeader.tsx`, `App.tsx`, `styles.css` (the first block, the pills, the steps, the rules that outrank others), `styles.test.ts`, `pills.test.tsx`, `look.test.tsx`, each page's own test at the lines rule 4 names and around them, `AgentRuns.test.tsx` and `e2e/zz-work.spec.ts` nearly whole, `e2e/zz-look.spec.ts` at its head, its last two tests and its helpers, `e2e/zz-portal-mock.ts`, and the generated `api/schema.d.ts` for the types of every answer `words.test.tsx` writes. Of the server, read and not changed: the two functions named `_audit` and their four calls, in `server/accounts/bootstrap.py` and `server/portal/logins.py`, and one function of `server/world/generator.py`, for the form of an invoice number.

Not read whole: the test files of the pages, `Bills.tsx`, `Questionnaires.tsx`, `CloseDesk.tsx`, `BoardReports.tsx`, `Owners.tsx`, `Documents.tsx`, `styles.css` and the browser files other than the three named. They were searched for every word, class and date this piece changes.

## Where the code differed from the spec's Current State

The spec's "Current State" was read at `d0a9767`; the branch was cut from `6fcc785`, which differs from it in three files of record under `docs/` and in nothing else. Every line number of rule 4 was found where the spec gives it. What differs:

1. **`web/src/pages/Bank.tsx:73` cuts a stored time.** The table of days and times as stored leaves the sibling's files out, so the spec does not list it, and U3-16 reads as if no page held such a cut but the four this piece changes. See "The stop".
2. **`packetText.ts` stands under `web/src/pages/`.** U3-16 forbids `.slice(0, 10)` in every file of that folder and, in the same sentence, keeps `utcDay` of that file as it was, which is that cut. The test leaves the file out and holds the function's body.
3. **Vitest counts a row of `test.each` as a test.** The spec estimates "about 32 new Vitest tests in five new files". The build has 53 by Vitest's count, in four new test files and eight existing ones, since `words.test.tsx` draws nineteen pages as nineteen rows and `times.test.tsx` four zones as four. The fifth new file, `phrases.typecheck.ts`, is never run and holds no test.
4. **The questionnaires' form asks nothing until it is opened.** Drawn with a questionnaire open, the page asks for the list, the questionnaire and its association's options, and not for the associations: `words.test.tsx` answers those three.
5. **Nothing else was found.** The 44 command paths, the four names written outside the action layer, the four files that create an audit entry, the seven outcomes, the eleven pairs of a run's kind and state, the 22 routes and the 35 names of the photographs were as the spec says.

## Edits to existing tests

Every change to an existing test, by the lines of `main` at `d0a9767`, which are the lines of `6fcc785`. The reasons are the spec's: **(a)** a command is written as its phrase; **(b)** a state has its one name and its one colour; **(c)** a day or a month is in words; **(d)** a time is in the reader's zone; **(e)** a count has its noun; **(f)** one of the repairs of part 5; **(g)** a page's table of states is gone, and the test imports the table of `states.ts`. No test was weakened, skipped or deleted, and no validator, timeout, threshold, snapshot or suppression was touched.

The lines were read from `git diff -U0 6fcc785`, file by file. A line the formatter moved because the line beside it grew or shrank is listed with it.

Screens, Vitest:

1. `web/src/pages/AuditLog.test.tsx`: `:42`, `:44-45`, `:49`, `:51-52` (a, b, d: the two rows the tests compare: a time in the run's zone, the phrase above the name, the outcome in words); `:94`, `:132`, `:178`, `:184`, `:214`, `:219` (a: a row is found by its cell "Added a vendor create_vendor" or "Add a unit create_unit"); `:135`, `:151`, `:186` (f: "Action"); `:143-149` (b: the seven choices of Outcome in words); `:152` (a: 49 choices); `:154-155` (a: the choices after "All" are the 48 phrases in order, held against a list written out).
2. `web/src/pages/AgentRuns.test.tsx`: `:12-23` (g: the three pages' tables give way to `EMAIL`, `QUESTIONNAIRE`, `REPORT` and `pillClass` of `states.ts`); `:764-766`, `:768-770`, `:772-774` (g: the same, where they are used); `:188`, `:718` (f: "Status"); `:194`, `:200`, `:724` (d: a time to the minute); `:289`, `:302`, `:304`, `:307-308`, `:310-312`, `:314-316`, `:318-320`, `:322-323` and `:371`, `:373-376` (a, b, c, d, f: the text of an approved run and the rows of its trail); `:340` (c); `:412-414`, `:419-420`, `:656`, `:660`, `:663`, `:1051-1053`, `:1057-1058` (b: "To decide", and `pill amber` where the pill was blue); `:437-441`, `:963`, `:1213-1216` (b, c: "Rejected", `step rejected` and `step-sign rejected`, and the day in words); `:688`, `:1287`, `:1328` (c); `:913-914`, `:921`, `:924-925`, `:927`, `:930-931`, `:933-935`, `:937-939`, `:941-942`, `:953-954`, `:982-983`, `:986`, `:989-990`, `:993-994`, `:996-998`, `:1000-1001`, `:1005-1006` (a, b, c, d, f: the text of a questionnaire's run and of a report's run, their boxes and their trails); `:1043`, `:1081`, `:1124`, `:1157`, `:1183`, `:1210`, `:1237`, `:1291` (c: a month); `:1091`, `:1097`, `:1134`, `:1161`, `:1188` (c: a day); `:1296`, `:1327` (f: "Action", and "was added").
3. `web/src/pages/Today.test.tsx`: `:100-102`, `:130-132`, `:151-152`, `:159`, `:220-222`, `:228-230`, `:281`, `:292` (c, e).
4. `web/src/pages/Work.test.tsx`: `:255`, `:264`, `:641`, `:650`, `:659`, `:676`, `:680` (a); `:257`, `:266`, `:280`, `:289`, `:303`, `:317`, `:326`, `:340-341`, `:349-350`, `:362`, `:364`, `:376`, `:378`, `:450`, `:506`, `:652`, `:661`, `:678`, `:682` (c); `:279` (f: "Needs a person: " before the reason). `:561` is not changed, and passes: the reason stands in an element of its own.
5. `web/src/pages/InvoiceInbox.test.tsx`: `:291-293` (b, c); `:301`, `:312`, `:366` (b); `:365`, `:371` (c).
6. `web/src/pages/Questionnaires.test.tsx`: `:491-493`, `:722`, `:838` (f: "Add questionnaire"; `:492-493` are the same statement, which the formatter laid out anew); `:540`, `:1227`, `:1472`, `:1709`, `:1750` (c); `:627-628`, `:911`, `:913`, `:1706` (b, c); `:638`, `:648`, `:1858`, `:1872` (b); `:941`, `:1063`, `:1386`, `:1882` (b: "Source replaced"); `:915`, `:1546`, `:1605-1606`, `:1630`, `:1712` (c: at `:1630` the month is chosen by its day in words, and the values at `:1605-1606` are as they were).
7. `web/src/pages/BoardReports.test.tsx`: `:466`, `:496`, `:535`, `:773`, `:1032`, `:1061`, `:1113`, `:1343` (b: at `:1032` the test holds that "To decide" is absent, where it held that "Waiting" was); `:323`, `:1355`, `:1358`, `:1359` (f: at `:323` and `:1358` the test holds that no link "Board packets" stands in `main`, where it held that no link "Packets" did).
8. `web/src/pages/BoardPackets.test.tsx`: `:268`, `:272`, `:276` (c); `:855`, `:916`, `:922`, `:980` (f).
9. `web/src/pages/BoardPacket.test.tsx`: `:150`, `:961`, `:1072` (f), and no other line.
10. `web/src/pages/CloseDesk.test.tsx`: `:449-450`, `:760`, `:768` (c); `:462`, `:467-473`, `:479`, `:849`, `:873-875`, `:1228`, `:1237`, `:1272` (b).
11. `web/src/pages/Owners.test.tsx`: `:197`, `:282`, `:289`, `:607`, `:660` (c). `web/src/pages/Documents.test.tsx`: `:438`, `:484`, `:503` (c).
12. `web/src/pages/Vendors.test.tsx`: `:128` (f), and no other line; `:216-223` pass unchanged. `web/src/pages/Vendor.test.tsx`: `:337-338`, `:354-355`, `:374-375`, `:384-385` (e, f); `:456` (f); `:476-478`, `:495`, `:506`, `:513`, `:517`, `:524-525` (c); `:501`, `:512`, `:538`, `:545`, `:575`, `:588` (b).
13. `web/src/pages/Bills.test.tsx`: `:442-444`, `:610`, `:621`, `:667-669`, `:682`, `:708`, `:888`, `:1420`, `:1432`, `:1441`, `:1492`, `:1507`, `:2228` (b).
14. `web/src/pages/Associations.test.tsx`: `:388`, `:722` (f). `web/src/shell/Shell.test.tsx`: `:75`, `:94`, `:99`, `:105`, `:295`, `:297`, `:790` (f).
15. `web/src/look.test.tsx`: `:505`, `:517-519`, `:540`, `:561`, `:744`, `:759`, `:792` (b); `:752`, `:756`, `:760`, `:764`, `:768`, `:790`, `:804`, `:828` (c).
16. `web/src/pills.test.tsx`: `:116-119`, `:183`, `:192` (b: a bill); `:244` (b: an email); `:484` (c); `:545` (b: "Done"); `:802`, `:808`, `:815`, `:819`, `:823` (b: a card's pill is found in its head and a step's in its row).
17. `web/src/styles.test.ts`: `:332` (the comment counts five pills); the list at `:589-596` gains `.pill.red` after `:593`.

Browser:

18. `web/e2e/bills.spec.ts`: `:178`, `:199-201`, `:219`, `:230` (b: `:200` is the line; the formatter put its statement on one).
19. `web/e2e/invoice-inbox.spec.ts`: `:82`, `:88`, `:103`, `:114`, `:148` (b: at `:114` the test holds that no email reads "To decide" once the proposal is approved).
20. `web/e2e/lender-questionnaire.spec.ts`: `:104`, `:112`, `:125`, `:196` (b); `:124`, `:132`, `:172`, `:191` (c: at `:172` the day after "Finalized" has the form of a day in words); `:246` (f).
21. `web/e2e/board-report.spec.ts`: `:130` (b); `:109`, `:205` (f); `:218` (c: the form of a day in words).
22. `web/e2e/board-packet.spec.ts`: `:158`, `:282`, `:296`, `:312` (f). `web/e2e/portal.spec.ts`: `:266` (c). `web/e2e/smoke.spec.ts`: `:42` (f).
23. `web/e2e/zz-navigation.spec.ts`: `:23`, `:168`, `:179` (f). `web/e2e/zz-association-in-view.spec.ts`: `:32` (f).
24. `web/e2e/zz-bills-trial-balance.spec.ts`: `:142`, `:232`, `:244`, `:255` (b).
25. `web/e2e/zz-vendors.spec.ts`: `:143`, `:149` (e); `:145`, `:148` (f).
26. `web/e2e-close/close-desk.spec.ts`: `:216`, `:269` (b).
27. `web/e2e/zz-work.spec.ts`: `:80`, `:85-87` (e); `:82`, `:127`, `:174`, `:227`, `:229`, `:356`, `:366`, `:409`, `:424`, `:454`, `:463` (c); `:134`, `:137` (c: the days are read back from their words by `storedDay`, and are still held to their order and to January or February 2025); `:244`, `:385`, `:443` (d: each order is held by the `datetime` values, read by `moments`, and each list of them is held to the number of its rows); `:239-242`, `:264`, `:439-441`, `:484-486` (a, b); `:408` (f); `:419`, `:461` (b: "Rejected").
28. `web/e2e/zz-look.spec.ts`: `:496` (b: the two bills ticked are found by "To pay"); the head comment at `:14-20` (thirty-nine screens, six of them at 390 by 844, `38` to `41`, and the zone); four names more in `NAMES`, after `:65`; the zone beside the viewport, `:71`; and the new test before the last, after `:558`.

**What follows the lines the rule names**, each allowed by its sentence on comments, imports and helpers, and each listed here so that nothing is left to be found:

- Comments and titles brought to the new words: `AuditLog.test.tsx` after `:40` (a comment over the two rows), `:65-66` and `:123`; `AgentRuns.test.tsx:760` and `:903`; `pills.test.tsx` after `:799`; `zz-work.spec.ts:45`.
- Helpers: `AuditLog.test.tsx` after `:55`, the list `ACTIONS` of the 48 phrases with the name each sends; `pills.test.tsx` after `:799`, `pillsIn`, which finds the pills of a place that read a text; `zz-vendors.spec.ts` after `:42`, `billsText`; `zz-work.spec.ts` after `:43`, `MONTHS`, `storedDay` and `moments`.
- Imports, each for a new test in the file and none for an existing one: `AuditLog.test.tsx:5` and `AgentRuns.test.tsx:10` gain `zoneForThisTest`; `styles.test.ts` after `:6` imports `RUN_STEP` and `Colour` from `states.ts`.
- **Three small things beside the named lines of `pills.test.tsx`, in the one test of the close desk's pills.** At `:809-811` `pill.className`, `pill.tagName` and `pill.children` are read as `pill?.…`, since the pill is now the first the head holds and no longer what `getByText` found; a line after `:808` holds that the head has no second pill of that text; and a line after `:825` holds that "To decide" stands three times on the page, once for the card and once for each of two steps. They add to what the test holds and take nothing from it. Rule 4 names `:808` and `:819-820`, and not these.

New tests in existing files, each at the end of its file and changing no line above it but the imports named: three in `AuditLog.test.tsx`, four in `AgentRuns.test.tsx`, two in `Work.test.tsx`, and one each in `Today.test.tsx`, `Bills.test.tsx`, `InvoiceInbox.test.tsx`, `Questionnaires.test.tsx` and `styles.test.ts`; and one in `zz-look.spec.ts`.

## Paths changed, against the spec's table

Every path changed is one the table "Shared files this piece may change" names, a new file the spec names, or a test rule 4 names. No path was changed that the table does not cover. `git diff 6fcc785 --stat` names nothing under `server/`, `db/` or `scripts/`, neither generated file, no file of `web/src/api/`, and none of `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock`.

| Path | The table's row |
|---|---|
| `web/src/pages/Today.tsx` | the words of the three pills and of a square; the month in words; the pills' classes from the table |
| `web/src/pages/Work.tsx` | a proposal's phrase; days and months in words; the frame of a reason; the reconciliation's words from `states.ts`, and no longer from `Bank.tsx` |
| `web/src/pages/AuditLog.tsx` | the column and the filter **Action**; the outcomes' words and classes; the time |
| `web/src/pages/AgentRuns.tsx` | a run's state from `states.ts`; **Status**; the trail's **Action** and outcomes; the steps' words, classes and the fourth sign; the record of tasks, `TASKS`; days, months and times |
| `web/src/pages/InvoiceInbox.tsx`, `Questionnaires.tsx`, `BoardReports.tsx`, `CloseDesk.tsx` | states from `states.ts`, and the five exports gone; days in words; on the questionnaires "Add questionnaire" and "Source replaced" |
| `web/src/pages/Bills.tsx`, `Vendor.tsx`, `Vendors.tsx` | a bill's states; "Unpaid"; the two notes of a vendor's figures; days and a month in words on a vendor's page. A vendor's **Status** keeps its words and its heading |
| `web/src/pages/BoardPackets.tsx`, `Owners.tsx`, `Documents.tsx` | a day in words; on the last two, a state's class from `states.ts` |
| `web/src/pages/BoardPacket.tsx` | the words of its one link, and nothing else |
| `web/src/pages/TrialBalance.tsx`, `Associations.tsx`, `web/src/shell/AssociationHeader.tsx` | a state's words and class from `states.ts`. No word changes |
| `web/src/shell/Shell.tsx` | the label of one tab |
| `web/src/styles.css`, `web/src/styles.test.ts` | `.pill.red`, `.command-name`, and the rules of a step's sign and result, with no colour written and no value added |
| `web/vite.config.ts` | the one line in its `test` block |
| `web/src/test/helpers.tsx` | `zoneForThisTest`, and the name `onTestFinished` in its import from Vitest |
| `docs/hosting/railway.md` | the words of `:179`, `:180` and `:183` |
| the existing tests of "Edits to existing tests" | as rule 4 says |
| `docs/progress/u3-one-set-of-words.md`, `docs/decision-logs/0059-u3-choices.md` | the build's own |
| New: `web/src/commands.ts`, `commands.test.ts`, `phrases.typecheck.ts`, `states.ts`, `states.test.ts`, `times.tsx`, `times.test.tsx`, `words.test.tsx`, `web/e2e/zz-words.spec.ts` | named as new |

Not changed, as the spec asks: `web/src/dates.ts` and `web/src/dates.test.ts`, which pass; `web/src/money.ts`, `idempotency.ts`, `App.tsx`, `web/src/test/setup.ts`, both Playwright configs; `Bank.tsx`, `Statements.tsx`, `statementTables.tsx`, `packetText.ts`, `SignIn.tsx` and the sample packet; everything under `web/src/portal/`; the nine test files and the nine browser files the spec lists as not changed; every spec; `docs/design/look.html`; `CLAUDE.md`.

## Test counts

| Layer | Before | Now | New |
|---|---|---|---|
| pytest | 2,223 | 2,223 | none: no file under `server/` is changed |
| Vitest | 514 in 32 files | 567 in 36 files | 53: 2 in `commands.test.ts`, 3 in `states.test.ts`, 13 in `times.test.tsx`, 21 in `words.test.tsx`, 3 in `AuditLog.test.tsx`, 4 in `AgentRuns.test.tsx`, 2 in `Work.test.tsx`, and 1 each in `Today.test.tsx`, `Bills.test.tsx`, `InvoiceInbox.test.tsx`, `Questionnaires.test.tsx` and `styles.test.ts` |
| Playwright | 43, and 1 for the close desk | 48, and 1 for the close desk | 4 in `zz-words.spec.ts`, 1 in `zz-look.spec.ts` |
| Photographs | 37 | 41 | `38` to `41` |

Vitest counts each row of a `test.each` as a test: 19 of the 21 of `words.test.tsx` are the nineteen pages of U3-19, and 4 of the 13 of `times.test.tsx` the four zones of U3-15. `phrases.typecheck.ts` holds six lines under `@ts-expect-error` and is checked by `tsc`, not run. Each new test states what it protects, when it fails and what its passing does not show, in a comment above it.

Where each criterion is held:

| Criterion | The test that shows it |
|---|---|
| U3-1 | `commands.test.ts`: "the table holds every command of the product, and no other" |
| U3-2 | `phrases.typecheck.ts`, under `tsc --noEmit` |
| U3-3 | `commands.test.ts`: "the phrases are the spec's, each of a form, and no two alike" |
| U3-4 | `Work.test.tsx`: "each kind that has items is a card, and each item a row of four", "a waiting draft's row leads to the page where it is decided", "a proposal reads its command's phrase, and a row's day and month are in words" |
| U3-5 | `AuditLog.test.tsx`: "renders the loaded rows and the two filters", "an entry reads its phrase by how the call ended, with its name under it and its outcome in words", "the choices of Action and of Outcome read in words and send the stored values" |
| U3-6 | `AgentRuns.test.tsx`: "an approved run shows its steps with their states, and its trail", "a trail reads each command's phrase by how its call ended, and each outcome in words" |
| U3-7 | `words.test.tsx`: "no page prints a command's name as stored, but the Audit log under its phrase" |
| U3-8 | `states.test.ts`: "the table of states is the spec's, and its colours say who must act" |
| U3-9 | `states.test.ts`: "no page writes a pill's class or a state's words, and the pages export no table of states"; `pills.test.tsx:294-436`, unchanged, for the month's words of the sibling's two pages |
| U3-10 | `pills.test.tsx`: the tests of a bill, an email, an owner's access, the kind and the close desk; `Bills.test.tsx`, `Vendor.test.tsx`, `Questionnaires.test.tsx` ("the page's states are pills, and its table stands in a card"), `BoardReports.test.tsx` ("each state of a draft is its pill"), `CloseDesk.test.tsx` ("every pill of a card and of a step"), `AgentRuns.test.tsx` ("the list shows the runs of every kind with their agents' own words and pills"); `Vendors.test.tsx:216-223`, unchanged |
| U3-11 | `Bills.test.tsx`: "filters by status and appends the next page on Load more", "uses ?status= only when it names a status", "each choice of Status reads its state's words and asks with the stored value"; the tests of the same name in `InvoiceInbox.test.tsx` and `Questionnaires.test.tsx`; `Vendor.test.tsx`: "the filter is kept in the address, and Load more asks with the cursor and the status"; `AuditLog.test.tsx`: "the choices of Action and of Outcome read in words and send the stored values" |
| U3-12 | `AgentRuns.test.tsx`: "a step that proposes reads To decide, Approved or Rejected, and any other flagged step needs a person", the three rows of "… is shown with its own state", "a questionnaire draft's run shows its box, its steps and its trail"; `phrases.typecheck.ts` for the record of tasks |
| U3-13 | `AuditLog.test.tsx`: "an entry reads its phrase by how the call ended, …"; `AgentRuns.test.tsx`: "a trail reads each command's phrase by how its call ended, …" |
| U3-14 | `styles.test.ts`: "a red pill, a step's tint by its state's colour, and a command's name on one line", "a row's acting button is a button on the surface, and a pill has no border", and, unchanged, the tests of the first block's values, of the colours after it and of the pairs |
| U3-15 | `times.test.tsx`: the four rows of "a time in … reads …, character for character", "without its seconds a time reads to the minute", "the day is the reader's, summer has its name, and midnight and noon read 12", "in each of the twelve months the day's part is what dayInWords writes for the reader's day", "a time stands in a time element with its UTC value as its title, and what is no time is left", "with the browser's language German, each text is the same" |
| U3-16 | `times.test.tsx`: "one file builds a calendar object, and no page cuts a time", with `Bank.tsx` and `Statements.tsx` left out: see "The stop". `dates.test.ts` passes, and neither it nor `dates.ts` is in the diff |
| U3-17 | `times.test.tsx`: "the tests of the screens run in the zone the config names"; `AuditLog.test.tsx`: "a time of the log is the reader's, to the second, with the UTC value as its title"; `AgentRuns.test.tsx`: "a trail's times have their seconds and the list's the minute, each with its UTC value as its title" |
| U3-18 | the ten pages' own files, at the lines of reason (c); `Questionnaires.test.tsx`: "answers written by hand are finalized for a closed month", for the choices of **Figures as of**; `AgentRuns.test.tsx`: "a report's month is in words, and a lender named 2025-02 is shown as it came" |
| U3-19 | `words.test.tsx`: the nineteen rows of "… leaves no day as stored and moves none with the reader's zone", and "the pages drawn are the ones the spec names" |
| U3-20 | `Today.test.tsx`: "each of the three counts is of its own state", "a pill counts associations and a square counts items, each with its noun"; `Vendor.test.tsx`: the four rows of "the four figures and their small text, …" |
| U3-21 | `Questionnaires.test.tsx`: "the form takes a questionnaire in for a home of any association"; `Shell.test.tsx`, `BoardPacket.test.tsx`, `Associations.test.tsx`, `BoardPackets.test.tsx`; `Vendors.test.tsx`, `Vendor.test.tsx`; `Work.test.tsx`: "a reason follows Needs a person, in an element of its own, as it was stored", and `:561`, unchanged |
| U3-22 | `look.test.tsx`: "the bills page says what it said before the look", "the invoice inbox says what it said before the look", and the other three, unchanged |
| U3-23 | `zz-words.spec.ts`: "the Audit log reads every command in words and a time in the reader's zone", "a time is the same text in German, and the reader's own in Kolkata" |
| U3-24 | `zz-words.spec.ts`: "the states, the counts and the days of the world read in the one set of words", "on a telephone the Audit log, the Agents page and Today fit the window" |
| U3-25 | `zz-look.spec.ts`: "photographs the outcomes, the proposals, the states of an email and the Audit log on a telephone", "leaves every photograph of the list in var/look" |
| U3-26 | the two gates: see "The gates" |

## The two texts of `look.test.tsx`, line by line against today's

The test compares the whole text of `main`, piece by piece. "Today's" is the text on `6fcc785`. A line that is not listed is as it was and where it was. The texts of the associations, the trial balance and the owner's home are not changed.

### Bills

| Today's | Now |
|---|---|
| Bills | as it was |
| the first figure: "Needs a person", "25,000.00", "2 bills" | "Unpaid", "25,000.00", "2 bills" |
| the other two figures: "To approve", "12,500.00", "1 bill", "To pay", "12,500.00", "1 bill" | as they were |
| Status | as it was |
| the choices: "Needs a person", "Open", "Approved", "Paid", "All" | "Unpaid", "To approve", "To pay", "Paid", "All" |
| the nine headings of the table | as they were |
| the first row's status: "Open" | "To approve" |
| the second row's status: "Approved" | "To pay" |
| the third row's status: "Paid" | as it was |
| every other word of the three rows, their days "Jan 20, 2025" among them | as they were |
| Load more | as it was |

With a confirmation open, to approve and to pay, before a day is chosen and with the balance shown, every word is as it was: the confirmation shows no status.

### Invoice inbox

| Today's | Now |
|---|---|
| Invoice inbox, Associations, Status | as they were |
| the choices: "All", "New", "Proposed", "Needs a person", "Approved", "Rejected" | "All", "New", "To decide", "Needs a person", "Approved", "Rejected" |
| Received, From, Subject, Status | as they were |
| the five rows' days: "2025-03-10", five times | "Mar 10, 2025", five times |
| the second row's status: "Proposed" | "To decide" |
| the other four rows' statuses: "New", "Needs a person", "Approved", "Rejected" | as they were |
| Load more, "Choose an email to see it here." | as they were |

With the proposed email open: "Received" then "2025-03-10" reads "Mar 10, 2025"; "Status" then "Proposed" reads "To decide"; and "Invoice date" then "2025-03-10" reads "Mar 10, 2025". With the email that needs a person open: "Received" then "2025-03-10" reads "Mar 10, 2025". Every other word of both, "Needs a person: " and its reason among them, is as it was.

The other words of part 7 of the spec are held by the pages' own tests and by `words.test.tsx`, not by `look.test.tsx`.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose in 66 places, one at a time, and each was put back. Each break is one exact replacement in one file, made by a script in the `web` service that stops unless its text stands in the file exactly once; after it `tsc --noEmit` and every Vitest test of the screens were run, all 567, and the file was put back as it was. **Every break was caught when it was first made: none had to have a test strengthened.**

**Where they were made.** The first 64 in a copy of the tree, `var/scratch/copy`, which git ignores: `web/` without its `node_modules`, which the copy reached by a link, and `server/`, the `Makefile` and `docker-compose.yml` beside it, since three tests read those. The copy was made from `24079ca`, with a clean working tree, while the first run of `make check` read the worktree itself, so that the gate met no broken file. The checks passed in the copy before the first break: `tsc` with no finding and 567 tests in 36 files. The copy, the script and its two lists were never committed, and the copy was removed afterwards. The one break made outside `web/`, number 4, changed the copy's `server/accounts/bootstrap.py` and no file the server runs. The commit after `24079ca` that touches code, `b7d7cac`, changes four comments and one title of tests and nothing a break replaces.

One break of the first list, 52, did not apply: the formatter had put its line on one. It was written again and made with four more.

The last two, 63 and 64, were made in the worktree itself, on `301d82c`, after the two gates had ended and the stack was down. They are breaks of the types, so `tsc` was run after each and, of the tests, `commands.test.ts` alone; the tree was as committed after them.

Rows 1 to 33 are the breaks the spec's Testing Plan lists, in its order; 23b and 28b are second forms of 23 and 28. The rest are the build's own. Each row names the test files that failed, with how many of their tests, and the first test that failed; where a row begins with `tsc`, the type check failed as well.

| # | The break | Caught by |
|---|---|---|
| 1 | A command left out of the table | `tsc`; `commands.test.ts` (2), `words.test.tsx` (1), `AuditLog.test.tsx` (2): "the table holds every command of the product, and no other" |
| 2 | A name in the table that no command has | `tsc`; `commands.test.ts` (2), `words.test.tsx` (1), `AuditLog.test.tsx` (2): "the table holds every command of the product, and no other" |
| 3 | `take_portal_link` left out | `tsc`; `commands.test.ts` (2), `words.test.tsx` (1), `AuditLog.test.tsx` (2): "the table holds every command of the product, and no other" |
| 4 | A third call of `_audit` in `server/accounts/bootstrap.py`, with a name the table lacks | `commands.test.ts` (1): "the table holds every command of the product, and no other" |
| 5 | A done phrase the same as its proposed phrase | `commands.test.ts` (1): "the phrases are the spec's, each of a form, and no two alike" |
| 6 | Work printing a proposal's title as it came | `words.test.tsx` (1), `Work.test.tsx` (3): "no page prints a command's name as stored, but the Audit log under its phrase" |
| 7 | The done phrase shown for a call that was refused | `commands.test.ts` (1), `words.test.tsx` (1), `AgentRuns.test.tsx` (1), `AuditLog.test.tsx` (1): "the phrases are the spec's, each of a form, and no two alike" |
| 8 | The name as stored taken off the Audit log | `words.test.tsx` (1), `AuditLog.test.tsx` (7): "no page prints a command's name as stored, but the Audit log under its phrase" |
| 9 | The filter Action sending a phrase | `AuditLog.test.tsx` (2): "changing a filter refetches with that query parameter" |
| 10 | A trail printing the name as stored | `words.test.tsx` (1), `AgentRuns.test.tsx` (4): "no page prints a command's name as stored, but the Audit log under its phrase" |
| 11 | To decide drawn blue in the inbox | `pills.test.tsx` (1), `states.test.ts` (2), `AgentRuns.test.tsx` (2): "an invoice email's status is a pill, in the list and beside it" |
| 12 | Rejected drawn red in the inbox | `pills.test.tsx` (1), `states.test.ts` (2), `AgentRuns.test.tsx` (3): "an invoice email's status is a pill, in the list and beside it" |
| 13 | `pill blue` written in `Questionnaires.tsx` again | `states.test.ts` (1): "no page writes a pill's class or a state's words, and the pages export no table of states" |
| 14 | A drafted report that waits left Waiting | `states.test.ts` (2), `AgentRuns.test.tsx` (2), `BoardReports.test.tsx` (8): "the table of states is the spec's, and its colours say who must act" |
| 15 | The choice To pay asking with status=paid | `look.test.tsx` (1), `Bills.test.tsx` (3): "the bills page says what it said before the look" |
| 16 | A rejected step read out as Needs a person | `AgentRuns.test.tsx` (4): "a rejected proposal is shown with its own state" |
| 17 | A step that waits left on the blue tint | `styles.test.ts` (1): "a red pill, a step's tint by its state's colour, and a command's name on one line" |
| 18 | Failed drawn grey | `states.test.ts` (2), `AgentRuns.test.tsx` (1), `AuditLog.test.tsx` (1): "the table of states is the spec's, and its colours say who must act" |
| 19 | A colour written in the rule of `.pill.red` | `styles.test.ts` (2): "nothing after the first block writes a colour" |
| 20 | A time written in UTC on its face | `times.test.tsx` (10), `words.test.tsx` (5), `AgentRuns.test.tsx` (6), `AuditLog.test.tsx` (4): "the tests of the screens run in the zone the config names" |
| 21 | The zone's name left off | `times.test.tsx` (10), `words.test.tsx` (5), `AgentRuns.test.tsx` (6), `AuditLog.test.tsx` (4): "the tests of the screens run in the zone the config names" |
| 22 | The space `Intl` writes before PM left in the text | `times.test.tsx` (10), `words.test.tsx` (5), `AgentRuns.test.tsx` (6), `AuditLog.test.tsx` (4): "the tests of the screens run in the zone the config names" |
| 23 | The language left to the browser: a formatter with no language named | `times.test.tsx` (1): "with the browser's language German, each text is the same" |
| 23b | The language left to the browser: a formatter with `navigator.language` | `times.test.tsx` (1): "with the browser's language German, each text is the same" |
| 24 | The title holding the reader's time | `times.test.tsx` (1), `words.test.tsx` (5), `AgentRuns.test.tsx` (1), `AuditLog.test.tsx` (1): "a time stands in a time element with its UTC value as its title, and what is no time is left" |
| 25 | The seconds dropped from the Audit log | `AuditLog.test.tsx` (4): "renders the loaded rows and the two filters" |
| 26 | A day on Work written through a Date | `times.test.tsx` (1), `words.test.tsx` (1), `Work.test.tsx` (4): "one file builds a calendar object, and no page cuts a time" |
| 27 | A month left as stored on Today | `words.test.tsx` (1), `Today.test.tsx` (2): "Today leaves no day as stored and moves none with the reader's zone" |
| 28 | A lender named "2025-02" written as a month, in the list of runs | `AgentRuns.test.tsx` (1): "a report's month is in words, and a lender named 2025-02 is shown as it came" |
| 28b | A lender named "2025-02" written as a month, in the box of its run | `AgentRuns.test.tsx` (1): "a report's month is in words, and a lender named 2025-02 is shown as it came" |
| 29 | The amber pill of Today counting items | `Today.test.tsx` (3): "under All the board shows a square for each association, and marks the asker's own" |
| 30 | "1 associations" | `Today.test.tsx` (3): "under All the board shows a square for each association, and marks the asker's own" |
| 31 | The button left "Take in" | `Questionnaires.test.tsx` (3): "test_questionnaires_page" |
| 32 | A reason given a capital letter by the page | `Work.test.tsx` (2): "each kind that has items is a card, and each item a row of four" |
| 33 | A word added to the invoice inbox | `look.test.tsx` (1), `InvoiceInbox.test.tsx` (1): "the invoice inbox says what it said before the look" |
| 34 | A reason on Work sharing its element with the frame | `Work.test.tsx` (2): "work that could not be loaded says so, and an item is shown as text" |
| 35 | The frame left off a reason on Work | `Work.test.tsx` (2): "each kind that has items is a card, and each item a row of four" |
| 36 | The sign of a rejected step drawn as a flagged one's | `AgentRuns.test.tsx` (1): "a step that proposes reads To decide, Approved or Rejected, and any other flagged step needs a person" |
| 37 | The column of Vendors left Waiting | `Vendors.test.tsx` (1): "lists the vendors in a table in a card, with their words" |
| 38 | The tab left Packets | `Shell.test.tsx` (16), `Associations.test.tsx` (1), `BoardPackets.test.tsx` (1), `BoardReports.test.tsx` (1): "/associations/01960000-0000-7000-8000-0000000000a1/trial-balance is drawn in the shell, with Associations marked in the side navigation and the tab Trial balance" |
| 39 | A packet's link back left Packets | `BoardPacket.test.tsx` (6), `BoardPackets.test.tsx` (2): "test_packet_page_sections" |
| 40 | A vendor's paid bills counted without their noun | `Vendor.test.tsx` (4): "the four figures and their small text, for several paid and waiting bills" |
| 41 | The day a packet was made taken from the reader's zone | `times.test.tsx` (1), `words.test.tsx` (1), `BoardPackets.test.tsx` (1): "one file builds a calendar object, and no page cuts a time" |
| 42 | The filter Action in the table's order, not A to Z | `AuditLog.test.tsx` (2): "renders the loaded rows and the two filters" |
| 43 | A choice of Outcome reading as stored | `words.test.tsx` (1), `AuditLog.test.tsx` (2): "no page prints a command's name as stored, but the Audit log under its phrase" |
| 44 | A time with no zone written taken as UTC | `times.test.tsx` (1): "a time stands in a time element with its UTC value as its title, and what is no time is left" |
| 45 | A command's name allowed to break over two lines | `styles.test.ts` (1): "a red pill, a step's tint by its state's colour, and a command's name on one line" |
| 46 | The list of runs showing the seconds | `AgentRuns.test.tsx` (3): "the list shows each run with its agent, subject, outcome and time" |
| 47 | "1 items waiting" in a square | `Today.test.tsx` (1): "a pill counts associations and a square counts items, each with its noun" |
| 48 | A replaced source left Replaced | `states.test.ts` (1), `Questionnaires.test.tsx` (4): "the table of states is the spec's, and its colours say who must act" |
| 49 | A bill to approve drawn blue | `pills.test.tsx` (2), `states.test.ts` (2), `Bills.test.tsx` (2), `Vendor.test.tsx` (1): "a bill's status is a pill: To approve and To pay amber, Paid green" |
| 50 | A task that proposes said not to | `AgentRuns.test.tsx` (2): "a drafted report that was not used is shown step by step" |
| 51 | A name the table lacks printed as stored | `commands.test.ts` (1), `Work.test.tsx` (1): "the phrases are the spec's, each of a form, and no two alike" |
| 52 | The title of a time taken from the reader's time | `times.test.tsx` (6), `words.test.tsx` (5), `AgentRuns.test.tsx` (1), `AuditLog.test.tsx` (1): "a time in America/Los_Angeles reads Dec 1, 2026, 9:03:11 AM PST, character for character" |
| 53 | The day an owner's link expires taken as stored | `pills.test.tsx` (1), `words.test.tsx` (1), `Owners.test.tsx` (3): "an owner's access is a pill, but for the sentence that begins Invited" |
| 54 | A document's day left as stored | `words.test.tsx` (1), `Documents.test.tsx` (2): "the documents leaves no day as stored and moves none with the reader's zone" |
| 55 | A bank line's day left as stored on the close desk | `words.test.tsx` (1), `CloseDesk.test.tsx` (1): "the close desk leaves no day as stored and moves none with the reader's zone" |
| 56 | The day a sheet was finalized left as stored | `words.test.tsx` (1), `Questionnaires.test.tsx` (4): "the questionnaires with a sheet open leaves no day as stored and moves none with the reader's zone" |
| 57 | A step of a close that waits left Proposed in blue | `pills.test.tsx` (1), `states.test.ts` (1), `CloseDesk.test.tsx` (5): "the states of the close desk are pills of the look's colours" |
| 58 | The red pill given the amber pair | `styles.test.ts` (1): "a red pill, a step's tint by its state's colour, and a command's name on one line" |
| 59 | The day of a line to record left as stored on the close desk | `words.test.tsx` (1), `CloseDesk.test.tsx` (1): "the close desk leaves no day as stored and moves none with the reader's zone" |
| 60 | An outcome of the log printed as stored | `pills.test.tsx` (1), `AuditLog.test.tsx` (4): "the kind of an association, an outcome and a replaced mark are quiet pills" |
| 61 | The Work page taking a reconciliation's words from the Bank page again | `states.test.ts` (1): "no page writes a pill's class or a state's words, and the pages export no table of states" |
| 62 | A square's month through a calendar object in the reader's zone | `times.test.tsx` (1), `words.test.tsx` (1), `Today.test.tsx` (2): "one file builds a calendar object, and no page cuts a time" |
| 63 | The table of phrases typed by any name, and no longer by the commands' names | `tsc` alone: `phrases.typecheck.ts(14)`, "Unused '@ts-expect-error' directive", and three places that read the table |
| 64 | The record of tasks typed by any name, and no longer by the schema's tasks | `tsc` alone: `phrases.typecheck.ts(38)`, "Unused '@ts-expect-error' directive", and two places of `AgentRuns.tsx` that read the record |

How each of the spec's 33 was caught by the criterion that must catch it: 1 and 2 by U3-1 in `commands.test.ts` and by U3-2, since `tsc` refuses the table; 3 and 4 by U3-1; 5 by U3-3; 6 by U3-4 in `Work.test.tsx` and U3-7 in `words.test.tsx`; 7, 8 and 9 by U3-5 in `AuditLog.test.tsx`; 10 by U3-6 in `AgentRuns.test.tsx` and U3-7; 11 and 12 by U3-8 in `states.test.ts` and U3-10 in `pills.test.tsx`; 13 by U3-9; 14 by U3-10 in `BoardReports.test.tsx`; 15 by U3-11 in `Bills.test.tsx`; 16 by U3-12; 17 by U3-14; 18 by U3-13; 19 by U3-14, in the test that nothing after the first block writes a colour; 20 by U3-15 and U3-17; 21 and 22 by U3-15; 23 by U3-15; 24 and 25 by U3-17; 26 by U3-16 and U3-19; 27 by U3-18 and U3-19; 28 by U3-18; 29 and 30 by U3-20; 31 and 32 by U3-21; 33 by U3-22.

**What the breaks did not reach.** No browser file was run after a break: U3-23, which is to catch break 23 in a browser set to German, was not seen to fail for it. Vitest caught that break in both of its forms, and the browser test passed on the unbroken tree.

## The gates

Both were run once, on `301d82c`, from a clean state, with `ANTHROPIC_API_KEY` exported empty and 4 workers, in this worktree's own Compose projects, `homeagent-u3` and `homeagent-u3-prod`. The working tree was clean before each step and after the last. The founder's session said the sibling's gates would run in their own project at the same time. This session saw the names and the memory of that project's three containers once, in a listing of every container's memory, and looked at nothing else of it. No container of this project was killed, and no Docker setting was changed: the `tools` container that ran the server's tests read 1.0 GiB of the 7.75 GiB when it was looked at. The commits after `301d82c` change this file alone.

| Step | Result |
|---|---|
| `make down` | exit 0, in 4 seconds |
| `git clean -Xdf -- server web` | exit 0, in under a second |
| `docker compose --profile tools build --no-cache` | exit 0, in 40 seconds |
| `make up` | exit 0, in 23 seconds |
| `make check` | **exit 0**, in 1,450 seconds, which is 24 minutes 10 seconds |
| `make check-prod` | **exit 0**, in 259 seconds |
| `make down` | exit 0, in 3 seconds |

What `make check` ran and counted:

- `make types`: neither `web/openapi.json` nor `web/src/api/schema.d.ts` differed from its committed copy, so U3-26's first half holds: the piece changes neither.
- ruff: `All checks passed!`, 465 files already formatted. mypy: `Success: no issues found in 465 source files`. The server's files are those of `main`.
- The server's tests: `2194 passed in 899.30s (0:14:59)` side by side, then `29 passed, 2194 deselected in 42.88s` one after another, and the count's line: **`server tests: 2223 collected, 2194 passed side by side, 29 passed one after another`**. None failed and none was skipped, so there is no finding and nothing was run again.
- Biome: `Checked 116 files in 118ms. No fixes applied.`, with no warning; 107 files on `main`. `tsc --noEmit`: no finding. Vitest: **567 passed in 36 files**; 514 in 32 on `main`.
- The six scripts held: all 12 checks after each load of the world, with 22,304 audit entries; all 55 and all 37 checks for each month of `assoc-001`, and 55 and 36 in the last pass; each pinned file is the pinned one.
- Playwright: **`48 passed (51.4s)`**: the 43 of `main`, the four of `zz-words.spec.ts` and this piece's test of photographs. Then the close desk's script, its own browser file, **`1 passed (3.0s)`**, and its last script: all 52 and all 36 checks of January 2025 of `assoc-003` held.
- **41 photographs** in `var/look/`: `01` to `27` and `30` to `41` by `zz-look.spec.ts`, `28` and `29` by the close desk's file, each written in this run.

`make check-prod`, under `homeagent-u3-prod`: all 59 steps of the demo ran in each of three loads, which gained 25,790, 28 and 0 audit entries; the checks of the two months of `assoc-001`, of December 2025 and the year end of `assoc-002` held; the probe's six lines said `probe: ok`; and the smoke test, which looks for the Audit log's column by its new name, **Action**, signed in against the production image's built screens: `1 passed (1.3s)`. No container of that project was left. After the last `make down` no container of either project ran.

**The first run of the gate**, before these, was on `24079ca`, not from a clean state: `make up` exit 0 in 22 seconds and `make check` exit 0 in 1,423 seconds, with the same counts: 2,223 server tests, 2,194 side by side and 29 one after another, 567 Vitest in 36 files, 48 browser tests and 1 for the close desk, 41 photographs. So the browser files, the new one among them, passed the first time they were run in the world, and passed again from a clean state.

## The photographs

The forty-one are in `var/look/`, which git ignores, written by the gate's own run of `web/e2e/zz-look.spec.ts` and of the close desk's file, in the zone of Los Angeles. The browser that takes them has one weight of its font, so nothing in them is bold. Looked at after the first run of the gate, on `24079ca`: the four this piece adds, and every one of a page whose words changed, twenty-four in all. After the gates from a clean state, on `301d82c`, `38` and `41` were looked at again as that run wrote them: `38` is as described below, and `41` shows that run's own times, "Nov 29, 2026, 3:17:09 AM PST". The other twenty-two were not looked at a second time: between the two runs no file of the screens changed but four comments and one title of tests.

The four new ones:

- `38-audit-log-outcomes.png`, the window at 1440 by 960. The filters **Outcome** and **Action** stand at "All". Seven rows under Time, Actor, Action, Outcome, Association. A time reads "Dec 1, 2026, 6:40:07 PM PST", on one line. Each cell of Action has the phrase in the text's own size and the name as stored under it, small and muted: "Made a board packet" over `make_board_packet`, "Record a bill" over `record_vendor_invoice`, "Finalize a lender questionnaire" on two lines over its name on one. The pills: "Done", "Proposed" and "Held: over the spend cap" quiet on grey; "Refused: turned off for agents", "Refused: not allowed", "Refused: not valid" and "Failed" in red on the pale red ground, and plainly another kind of thing than the three above them. The row of the entry that was done reads its phrase in the past, and the other six theirs as a thing asked for.
- `39-work-proposals.png`, the whole page. Seven cards. "Proposals to decide 3": "Record a bill", "Finalize a lender questionnaire", "Make a board packet", each with "Proposed by" its agent, a day such as "Mar 12, 2025" and its association as the link. "Invoice emails for a person 2": one reads "Needs a person: no association has the name on the Bill to line", with the stored words in small letters as they came, and one "Not coded yet". Then a bill to approve, a bill to pay, a bank account with "March 2025" and the amber pill "Needs reconciling again", "March 2025" under months ready to close, and "February 2025" under packets to make. No name with an underscore and no day as stored is on the page.
- `40-inbox-states.png`, the window. Five emails received "Mar 10, 2025" to "Mar 14, 2025", with the pills "New" in blue, "To decide" and "Needs a person" in amber, "Approved" in green and "Rejected" on grey. "To decide" and "Needs a person" read as the two that ask for a person, and "New" as not yet anyone's.
- `41-audit-log-small.png`, 390 by 844. The navigation is a bar across the top with **Audit log** marked. The two filters stand one under the other. The table's card shows Time and the start of Actor; the rest is to the right, inside the card, and the page itself is no wider than the window. A time stands on one line, so the first column is wide, and a row is tall, since its Action, out of view, has two lines.

The pages whose words changed:

- `04-bills.png`: the first figure is "Unpaid 39,114.86, 25 bills", beside "To approve" and "To pay". The field **Status** reads "Unpaid". The pills are "To approve" on the first row and "To pay" on the others, in amber; each stands beside its button, "Approve" or "Pay", which is outlined and reads as a button. The tab reads **Board packets**. Every row of the default view is amber, as the spec's known limits say.
- `07-packets.png`: the tab **Board packets** is marked over the title "Board packets". Under **Made** the four days read "Nov 29, 2026".
- `09-owners.png`: "Active" in green and "No login" on grey, as before. The address owners sign in at ends in the company's id. No owner was invited when it was taken, so no day shows.
- `10-documents.png` and `11-document.png`: under the document's title, "Declaration · Jan 1, 1991".
- `12-audit-log.png`: the world's log. "Activated an owner's login" over `activate_portal_login`, "Made a sign-up link for an owner" over `take_portal_link`, "Invited an owner to the portal", "Added a lender questionnaire", "Rejected a proposal", "Finalized a lender questionnaire", "Approved a proposal", "Recorded a bill"; every pill "Done"; times such as "Nov 29, 2026, 2:46:52 AM PST".
- `13-invoice-inbox.png`: three emails of "Mar 10, 2025", two "Needs a person" and one "Approved", which is open: "Received Mar 10, 2025", and in the coding "Invoice date Mar 10, 2025". The email's own body still says "Invoice date: 2025-03-10": it is the text as it came.
- `15-today.png`: "1 association with work waiting" in amber, "0 associations with nothing waiting" in green, "49 associations with no books yet" on grey. Taylor's square reads "25 items waiting" and "Closed through February 2025".
- `16-work.png`: Taylor's work. "DEMO-0001 · 1,250.00" and "Mar 10, 2025"; twenty bills to pay from "Feb 2, 2025" to "Feb 24, 2025", oldest first, and "and 4 more".
- `17-agents.png`: five runs under Agent, Subject, Status, When: "Not used", "Finalized", two "Needs a person" and "Approved"; "Taylor Homeowners Association · January 2025"; times to the minute, "Nov 29, 2026, 2:46 AM PST".
- `18-agent-run.png`: the approved run. "… · Mar 10, 2025" in the box; "DEMO-0001 · Mar 10, 2025 · 1,250.00"; "Approved by manager1@example.com on Nov 29, 2026"; the trail under When, Who, Action, Outcome: "Record a bill" and "Proposed", then "Recorded the coding of an invoice email", "Recorded a bill" and "Approved a proposal", each "Done".
- `19-questionnaires.png` and `20-questionnaire.png`: days received "Mar 12, 2025" and "Mar 10, 2025"; "New" in blue and "Finalized" in green; on the open sheet "Finalized Nov 29, 2026 by manager1@example.com" and "Figures as of Feb 28, 2025". The button "Add questionnaire" is below the window's foot in both.
- `21-vendors.png`: the last column is headed "Unpaid", beside **Status** with "Active" in green as it was.
- `22-vendor.png`: under **Paid** "1 bill"; under **Unpaid** "0 bills to approve, 1 bill to pay"; the column "Unpaid" by association; "February 2025" by month; the bills' days "Feb 10, 2025", "Feb 14, 2025", "Feb 20, 2025"; "To pay" in amber and "Paid" in green.
- `23-drafted-reports.png`: "January 2025" with "Not used" on grey; the tab **Board packets** marked.
- `24-agent-run-questionnaire.png`: "A lender's questionnaire was added"; "February 2025" for the month's figures; the step "Propose the answers" under a cross, its result "Rejected by manager1@example.com on Nov 29, 2026" in muted words on the quiet ground, between green steps: it reads as something set aside, and not as a fault or as work for a person.
- `25-agent-run-report.png`: "Taylor Homeowners Association · January 2025" in the box, "January 2025" in the first step, and the rejected step under its cross on the quiet ground; the trail "Make a board packet", "Recorded a drafted board report", "Rejected a proposal".
- `28-close-desk-waiting.png`: the card "January 2025, preparation 1" with "To decide" in amber, and seven steps each "To decide" in amber; the lines to record dated "Jan 31, 2025". Eight amber pills of one text in one card: the known limit, as the spec says.
- `29-close-desk-closed.png`: "Closed" in green and seven "Approved".

Of the other seventeen, none was looked at: this piece changes their tab's name, where they have tabs, and nothing else of theirs.

## What the second of `u3` and `u6` to merge has to join

The spec's list, "Where this piece meets the others", holds. What the build adds to it is marked.

- **`Bank.tsx` and `Statements.tsx` take a month's state and a reconciliation's words from `web/src/states.ts`**, by `MONTH`, `RECONCILIATION` and `pillClass`. The two files then leave three lists, and not one. **Added by the build:** `THE_SIBLINGS` of `web/src/states.test.ts`, which also holds that the two files still write a pill's class, so that the test fails until the list is emptied; the list `notRead` of `web/src/times.test.tsx`, see "The stop"; and the import of `RECONCILIATION_TEXT` from `Bank.tsx` in `states.test.ts`, which goes with the copy.
- **The Bank page and the Statements page join `PAGES` of `web/src/words.test.tsx`**, each with its answers, the text that says it is drawn, and the days and months it writes in words. The last test of that file holds the names of the list.
- **`web/src/dates.ts` and its test** are the sibling's to add to; this piece calls `dayInWords` and `monthInWords` and changed neither file. `times.tsx` builds the one calendar object of the screens: `web/src/times.test.tsx` fails if `dayInFull` or `daysBetween` builds one.
- **`web/src/look.test.tsx`, `web/src/pills.test.tsx`, `web/src/styles.css` with `web/src/styles.test.ts`**: each piece changes lines of its own. This piece's rules in the sheet are `.pill.red`, after `.pill.amber`; the step's sign and result, where they stood; and `.command-name`, after `.run-trail-heading`.
- **`web/e2e/zz-look.spec.ts`**: `NAMES`, the head comment and the one `test.use`, which now names the viewport and the zone. This piece has `38` to `41` and the sibling `42` to `47`; the count in the comment is then forty-five, and the close desk's own file still writes `28` and `29`.
- **`e2e-close/close-desk.spec.ts`, `board-packet.spec.ts` and `zz-association-in-view.spec.ts`**: each piece changes lines of its own.
- **`CLAUDE.md`**: the count of photographs and of the `zz-` files in the row of `make check` is each piece's own sum.

## Deviations

From the spec:

- **U3-16 is held with `Bank.tsx` and `Statements.tsx` left out.** See "The stop".
- **A little beside the named lines of existing tests**: an import in `AuditLog.test.tsx`, in `AgentRuns.test.tsx` and in `styles.test.ts`, each for a new test of that file; and three small things in the close desk's test of `pills.test.tsx`. Each is listed under "Edits to existing tests".
- **`web/src/test/helpers.tsx`** gained the function the spec allows, and the name `onTestFinished` in its existing import from Vitest. Nothing else of the file changed.
- **The inbox's and a questionnaire's sentence "Needs a person: …"** now take those three words from the table. The text is what it was, and the tests that hold it pass unchanged.
- **`states.test.ts` holds more than U3-9 asks**, and `words.test.tsx` draws each page through the app, with the shell: decision log `0059`, items 26 and 28.

From the brief:

- **The progress file is named as the spec names it**, `docs/progress/u3-one-set-of-words.md`, and not `docs/progress/u3-words.md`: the spec's closed list holds.
- **One empty Python call on the host.** An empty heredoc was piped to `python3` on the host by mistake, in the command that set the zone helper's first form. It ran no code and read nothing. Every other Python and Node command ran in a Compose service.
- **One shell command did not begin by changing into this worktree.** It made the folder `var/scratch` and wrote the runner of the deliberate breaks there, by absolute paths of this worktree. It read and ran nothing in the session's own folder, which is another checkout.
- **The deliberate breaks were made in a copy of the tree**, `var/scratch/copy`, which git ignores, while the first gate ran, so that the gate read no broken file. See "Deliberate breaks".
- **Not every commit is green by itself.** The tables were committed before the pages that use them: decision log `0059`, item 34.
- **Files were rewritten by the formatter, and some edits were made by shell commands.** `npx biome format --write` was run in the `web` service on the files this piece changed, and laid some lines out anew. The named lines of existing tests were changed with `sed`, by line number, after each line was read; the new tests of eight existing files were appended with a shell redirection; the head of `AgentRuns.tsx` was put together from two parts; and the table of breaks was put into this file with `awk`. Every other edit was made with the file tools.
- **The first run of the gate was not from a clean state.** It was run to meet the browser files in the world before the breaks and this file were done; it ended with exit 0. The gates this file reports are the two from a clean state, after it.
- **The trailer of the commits** is the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`. The harness the agent ran in proposed a trailer that names a model; the project's rule was followed.
- **The session's own directory.** The harness named another checkout as the session's working directory throughout. Nothing was read, changed or run there: but for the one command above, every command begins by changing into this worktree.
- **One listing named other projects' containers.** To see what the gate's containers held of Docker's memory, every running container's name and memory was listed once, and that listing showed the three containers of the sibling's project and three of another. Nothing was read from them and no command was run against them. The second listing was held to this project's own.
- **The merge gate was run twice, and no test was run again to get a pass.** Once on `24079ca`, not from a clean state, and once from a clean state on `301d82c`, with `make check-prod` after it. All three runs ended with exit 0.

## Not verified

- **U3-16 for the sibling's two pages.** `Bank.tsx:73` cuts a time, and the test does not read that file: see "The stop".
- **"To decide" in the world.** After `make check` no proposal waits, so no page of the world shows the state. It is held by Vitest with stubbed answers, and seen in the photographs `39` and `40`, which are drawn from answers written in the browser file, and in `28`, which the close desk's own file takes of a preparation that waits. The hosted demo, where proposals wait, was neither touched nor looked at.
- **A refused or a failed call in the world.** The red pill is held by Vitest and seen in `38`, from answers written in the browser file. The world's log holds none.
- **The browser files after a break.** No break was made in a browser's reach alone, and no browser file was run on a broken tree: see "Deliberate breaks".
- **Any browser but Chromium.** The short name of a zone is the browser's own: "PST" and "GMT+5:30" are Chromium's and this Node's. What another browser writes for the same zone was not tried.
- **Zones.** Four in Vitest and two in the browser. A zone that changes its rules within a year this piece shows, a reader whose machine changes its zone while a page is open, and a year before 1000 were not tried.
- **The `title` of a time.** That a pointer resting on a time shows the title was not tried in a browser; the attribute is held. A keyboard and a touch screen do not show it, which the spec accepts.
- **Paper.** No rule for paper was added and none changed. An answer sheet under print media was not photographed; its two lines are held as text by Vitest and by `web/e2e/lender-questionnaire.spec.ts`, which passed.
- **A screen reader.** A step's word for a screen reader and the hidden signs are held as markup; none was listened to.
- **`make check-years`** was not run: the piece changes no file of the server.
- **The seventeen photographs this piece does not change** were not looked at.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. Proposed, for the commit that records the merge, against the file as it stands on `6fcc785`. Where the sibling changes the same sentence, the count is each piece's own sum.

- **In the paragraph that begins "The current specs are"**, after the sentence on the Bills page and the Trial balance page: "One shared set of words for the staff screens is `docs/specs/u3-one-set-of-words.md`: a plain phrase for every command, one name and one colour for each state, days, months and times of day in words, and counts with their nouns."

- **Look rule 4**, for "but for a packet's link back to **Packets**": "but for a packet's link back to **Board packets**".

- **Look rule 5**, for "the classes `pill` and `blue`, `green`, `amber` or `grey`, by the table of the spec": "the classes `pill` and `blue`, `green`, `amber`, `grey` or `red`, by the table of the spec, which `web/src/states.ts` holds for the pages. The colour says who must act, and red is for a call that failed or was refused. No page writes a state's words or its class: a page asks `pillClass` for the class." And after the rule's last sentence: "A step of a run is no pill: its row is `step` and its state's name, and the style sheet gives its result the pair of that state's colour, which a test holds to the table."

- **Look rule 10** gains: "The photographs are taken in the zone of Los Angeles."

- **A new look rule, 11**: "A command is named to a person by its phrase in `web/src/commands.ts`, and by its name as stored only under that phrase in the Audit log. Whoever adds a command adds its two phrases; a test holds the table to the generated schema and to the names written outside the action layer, and fails when another file of the server comes to write an audit entry of its own."

- **A new look rule, 12**: "A time of day is written by `web/src/times.tsx`, in the reader's zone, with the UTC value in its `title`. No page cuts a stored time, and no other file of the screens builds a calendar object. The tests of the screens run in one zone, which `web/vite.config.ts` names; a test that needs another sets it for its own length with `zoneForThisTest` of `web/src/test/helpers.tsx`. A test holds an order of times by their `datetime` values, never by their text."

- **Bills page rule 8**, for "on the pages that write them so": "on every staff page but a board packet's".

- **Work rule 3**, for "its words on the Agents page taken from the agent's own page": "its words on the Agents page taken from `web/src/states.ts`, and each of its tasks said to propose or not in the record of tasks of `web/src/pages/AgentRuns.tsx`".

- **Work rule 2** needs a word only if the founder wants one: an email's status, a questionnaire's status and the outcome of a drafted report's run are still the server's to work out, in `server/agents/api.py`; what they are called on a screen is now `web/src/states.ts`.

- **In the row of `make check`**:
  - for "Last, eight files named `zz-…`, which issue no command:" read "Last, nine files named `zz-…`, which issue no command:". The ninth is `web/e2e/zz-words.spec.ts`;
  - for "photograph thirty-five screens into `var/look/`" read "photograph thirty-nine screens into `var/look/`, in the zone of Los Angeles": `01` to `27` and `30` to `41`. The close desk's own file writes `28` and `29`, so `var/look/` holds forty-one after a gate. Three of the four new ones, `38` to `40`, are drawn from answers written in the browser file itself, since the world after `make check` holds no refused call and no proposal that waits;
  - before "and read the board of every association" add "read the Audit log's commands as phrases with their names under them, choose a command in its filter in words, hold a time of the log to the moment the server stored, for a reader in Los Angeles, in German and in the zone of Kolkata, read the counts of Today with their nouns, the days of the work in words, the five runs under **Status** and a rejected step on its quiet ground, and open the Audit log, the Agents page and Today at 390 by 844,";
  - where the row says "the five runs of the three agents, the invoice agent's approved one, the lender questionnaire agent's and the board report agent's each with its steps and its trail", nothing changes.

- **The row of `make test`** needs no word from this piece: it adds no server test and changes no file under `server/`.

## Merged

Merged into `main` on 2026-11-29 as the merge of `825cb18`, by the founder's session, on the user's word that each new piece is merged as it passes the founder's session's checks. The merge differs from `825cb18` in one file of record alone, the sibling's spec, which `main` gained after this branch was cut.

**The stop of the build, settled.** U3-16 forbids a page to cut a stored time, and `web/src/pages/Bank.tsx` does, in a file that is the sibling's. The two pages of the sibling stand as exceptions in `times.test.tsx` and `states.test.ts` until the sibling joins `main`: it is the second to merge, brings its two pages under this piece's rules, and empties both lists.

**The founder's session's own checks, on `825cb18`:**

- Fifteen breaks, one at a time, each restored, each run against every test of the screens, all caught: "To decide" made blue; a bill to pay reading "Approved"; a rejected email made red; "Unpaid" reading "Waiting"; a done phrase that is the proposed one; Work printing a name as stored; a time in the browser's own language; a time with no zone named; a count of one with no noun; "1 associations"; the button reading "Take in"; a refused call reading as done; the log losing the name as stored; a phrase for a command the product has not; the tests run in another zone.
- The gate from a clean state, with `ANTHROPIC_API_KEY` exported empty and the sibling's gate beside it: `make check` exit 0 in 1,364 seconds. `server tests: 2223 collected, 2194 passed side by side, 29 passed one after another`; 567 Vitest in 36 files; 48 Playwright and then 1 for the close desk; the tree unchanged after it.
- `make check-prod`: exit 0 in 194 seconds on the branch, and again on `main` after the merge.
- No file under `server/`, `db/` or `scripts/` is changed, nor the Makefile, a package file or a generated file. Of the 39 existing test files the piece changes, none lost more assertions than it gained, and none is skipped.
- The photographs `38` and `39` were looked at: the Audit log leads with the phrase and keeps the stored name small beneath it, its refused and failed calls are red and the others grey, and a time reads "Dec 1, 2026, 6:40:07 PM PST"; Work reads "Record a bill", "Finalize a lender questionnaire" and "Make a board packet", with its days in words.

**Recorded with this merge:** `CLAUDE.md` takes the proposed text, look rules 11 and 12 among it, and the look spec takes the eight amendments of this piece's spec, which were to be made with the spec's own commit and were not.

**Seen and left for the next piece of the screens:** the Audit log, the Invoice inbox and the Lender questionnaires still show one small link, "Associations", under their title, which the side navigation has.
