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
6. **Half of the pages is rounded down**, so that a header of the even pages of a file of seven counts, and three pages are the least in every case. A page number alone counts where on three pages at least it goes up with them.
7. **A soft hyphen inside a line is taken out.** It says where a word could have been broken, and is no letter.
8. **The size of a text that is too long is told with its repeated lines** where the child stopped at 1,500,000 bytes, and without them below that.

## The page

9. **The tick is asked on every reading**, also where no page is to be doubted, as the spec's words have it.
10. **A joined word goes to the end of the upper line**, with the sign that follows it. A lower line that held nothing else goes away.
11. **A line that comes into a section from outside it is asked about** where it begins with a capital, is short and ends no sentence. The server looks at its own sections alone. This rule is looser than the server's, so it asks more and not less.
12. **The words that a person moves from a heading into the text are not asked about**: that press was the answer.
13. **A title with no number is offered as the heading** where it begins a section, and stands there alone and not in the text as well.
14. **A reading that was not used is something to lose**: the form says that it is kept, and a link away from the page asks first.

## What it costs, and what remains

- A document of one or two pages has no repeated lines by the rule, so its header and its page number stay in the text for the person to take out.
- A line of the text itself is marked as repeated where it stands at the top or the bottom of enough short pages. It is shown, and stays with one press.
- A number at the start of a printed line, such as the end of "Condominiums 2." in a name, can look like a section. One of the 303 made-up documents does it. The splitter then asks which is the section, as it does for a pasted text.
- White text, text outside the page and text behind a picture have no mark of their own. They are read and shown.
- The reading runs inside the request, whose database transaction stays open up to 20 seconds.
- The filter was tried on an ARM kernel alone. For x86-64 its instructions were run by a test and by no kernel.
