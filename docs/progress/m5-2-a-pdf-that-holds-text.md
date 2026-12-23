# Progress: a PDF that holds text

Spec: `docs/specs/m5-2-a-pdf-that-holds-text.md`. Built on 2026-12-23 on the branch `m5-2-pdf-import`, from `main` at `8489a35`. It is not merged. It calls no model and spends nothing. Decision 5, a trial on real declarations, is not approved: every PDF here is made up.

## What it does

An admin or a manager presses **Choose a PDF** in **Add a document**. The server reads it in a process of its own that has locked itself in, and stores nothing. The page says how many pages were read and names each page to look at. It shows each page's text, each line that would be left out and the words that are broken. **Use this text** puts the text into the box once the person says that they looked. Each section then says on which page it begins. Each line that looks like a title, of a pasted text too, waits for an answer before the document is saved.

A hosted copy refuses every PDF unread.

## The spec's tests

| # | Where |
|---|---|
| 1, 2, 3, 14 | `server/pdfreading/tests/test_lock.py` |
| 4 | `server/pdfreading/tests/test_limits.py` |
| 5, 6 | `server/onboarding/tests/test_document_pdf.py` |
| 7, 8 | `server/pdfreading/tests/test_cases.py` |
| 9, 10 | `server/pdfreading/tests/test_report.py`; `web/src/pages/add-document/pdf.test.ts` |
| 11 | `server/pdfreading/tests/test_documents.py` |
| 12 | `server/onboarding/tests/test_titles.py`, `server/pdfreading/tests/test_documents.py` |
| 13 | `web/src/pages/add-document/ReadPdf.test.tsx`, `draft.test.ts` |
| 15 | `server/pdfreading/tests/test_promise.py` |
| The gate | `web/e2e-onboarding/onboarding.spec.ts`, `scripts/check_prod.sh` |

Rules were broken by hand to see their tests fail: the lock's list, going on without the lock, the environment, the memory, the processor time, the number of pages, protection, invisible text, a section's line as a header, a word joined on a guess, both ways for titles, the body read before a refusal, the forgery check's look at a form, and eight of the page. Three tests did not see it at first, for the memory, the processor time and a file that opens without a password. They were made sharper and do now.

## What was run before the reviews

| What | Result, 2026-12-23 |
|---|---|
| Server tests, `scripts/test_server.sh 4`, with ruff and mypy | 9,774 passed: 9,676 side by side and 98 one after another, in 1,681 seconds. The run before it stopped at 2 failures with one cause: a test of the lock file counted 94 packages, and `pypdf` makes them 95. That count is changed and nothing else |
| Web tests, with Biome and `tsc` | 2,149 passed, in 154 files |
| Onboarding's browser file, on a made-up database of its own | 2 of its 3 tests passed: by pasting, and from a PDF that Chromium printed, at 1440 and at 390 pixels. The first was not run: it needs the demo's data |
| The two new parts of `scripts/check_prod.sh`, by hand against the production image | A made-up PDF was read behind the lock as the app's own user. A PDF of 100 bytes got the 403, one of 19 MB a dropped connection, and neither left an audit entry |


## After the two reviews

An accuracy review and a security review, both of 2026-12-23, blocked this build. The security review could not get out of the lock. Both found text that was lost or changed with no word to the person. What was put right, on the branch `m5-2-fixes`:

