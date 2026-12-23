# M5-2: a PDF that holds text

Status: built on 2026-12-23 on the branch `m5-2-pdf-import`, put right after two reviews on `m5-2-fixes`, not merged; `docs/progress/m5-2-a-pdf-that-holds-text.md` says what was run and `docs/decision-logs/0095-m5-2-choices.md` what was chosen while it was built. Written on 2026-12-22 as build 1 of `docs/plans/2026-12-22-first-import.md`, which the founder approved. The founder approved decisions 1 to 4 on 2026-12-22. Decision 5, a trial on real declarations, is **open**. The text below is as it was approved: every limit is a choice, not a measurement.

## In one page, for the founder

Today a person adds a declaration by copying its text and pasting it. After this, they choose the PDF.

1. In **Add a document** they give the kind, title and date, as today, and press **Choose a PDF**.
2. The page shows what was read: how many pages, and **every page that gave little text, none, or text that may be wrong**, each by its page number.
3. They look at those pages in the PDF, and say so once.
4. The text goes into the box where they would have pasted it. From there the form is the one we have: numbered sections, corrections, **Save the document**. Each section also says on which page it begins.

**What is refused, in plain words:** a scan, a PDF with a password or protection, a broken file, one that is too large or too long, and one that takes too long to read.

**A title left inside a section** made the ARC agent lose right answers in the trial. So each line that looks like a title is shown, and a person says what it is before saving. This holds for pasted text too.

**What is kept.** Only the text, when the person saves. The file is never stored, and its name is never even sent. As with every command, the audit log also keeps the saved text. The page says: "The PDF is not kept. Keep it: it is the record, and this is a copy of its words."

**How a harmful file is held.** The PDF is opened by a separate small program that can use a set amount of time and memory and, before it sees the file, gives up its right to open files, reach the network or start other programs. That is a strong lock and not a perfect one: it shares the machine with the product. A real customer's copy still needs the outside security check in the plan.

**What it does not do.** It reads no scans, does not put columns or tables back in order, and cannot tell that words are struck out. It cannot promise that the text is right, only point at pages where it has reason to doubt. **It is tested on made-up PDFs alone, so we will not know how well it reads a real declaration.**

**What it costs.** One new library, free for commercial use. No model is called, so nothing of the 60 dollars. No change to the database or a shared folder.

## Decisions for the founder

| # | Question | Proposed | Why, and what it costs |
|---|---|---|---|
| 1 | Which library. Approved on 2026-12-22 | `pypdf`, BSD licence, pinned to one version | See "The library". The cost: it publishes security notices often, so somebody must look before each release |
| 2 | A protected PDF. Approved on 2026-12-22 | Refuse all, also one that opens without a password but forbids changes or copying | Reading the common kind needs a second library with native code. The cost: some recorded documents are likely protected so; how many I do not know. The person can paste, or ask for an unprotected copy |
| 3 | Whether a hosted copy logs an attempt to upload. Approved on 2026-12-22 | No entry. It is refused unread | The log holds commands, and reading a PDF is none; splitting pasted text leaves no entry either. It differs from `record_document`, whose refused attempt is logged |
| 4 | Whether saving waits for each line that looks like a title, also in pasted text. Approved on 2026-12-22 | Yes, with one press for all that are left | It is the fault the trial found. The cost: more presses on a long document |
| 5 | Whether to try real, public declarations after the build. **Open** | Yes, as a separate, small trial with its own yes | Design rule 4 allows made-up data alone. Without it, no page and no README may claim how well real PDFs are read |
| 6 | Scans | Refused | Settled in the plan |
| 7 | A section with no heading | Saved as "No heading", as today | The founder made this permanent. It replaces the last sentence of decision 12 of `m5-1`, which this change corrects. `record_document` stays as it is |

## The library

Read on 2026-12-22 on the pages linked.

