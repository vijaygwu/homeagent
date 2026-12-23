# 0095: what was chosen while a PDF that holds text was built

Date: 2026-12-23
Decided by: the builder of `docs/specs/m5-2-a-pdf-that-holds-text.md`, except where the founder is named. The founder approved decisions 1 to 4 and 7 of that spec on 2026-12-22. Nothing below was asked of the founder. Each point is where the spec left room, or where the build does something else than its words.

## The lock

1. **The child tries its own lock.** After the kernel takes the filter it opens `/` and goes on only if that is refused. A kernel that takes a filter and does not apply it is then no lock, and nothing is read.
2. **The list is eleven calls**, and two more, `mmap` and `mprotect`, only where the memory asked for could not be run as a program. All else fails with "not permitted", and a call made as another kind of processor ends the child.
3. **Everything `pypdf` could ask for is imported before the lock**: all of Python's encodings and all of `pypdf`'s modules. One that needs a package the product does not have, for pictures, is passed over.

## The reading

4. **A page is `failed` in more cases than the spec names.** `pypdf` logs a message and goes on where it cannot read a part of a page, an encoding or a font. Such a page is named as one that could not be read, with what came of it. So is a page with a form that names no font of its own and may hold text: `pypdf` passes it by without a word, which a test of this build found.
5. **"No text" and "a scan" are not said of a file with a page that failed.** That page may have held text. A file with nothing to show is then `pdf_reader_failed`.
6. **Half of the pages is rounded up**, and three are the least. A header of the odd or the even pages counts where it stands on every one of them, but for the first page. This log first said that half is rounded down; the accuracy review showed that it lowers the bar for every line, for the sake of headers that take turns.
7. **A soft hyphen inside a line is written "-".** This log first said that it is taken out, as no letter. That was wrong: a PDF draws it as a hyphen, and "10", soft hyphen, "15 days" became "1015 days". At a line's end it is proposed as joined between letters alone, and never next to a digit.
8. **The size of a text that is too long is told with its repeated lines** where the child stopped at 1,500,000 bytes, and without them below that.

## The page

9. **The tick is asked on every reading**, also where no page is to be doubted, as the spec's words have it.
10. **A joined word goes to the end of the upper line**, with the sign that follows it. A lower line that held nothing else goes away.
11. **A line that comes into a section from outside it is asked about** where it begins with a capital, is short and ends no sentence. The server looks at its own sections alone. This rule is looser than the server's, so it asks more and not less.
12. **The words that a person moves from a heading into the text are not asked about**: that press was the answer.
13. **A title with no number is offered as the heading** where it begins a section, and stands there alone and not in the text as well.
14. **A reading that was not used is something to lose**: the form says that it is kept, and a link away from the page asks first.

## After the two reviews

Both reviews of 2026-12-23 blocked. The security review found the lock to hold, and text lost without a word. The points below are the builder's again; what the reviews asked for is said to be theirs.

15. **One sign that was not read names its page.** The founder approved 1 in 50. The security review showed that a fine or a number of days could go within that, so this is stricter. Signs with no width, and those that turn a line's direction, count too.
16. **In doubt a line stays.** A line with money, days, a date, or a word such as "Section 4" is never proposed as repeated, also where it is the same on every page. So "Recorded May 3, 2019" as a footer stays, for the person to take out. The review asked for this only of lines whose number changes. A line with over ten numbers is proposed only where it is the same on each page.
17. **A cut drawing is told by the unpacker's own end.** `pypdf` keeps what it could unpack and says nothing. The child wraps two functions of `pypdf`, one of them private, so a new version of it can break this; the tests with a cut file then fail. LZW has an end that cannot be told, so each page that uses it is named.
18. **One PDF at a time**, by a lock on a file of the source, to which nothing is written. All who share that file share the lock: on the laptop every container that mounts the repository, and elsewhere the workers of one container. The next one is refused and does not wait.
19. **A slow upload is ended by closing the reading half of its connection**, which leaves the other half for the answer. The connection is gunicorn's own, given in the request. Where a server gives none, the limit is looked at between two parts only.
20. **The upload is outside Django's transaction for a request.** The sign-in and the question whether the association is this company's each have a transaction of their own, which ends before the first byte is taken. `server/tenancy` was not touched.
21. **A line that goes on is asked about, in a pasted text too** (`_unfinished_above` in `splitting.py`). A number written "4.2", "5." or "Section 5" is asked about only under a comma or a connecting word, since rules are often written with no full stop and each would ask.

## After the second look

22. **A letter that a font of the file's own names nowhere is told of.** It is guessed at by the standard's letters. The security review showed "250" read as three other signs with no word. A font that every reader has, as plain Helvetica, is left alone. A font whose named encoding is wrong is still believed.
23. **Words drawn after their line name their page**, by where each run is drawn. Of 12 ordinary documents that Chromium printed, two are named so, a form's number and two signature blocks side by side, and in both the words are out of order; of the 303 made-up documents none is. The first try named every page of Chromium's whose header has two halves, since it draws the right one first; so a run drawn backwards on its own line counts only close to what follows it. A run in or over what its line has already counts too, and one in a blank of it: a form whose "____" is filled right after its line was read as "of the notice.10". What is compared are stretches of a line, since Chromium draws each letter by itself. A header of two lines in two halves still names every page, when its left two lines are drawn first: a rule that lets it pass would let two late values of a form pass.
24. **Two columns of four lines are named so too**, when one is drawn after the other. A test that stood before held that such a page has no mark; it holds now that it has this one and is not said to hold columns. To pass such pages by would also pass by four values in a form that stand below each other.
25. **An empty line or a page's number is looked past only for a comma or a connecting word.** Else each rule with no full stop and an empty line below it would ask. A header is not looked past, since the splitter is given a text and no pages.
26. **The page groups lines that repeat as the server found them**, each by the kind that stands on the most pages, and counts a page once.
27. **One press answers for every line that waits**, and each of them is listed above it. It is not offered for more than 200 answers, which is what the server takes and as many as a document can have sections. The server gives the first 200 lines and says how many there are; the page says how many it does not list.
28. **A font whose letters are drawings is the file's own**, and a code that a font names `.notdef` is no letter. Both name the page.

What the reviews asked to have said and not built: one person can keep the reading of PDFs busy, and what has to be done before a customer's copy. It is in the spec, "What this isolation does not give".

## What it costs, and what remains

- A document of one or two pages has no repeated lines by the rule, so its header and its page number stay in the text for the person to take out.
- A line of the text itself is marked as repeated where it stands at the top or the bottom of enough short pages. It is shown, and stays with one press.
- A number at the start of a printed line, such as the end of "Condominiums 2." in a name, can look like a section. One of the 303 made-up documents does it. The splitter then asks which is the section, as it does for a pasted text.
- White text, text outside the page and text behind a picture have no mark of their own. They are read and shown, and the page says that hidden words are in the text.
- What can still be lost or changed with no mark is listed by name in the spec, "Known limits".
- The reading runs inside the request, and holds its worker up to 25 seconds.
- More pages are named than before, some for nothing: a page with a bullet of Word's Symbol font, or packed by LZW. How often that happens in real files is not known.
- The filter was tried on an ARM kernel alone. For x86-64 its instructions were run by a test and by no kernel.