| Finding | Now |
|---|---|
| "10", soft hyphen, "15 days" was read as "1015 days" | A soft hyphen is written "-". At a line's end nothing is proposed next to a digit |
| "ARTICLE 1" to "ARTICLE 6", or "The fine is $50 a day.", could be proposed as repeated, and the page showed only "#" | Only the same line, or one whose number goes up with the pages, and none with money, days, a date or a rule's number. Each real line is shown |
| A drawing that was cut was read as whole: 18 of 46 cuts | The page is named as one that failed |
| Up to 1 sign in 50 could be unread and nothing was said | One is enough, and it is drawn so that it can be seen |
| "10" with a raised note 1 was read as "101" | A space is put between, and the line is named |
| Notes, fields, patterns, masks and odd fonts were passed by | Their page is named |
| Six uploads held every worker for 28 seconds | One at a time; the next is told to try again. 25 seconds in all, and no database transaction meanwhile |
| "5 Business Days" on a line of its own became section 5 | It is asked about, in a pasted text too |
| The list of doubtful pages went away when it was needed; a second file took away the first reading; the result was not announced; a slow upload could not be stopped | The list stays above the box, the first reading stays until another is read, the result is focused, and there is **Stop reading** |

| What was run after it | Result |
|---|---|
| Server tests, `scripts/test_server.sh 4`, with ruff and mypy | 9,963 passed: 9,865 side by side and 98 one after another, in 1,719 seconds. The run before it stopped at one failure: the upload's own sign-in class stood in the schema as a fourth kind of session. It has the staff's name now, and the test is as it was |
| Web tests, with Biome and `tsc` | 2,156 passed, in 154 files |
| Onboarding's browser file | 2 of its 3 tests passed, by pasting and from a PDF. The first needs the demo's data and was not run. It ran before the last change, of the schema's name alone |
| 30 rules broken one at a time, on a copy | Each was seen by a test. This run also found that a limit on a header's length, added here, had broken a test that stood before. The limit is now on its numbers |

## After the second look

The accuracy review no longer blocks. The security review blocked on one point: "250", in a font of the file's own that names its letters nowhere, was read as three other signs with no word. Its page is named now. So is a page with words drawn after the rest of their line. The page's words about repeated lines are true of them, one press answers every line that waits, and a line is asked about past a page's end. Log 0095, points 22 to 27, says how, and the spec's "Known limits" what stays open.

| What was run after it | Result |
|---|---|
| Server tests, with ruff and mypy | 9,991 passed: 9,893 side by side and 98 one after another, in 1,781 seconds |
| Web tests, with Biome and `tsc` | 2,161 passed, in 154 files |
| Onboarding's browser file | The same 2 of its 3 tests passed |
| 22 rules broken one at a time, on a copy | Each was seen by a test |
| 12 made-up documents printed by Chromium, by hand | 2 are named for words drawn later, and rightly; 2 for columns or a table; 1 for raised numbers; 7 for nothing |

## After the last look

Neither review blocks. A blank that is filled right after its own line names its page now, and so do letters that are drawings with no table, and codes that are called no letter. The server gives 200 of the lines that wait and says how many there are.

| What was run after it, on `8394aad` | Result |
|---|---|
| Server tests, with ruff and mypy | 10,012 passed: 9,914 side by side and 98 one after another, in 1,827 seconds |
| Web tests, with Biome and `tsc` | 2,162 passed, in 154 files |
| Onboarding's browser file | The same 2 of its 3 tests passed |
| 13 rules broken one at a time, on a copy | Each was seen by a test |

After those runs, `6e11d04` named one more limit in the spec, and `089ae60` changed code: a blank or a box at the start of a line, filled after the line was drawn, names its page, and the page says so where too many lines wait for one press. On `089ae60` ruff, mypy, the 494 tests of `server/pdfreading/` and of the splitter passed, and all 2,164 web tests, with Biome and `tsc`. The whole server suite was not run on it: the gate runs it.

## What is not shown

- How a real PDF is read, by Word, by a county or by a scanner.
- That the lock can be set on a host, or on any x86-64 machine. It must be tried before a customer's copy; `make check-prod` asks it of the image, on the machine that runs it.
- Whether pages are named too often in real files, so that a person stops looking.
- `make check` and `make check-prod` were not run.

## Before it is merged

Nothing that a review asked for is left. One person can keep the reading of PDFs busy: that has to be settled before a customer's copy, not before a merge. The spec asks for an independent security review of `server/pdfreading/` and the upload; it was made of the build before these changes.
