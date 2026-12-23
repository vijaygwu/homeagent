# Progress: a PDF that holds text

Spec: `docs/specs/m5-2-a-pdf-that-holds-text.md`. Built on 2026-12-23 on the branch `m5-2-pdf-import`, from `main` at `8489a35`. It is not merged. It calls no model and spends nothing. Decision 5, a trial on real declarations, is not approved: every PDF here is made up.

## What it does

An admin or a manager presses **Choose a PDF** in **Add a document**. The server reads it in a process of its own that has locked itself in, and stores nothing. The page says how many pages were read and names each page to look at. It shows each page's text, the lines that repeat and the words that are broken. **Use this text** puts the text into the box once the person says that they looked. Each section then says on which page it begins. Each line that looks like a title, of a pasted text too, waits for an answer before the document is saved.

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
| The gate | `web/e2e-onboarding/onboarding.spec.ts`, `scripts/check_prod.sh` |

Rules were broken by hand to see their tests fail: the lock's list, going on without the lock, the environment, the memory, the processor time, the number of pages, protection, invisible text, a section's line as a header, a word joined on a guess, both ways for titles, the body read before a refusal, the forgery check's look at a form, and eight of the page. Three tests did not see it at first, for the memory, the processor time and a file that opens without a password. They were made sharper and do now.

## What was run

| What | Result, 2026-12-23 |
|---|---|
| Server tests, `scripts/test_server.sh 4`, with ruff and mypy | 9,774 passed: 9,676 side by side and 98 one after another, in 1,681 seconds. The run before it stopped at 2 failures with one cause: a test of the lock file counted 94 packages, and `pypdf` makes them 95. That count is changed and nothing else |
| Web tests, with Biome and `tsc` | 2,149 passed, in 154 files |
| Onboarding's browser file, on a made-up database of its own | 2 of its 3 tests passed: by pasting, and from a PDF that Chromium printed, at 1440 and at 390 pixels. The first was not run: it needs the demo's data |
| The two new parts of `scripts/check_prod.sh`, by hand against the production image | A made-up PDF was read behind the lock as the app's own user. A PDF of 100 bytes got the 403, one of 19 MB a dropped connection, and neither left an audit entry |


## What is not shown

- How a real PDF is read, by Word, by a county or by a scanner.
- That the lock can be set on a host, or on any x86-64 machine. It must be tried before a customer's copy; `make check-prod` asks it of the image, on the machine that runs it.
- What happens where several large files come at once: each holds a worker and up to 512 MB.
- `make check` and `make check-prod` were not run.

## Before it is merged

An independent security review of `server/pdfreading/` and the upload, by someone who did not build it, as the spec asks.