| | [pypdf](https://pypi.org/project/pypdf/) 7.4.2 | [pypdfium2](https://pypi.org/project/pypdfium2/) 5.16.0 | [pdfminer.six](https://pypi.org/project/pdfminer.six/) 20260107 |
|---|---|---|---|
| Licence | BSD-3-Clause | Apache-2.0 or BSD-3-Clause, plus PDFium's and its parts' own, [to be shipped with it](https://github.com/pypdfium2-team/pypdfium2) | MIT |
| Native code | None. [No required package](https://github.com/py-pdf/pypdf/blob/main/pyproject.toml) on our Python | PDFium, the C++ engine of Chrome | None itself, but it [requires `cryptography`](https://github.com/pdfminer/pdfminer.six/blob/master/pyproject.toml), which has |
| Upkeep | Six releases between 2026-11-26 and 2026-12-19 | Released 2026-12-21; one maintainer on PyPI | Last release 2026-01-07 |
| Known security history | [92 notices](https://github.com/py-pdf/pypdf/security/advisories), 91 medium and 1 low. By their titles nearly all are files that use up memory or time, and none runs code | 16 PDFium entries in the [US vulnerability database](https://nvd.nist.gov/vuln/search) since 2026-09-01. Several let a crafted file run code. Its maintainers [advise a sandbox](https://github.com/pypdfium2-team/pypdfium2) for untrusted files | [2 notices](https://github.com/pdfminer/pdfminer.six/security/advisories), both high, one of them code run by a crafted PDF |
| Text quality, [py-pdf's comparison](https://github.com/py-pdf/benchmarks) of 15 files | 97%, 3.8 s on average | 97%, 0.3 s | 90%, 7.8 s |

[PyMuPDF](https://pypi.org/project/PyMuPDF/) is out: it is AGPL or a paid licence.

**pypdf**, since what goes wrong in it is mostly the kind of harm that limits stop, and a memory fault in native code is not. It is slower, which matters little for one file at a time.

**Not verified:** the comparison is run by pypdf's own organisation, on files that are no declarations. Notice counts show how much is looked for as well as how much is wrong. I read the notices' titles, not each notice. I tried no library.

**Taken in as** `pypdf==7.4.2` in the main dependencies, with no extra, and its hash in `uv.lock`. The builder reads the notices again on the day, and takes a newer release only if a notice asks for it.

## For the builder: current state

- `POST /associations/{id}/document-sections` (`server/onboarding/api.py`) splits a text of at most 500,000 bytes and stores nothing. `split_sections` gives each section the line it begins on.
- The form is `web/src/pages/add-document/`. It holds the text and the pieces in the tab's memory alone.
- `DocumentEntryOff` in `server/homeagent/middleware.py` refuses `record_document` unread where `DOCUMENT_ENTRY` is off. `HA_HTTPS=1` refuses to start with it on.
- `DATA_UPLOAD_MAX_MEMORY_SIZE` is 2 MiB and stays. gunicorn ends a sync worker that is silent for [30 seconds](https://github.com/benoitc/gunicorn/blob/master/gunicorn/config.py), its default, which both images use.
- The development containers mount the whole repository, `.env` with every secret in it, and run as root. An empty environment alone therefore hides nothing from the reader.
- `server/onboarding/tests/test_sends_nothing.py` forbids `subprocess` in that app. The reader gets a folder of its own, and that test stays as it is.

## The upload

`POST /api/associations/{association_id}/document-pdf`. The request's body is the file's bytes, with `Content-Type: application/pdf`. It is no form, so the browser sends no file name. The page does not show the name in anything it sends, and fills no title from it.

In this order, and **the body is not touched before the sixth**:

1. Signed in, and the forgery check: 401 or 403 as elsewhere.
2. An association of this company: 404.
3. An admin or a manager: 403.
4. `DOCUMENT_ENTRY` is on: 403 `document_entry_off`. No audit entry (decision 3).
5. The content type is exactly that, or 415. A `Content-Length` is given, or 411, and is at most 20 MB, or 413 `pdf_too_large`.
6. The body is read, straight from the request and not through `request.body`, and is refused where it holds no `%PDF-` in its first 1,024 bytes: 422 `not_a_pdf`.

Ninja's forgery check would read a form's fields first, and Django would write a large form's file to disk. So the middleware sets `request.POST` empty for this address **on every copy**, as it does for `record_document` where that is off. A large file refused unread may show as a dropped connection; the page checks the size and the switch itself before it sends.

The answer:

```
PdfOut
  pages: list of
    page: int                    the place in the file, from 1
    lines: list of { text, repeated: bool }
    state: "read" | "little" | "none" | "failed" | "unreadable"
    doubts: list of "picture_text" | "columns_or_table" | "not_read_parts"
    has_picture: bool
  hyphens: list of { page, line, joined, kept, suggested: "joined" | "kept" | null }
  repaired: bool
  attachments: bool
```

## How the file is read safely

A new folder, `server/pdfreading/`: `child.py`, one file that imports the standard library and `pypdf` alone; `run.py`, which starts it; `report.py`, plain functions that make the answer from the child's lines.

**Starting it.** `[sys.executable, "-I", child.py]`, with an empty environment, `/` as its folder, a session of its own, and no open file but three: the PDF as an in-memory file (`memfd_create`), its output as a pipe, and its errors to nowhere, since an error's text could quote the document. The PDF is never written to a disk.

**What the child does, in this order:**

1. Sets its own limits: 512 MB of address space, 15 seconds of processor time, no file written, no core dump. It asks to be killed if its parent dies.
2. Imports everything it will need, the text encodings `pypdf` can ask for among them.
3. **Locks itself in.** It sets `no_new_privs` and a seccomp filter: a list of the few system calls that reading, computing and answering need. Every other call fails, among them opening any file, any network call, starting a program or a process, and looking into another process. The list is an allow-list, checks the processor's kind (x86-64 and ARM), and refuses the x32 numbers, as [the manual advises](https://man7.org/linux/man-pages/man2/seccomp.2.html).
4. Only then reads the first byte of the PDF.
5. Writes one JSON answer and ends.

The filter is about 80 lines with `ctypes` and no new package. If it cannot be set, the child stops with its own code and the upload is refused: **there is no reading without it**.

**What the parent holds**, trusting nothing of the child: 20 seconds, 2 MB of output counted as it arrives, and the answer's exact shape. Past any limit it kills the child's whole session, waits for it, and drops what came. A partial answer is never shown as a whole one.

**One PDF at a time** (added after the security review, which held every worker for 28 seconds with six uploads). A lock that does not wait, on a file of the source, lets one PDF be received and read by all who share that file: the workers of one container, and on the laptop every container that mounts the repository. Another gets 503 `pdf_reader_busy`: "Another PDF is being read. Try again in a moment. If you stopped a reading, the server can take half a minute to end it." A PDF has 20 seconds to arrive, and 25 to arrive and be read, under gunicorn's 30, so a slow upload is answered in words. No database transaction is held meanwhile.

| Limit | Value | Answer, all 422 |
|---|---|---|
| File | 20 MB | `pdf_too_large` (413) |
| Pages | 300, asked before any page is read | `pdf_too_many_pages`, with the number |
| Text | 500,000 bytes, repeated lines not counted | `pdf_too_much_text`, with the number |
| Time to read | 15 s of processor, 20 s in all, less where the file was slow to arrive | `pdf_too_slow` |
| Time to arrive | 20 s | `pdf_too_slow_to_arrive` |
| Another PDF is being read | | `pdf_reader_busy` (503) |
| Memory, a crash, an answer of the wrong shape | 512 MB | `pdf_reader_failed` |
| The lock cannot be set | | `pdf_reader_unavailable` (503) |

The log line of a failure holds the code, the seconds and the size. No text, title, error message or name.

**Why the lock and not a container.** Separate namespaces would cut the network too, but Docker's [default profile](https://github.com/moby/profiles/blob/main/seccomp/default.json) allows `unshare` only with `CAP_SYS_ADMIN`, which these containers should not get. The same profile allows `prctl`, `seccomp` and `memfd_create` to all. So this works in the present containers, by reading and not by a try. Whether a host's containers allow it is unknown. It does not matter for the demo, which refuses every file; it must be tried before a customer's copy.

**What this isolation does not give:**

- The child shares the kernel, the container and the user with the product. A fault in the kernel, or in our filter, gets past it.
- The parent reads the child's answer. Its shape is checked, but the text in it is whatever the PDF's maker wanted. It is shown as text, never as HTML, like pasted text.
- One upload holds one worker for up to 25 seconds, and 512 MB. On the laptop, with one worker, the product waits so long. Two containers that share no source each read one.
- **One signed-in admin or manager can keep the reading of PDFs busy at little cost**: a request that sends 5 bytes and then nothing holds the lock for 20 seconds, and can be sent again. It holds one worker all that time, and each upload that is refused meanwhile holds another for up to 2 seconds: eleven sent at once made another request wait 9.9 seconds. **The laptop has one worker, so everything waits there.** It needs a limit for each person, or a proxy that takes a whole upload in before it passes it on, **before a customer's copy**. Neither is built.
- A slow upload is ended by shutting the reading half of gunicorn's connection. If gunicorn is ever made to end TLS itself, that has to be looked at again.
- It is no virus scan. The file is not handed on to anyone, so none is proposed.
- It says nothing of what the text tells a model later. Text a reader of the PDF cannot see, white or hidden behind a picture, is read too. The page shows it before saving, and that is the only guard.

## What each kind of file looks like to a person

A page's **letters** are its characters that are no white space, without the repeated lines.

| Case | How it is told | What the person sees |
|---|---|---|
| **A scan** | No page has 200 letters, and at least one with fewer holds a picture | Refused, `pdf_is_a_scan`: "This PDF is a picture of its pages and holds little or no text. Scans cannot be read yet. Ask for the original file, or type the text below." |
| **No text and no picture** | No page has a letter | Refused, `pdf_has_no_text`: "No text was found in this PDF." |
| **Partly scanned** | Some pages are `little` (under 200 letters) or `none` | "Pages 4 and 40 to 52 gave no text. Page 1 gave little: 38 letters." With "holds a picture" where it does. Never "blank", since drawn letters look the same to code |
| **A page that failed** | `pypdf` raised on it, or it needs an encoding that was not loaded | "Page 7 could not be read." |
| **A scanner's own text** | Text drawn invisibly, or 200 letters on a page with a picture of a million dots or more | "Pages 1 to 60 are pictures with text added by a scanner's software. Letters and numbers can be wrong. Compare every amount and number of days." |
| **An unusual encoding** | A sign that was not read among every 50 letters, or 200 letters with none of ten common English words | "Page 12 gave letters that make no words." The text is shown as it came. A page in another language is named so too |
| **A sign that was not read** | **One is enough**: a replacement, private-use or control character, one with no width, or one that turns the direction of a line | The page is named, and the sign is drawn as `U+FFFD`, which can be seen. This is stricter than the 1 in 50 the founder approved. The security review showed why: with 1 in 50 a page that said "A fine is ��� dollars" was called read |
| **Letters that are guessed at** | A font of the file's own that names its letters nowhere, or not one that is drawn. `pypdf` takes the standard letters then, and "250" came as three other signs | As "Text that may be missing" |
| **Words drawn later** | Text drawn on a line after others were drawn, as a form's "10" or a "not"; or on its own line in or over what stands there, in a blank of it, or close before a part of it. `pypdf` gives text as it is drawn, so the words stand elsewhere. Of a page that is said to hold columns it is not said too | "Page 3 has words that were drawn after the rest of their line. They can stand below it, or at the end of the page. Look where they belong." |
| **A small raised number** | A number at another height or in another size, right behind a number, as in "10¹ days" or "7 1/2" | A space is put between the two, and the page and the line are named |
| **Text that may be missing** | A drawing that is packed and has no end; one packed by LZW, whose end cannot be told; text in a pattern, a soft mask or a letter's own drawing; a letter whose table gives nothing or a space; a step that is written wrong; anything `pypdf` logged | The page is named. A drawing that was cut, or that `pypdf` passes by whole, makes the page one that failed |
| **Columns or a table** | On at least five lines, text begins at two or more places far apart. Code cannot tell the two apart | "Page 9 seems to hold columns or a table. Its words may be in the wrong order." Nothing is moved |
| **Parts not read** | The page has a note of any kind with words or a drawing, but for an empty link; or a field that is filled in or drawn with text; or the file has attachments | "Page 3 has notes or filled-in fields that are not in this text." |
| **Protected** | The file is encrypted | Refused, `pdf_protected`: "This PDF is protected. Ask for a copy without protection, or paste its text." |
| **Broken** | It cannot be opened: refused, `pdf_broken`. It was opened after a repair, or says another number of pages than were found: `repaired` | "This file is damaged. 38 pages were found. Check that the PDF has as many." |

The columns rule rests on positions which `pypdf`'s own page says [may be wrong](https://pypdf.readthedocs.io/en/stable/user/extract-text.html) in complicated files. The marks are help and not proof, so these lines stand on **every** reading:

> 41 pages were read. Compare this number with your PDF. Words that are struck out, or hidden in the PDF, as in white or beside the page, are read like any other and are in this text. Words that are a picture or are drawn as lines are not in this text. Check a marked-up document by eye.

**No text is lost silently, but for the known limits below.** Every page is in a list with its number, its count of letters and its text, which opens in place. The pages that need a look stand first. **Use this text** waits until the person ticks "I looked at these pages in the PDF. What is missing I will type in, or it is not needed." The tick is the page's own and is not recorded.

## Making the text

Code proposes, and the person sees each change. All of it happens in the page, from the answer above.

- **Repeated lines.** A line among the first three or last three of its page is `repeated` where it is **the same text**, or the same but for **one number that goes up with the pages** at a steady distance, on at least half of the pages, rounded up, and on three or more. Headers that take turns count where they stand on every odd page, or every even one, but for the first page. A line that names an article, a section or a rule, that is the number of one ("4."), or that holds money, the word "days" or a date is not marked, whatever it repeats: **in doubt the line stays**. What code cannot tell is marked, and is shown: bare rule numbers, one to a page and in step with the pages; "Rule Five" on many pages; "within 10", "within 11", "within 12". The page shows **each real line** that would go, with **Leave it out**, ticked, and marks it "left out" in the opened page's text. Unticked, it stays. The first wording, "the same but for its digits", would have taken out "The fine is $50 a day." and "ARTICLE 1" to "ARTICLE 6"; the accuracy review showed it.
- **A word broken at a line's end.** A soft hyphen is drawn as a hyphen, and many programs write every hyphen so. At a line's end between letters it is proposed as joined, unless the document says otherwise. **Next to a digit nothing is proposed**: "10-" and "15 days" are asked about. For "assess-" and "ment", the document decides: if "assessment" stands elsewhere it is joined, and if "assess-ment" does, the hyphen stays. Both are listed, closed, and can be undone. If neither or both stand, it is left as it is and listed: "4 words are broken at a line's end", with **Join** and **Keep the hyphen**. It matters, since a quotation with "assess- ment" does not match "assessment".
- **Joined letters**, as the one sign for "fi", become two letters. A soft hyphen inside a line is written "-". A sign that shows a person nothing becomes `U+FFFD`, and its page is named. No other character is changed.
- **Line breaks stay.** Quotations are compared with white space folded, so a wrapped line harms nothing. Pages are joined by one line break, so a sentence that runs over a page stays whole.

**Use this text** puts it into the form's text box. If the box holds something, it asks first. Until the text is changed by hand, the page knows which line came from which page, and each section says "Begins on page 12". After a change it says so no more, since it could be wrong.

A contents list, numbering that begins again and a list taken for sections are handled by the splitter as today. **One question is new, for a pasted text too:** a line that could begin a section, under one that ends in a comma or a word such as "within" or "Section", is asked about: does it begin a section, or go on? A number with no full stop, as in "5 Business Days", is asked about under any line of 40 characters or more that ends no sentence and is no heading. Empty lines, and a page's number between two pages, are looked past for a comma or such a word. Until it is answered it is a section, as before. Where more lines wait for the same question the page lists each with the line above it, and one press below them says that each begins a section. Where more wait than the server takes answers for, 200, or than it lists, there is no such press, and the page says to add the document in parts.

## A line that looks like a title

`split_sections` gives each section a new list, `titles_in_text`. A line of a section's text is on it where all of these hold:

1. It has at most 120 characters and does not end a sentence.
2. Each word begins with a capital but for the small words of `splitting.py`, or it is in capitals whole.
3. The text begins with it, or the line before ended a sentence or is empty, or is itself such a line.
4. The next line begins with a capital, a number or a mark of a list, or there is none.
5. It holds no verb of `_A_VERB`, and begins with no mark of a list.

It is a hint and errs towards asking. It is not `list_edges.py`, whose rule is narrow because it lets a quotation through.

In the section's card the line is marked, and the person chooses:

| Choice | What happens |
|---|---|
| **It begins a section** | The form's own **split** opens at that line |
| **It is a title above the next section** | Offered where the line ends the section's text. It goes to the text in no section, which is shown and not saved, as an article's line is today |
| **It is part of the text** | It stays |

"3 lines look like titles and are still in the text." **Save the document** waits until each has an answer. One press, **The rest are part of the text**, answers all that are left, and stands below the last of them. A line that is joined, split or typed into a section keeps its answer only while it stands there unchanged.

## What is stored, and where

| | |
|---|---|
| The file | Nowhere. It is in memory while it is read |
| Its name | Nowhere. It is not sent |
| The text, before saving | In the tab's memory, as pasted text is. No table, no log |
| The text, once saved | In the document, and in the audit entry of `record_document`, which keeps every command's payload |
| That it came from a PDF | Nowhere. `record_document` has no place for it and is not changed |
| The audit log, for the upload | No entry, whatever its outcome |

**No shared folder changes:** nothing in `server/actions/`, `server/tenancy/`, `db/init/` or any `migrations/`. No new command, table or setting. The Compose files and both Dockerfiles stay; the images change by the lock file alone. If the build finds that it needs one of these, it stops and asks.

## Made-up PDFs

- **Written by code**, `server/pdfreading/tests/pdfs.py`, with the standard library: pages, a plain font and text at given places. It writes each odd case by its bytes: a page that is one grey picture, invisible text, a font with no table of its letters, a protection entry, a cut-off file, two columns, a note, an attachment, and streams that grow without end. All words are made up. No PDF is committed.
- **Printed by Chromium** in the browser file, with Playwright's own `page.pdf()`, from a made-up page of rules. That is a PDF by a real maker, with its own fonts, and no new package.
- Neither shows how Word, a county recorder or a 1980s scan does it. Only decision 5 would.

## Tests

Each is shown to fail with its rule broken. Each holds `protects`, `fails_when` and `no_claim`, as the project's tests do.

| # | Test | What it protects | It fails when |
|---|---|---|---|
| 1 | A child that has locked itself in tries each of: opening `/repo/.env`, its own source and `/proc/<parent>/environ`; a socket; a new process; a new program | The lock | Any of them works |
| 2 | The filter is made to fail | No reading without the lock | The PDF is read, or its first byte is |
| 3 | The child's environment and open files are listed before the lock | No secret is handed over | There is any variable, or a file beyond the three |
| 4 | Files that loop, that fill memory, that print without end; a child that is killed; an answer of a wrong shape | The limits | The answer takes over 22 seconds, is not the named code, a child is left running, or part of the text is given |
| 5 | On a copy that is off, and for a reader, an accountant, another company and nobody: a body that raises when it is read, also sent as a form | The refusal comes before the body | The body is touched, or another status comes |
| 6 | A PDF whose text and whose request hold a marker word, read well and refused each way | Nothing is kept | The marker is in any table or log line, a file appears in the temporary folder, or an audit entry is added |
| 7 | One file for each row of the table of cases | The person is told | A case gets another state or none, or a refused file gives text |
| 8 | For every made-up file that is read, all words the writer put in are in the answer or their page is named | No silent loss | A word is gone from a page called `read` |
| 9 | Headers, page numbers, odd and even headers, and a line "4.2 Late Fees" at the top of each page | Only repeated lines are proposed, and shown | One is missed, or the section's line is marked |
| 10 | Broken words: "assess-ment", "thirty-day", one that stands both ways, one nowhere else | No word is changed on a guess | Any is joined or kept otherwise than said |
| 11 | The six documents of one made-up association, as PDFs through the whole path, and all 303 through the reading function alone | The text is good enough for the splitter | A document does not split back to its sections |
| 12 | Title lines: each rule each way; and the world's 303 documents | A title is asked about, and prose is not | A title passes unasked, or one of the 303 asks |
| 13 | Page tests: each refusal's words, the tick, repeated lines, broken words, the three choices, the page of a section, markup in a PDF | The person decides, and text stays text | Saving or **Use this text** does not wait, or a tag becomes an element |
| 14 | `child.py` imports the standard library and `pypdf` alone, and nothing else in the product imports `pypdf` | The file is opened in one place | An import is added |
| 15 | Made-up declarations with numbers of every shape, printed and read: days, money, dates, ranges, fractions, sections | The promise: a number is in the text or is named | One is in neither |

**The gate.** `make check` gains tests 1 to 15, and in `web/e2e-onboarding/` one test: Chromium prints a made-up document, the person uploads it, leaves out its footer, answers a title, saves, and the sheet reads it. The photographs, counts and lists that a new page state moves are brought along. `make check-prod` gains two lines: the production image can set the lock, and the hosted settings refuse an upload unread.

**Before it is merged:** an independent security review of `server/pdfreading/` and the upload, by someone who did not build it, who tries to get out of the child.

## Files

| Path | Change |
|---|---|
| `server/pdfreading/` | New: `child.py`, `run.py`, `report.py`, tests |
| `server/onboarding/api.py`, `splitting.py` | The endpoint; `titles_in_text` |
| `server/homeagent/middleware.py` | `request.POST` empty for the upload's address |
| `server/pyproject.toml`, `server/uv.lock` | `pypdf` |
| `web/src/pages/add-document/`, `web/src/api/` | The choice of a file, what was read, the title lines |
| `web/e2e-onboarding/`, `scripts/check_prod.sh` | The gate |
| `CLAUDE.md`, `docs/specs/m5-1-association-onboarding.md`, a decision log | The stack line; onboarding rules: a PDF is read only behind the lock, neither it nor its name is kept, and each doubtful page is named. Decision 12's last sentence |

## Known limits

- A page can read well and still be wrong in a way no mark catches: an order of columns, one letter in a scanner's text, a struck-out line.
- **An amount that is a small picture, or is drawn as lines**, on a page that reads well otherwise, has no mark of its own. The sentence on every reading says that such words are not in the text.
- **Lost or changed with no mark**, as far as is known: a font's table or named encoding that gives another letter or number than is drawn; a part that is `null` in the list of a page's streams, which is passed over; one letter that such a table calls a space, in a font with no other space; text under a comment, or in a form that says it is a picture, which a PDF viewer hides too.
- A number whose digits are drawn one by one and far apart comes with spaces in it. A small raised number in a font with unusual widths can be missed.
- A header with a date, money or a word such as "Section 4" stays in the text, and so does the header of a file of one or two pages, and one that takes turns and is missing on one of its pages.
- **A narrow table drawn row by row**, with columns 60 to 80 points apart, or with fewer than five rows, is not said to be a table; its words stay on their lines. Drawn column by column it is named, as words drawn later, unless the lines of its columns stand at other heights.
- **A header or a footer of two lines in two halves**, whose left two lines are drawn before the right two, names every page for words drawn later, though nothing is lost. By its places it is two short columns, or two values that were put into a form late, and code cannot tell them apart.
- An underline that is made of underscores, in the middle of a line and drawn before the words on it, can name its page for words drawn later, though nothing is lost.
- Only the last 200 stretches of a line are compared, so a number that is drawn late into a line of more pieces than that can be missed.
- A small "not" that is set well above its line is not named: it comes as a line of its own. An amount that is drawn before its label, far from it, stands before the label in the text. Bold that is made by printing a line twice can give the line twice.
- A header with words that stays between two pages is not looked past: "must answer within", the header, "5 Business Days" is a section with no question. So is "5 Business Days" after an empty line, under a line that ends in an ordinary word.
- A line such as "5. Business Days" or "Section 5 applies" under a line that ends in an ordinary word is taken for a section with no question.
- Bullets that Word draws from its Symbol font can name their page, though nothing is lost.
- A second upload that takes over 2 seconds to arrive while another PDF is read may get no answer in words.
- A long declaration can pass 200 sections or 20,000 characters in one. The form says so, as today.
- Titles are found by their words, not by bold type or size. A title written like a sentence is missed.
- Sections lettered, or numbered in Roman figures alone, are split by hand.
- Nobody is told of a new security notice for `pypdf`. The release steps gain one line: read its notices.

## Out of scope

Scans, Word files, several files at once, keeping the PDF, pictures and maps in it, putting tables in order, and any real document.

## Rollback

Revert the code and the lock file. Documents that were saved stay, as any pasted one.
