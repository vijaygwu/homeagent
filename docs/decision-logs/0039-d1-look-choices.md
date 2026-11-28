# 0039: Choices made while building the look of the screens

Date: 2026-11-27
Decided by: the implementing agent, inside the room `docs/specs/d1-look-of-the-screens.md` leaves. Nothing here was put to the founder item by item. Items 22, 24 and 31 are the ones to look at first: a row's own button is not filled with `--primary`, which the spec's table can be read to ask; which words were taken for "any other state"; and that the photographs are of the window and not of the whole page, in a test that checks two things beyond a heading.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires, and no item adds a word to a page.

### The shell

1. **The shell is a component of its own.** `web/src/shell/Shell.tsx` draws the header, the tabs and `main`; `web/src/shell/marks.tsx` draws the mark and the three icons. `signedInPage` in `web/src/App.tsx` calls it, and nothing else of that file changes but one import.
2. **Two elements stand around what the spec names.** `div.shell` holds the header and the rest, and `div.shell-content` holds the tabs and `main`. They are there to lay the navigation beside the page. The header, the tabs and `main` are otherwise as the spec has them, with `span.brand`, the `nav`, `span.who` and the button as the header's own children, in that order.
3. **The two `nav` elements have a class each for the style sheet**: `places` on the one named Main and `tabs` on the one named Association.
4. **A place is read from the path alone.** A link of the side navigation is marked on its own address and on every path under it. The tabs show on `/associations/<id>/<page>` and everything under that, and the tab that is marked is the one whose address ends in `<page>`. A tab's address is built from the path's own `<id>`, as it is written there. On a path under an association that names no page of the seven, no tab would be marked; no route draws such a path.
5. **A link that is not the current place has no `aria-current` at all**, as the spec says of the side navigation; the same holds for the tabs.
6. **The mark is the drawing's**: a house with a light in its window, on a rounded square. It is one `svg` with the class `mark`, 30 by 30. Its colours come from the style sheet: the square is `--ink`, the house `--on-primary`, and the light `--mark-light`, `#7fb0ff`, which is the one value added to the first block. The drawing writes that colour in its markup.
7. **The three icons are the drawing's**: four tiles for the associations, a tray for the inbox, a sheet with lines for the audit log. Each is an `svg` with the class `icon`, drawn with `currentcolor`.
8. **The owner's bar has no mark.** The drawing puts homeagent's brand there. The app shows the management company's name there, as the spec keeps it, and the mark is homeagent's and not that company's.
9. **The staff's sign-in shows the mark alone**, without the word "homeagent" the drawing has beside it: the page does not say that word today.

### The style sheet

10. **No ink had to be made darker.** Worked out from the style sheet's own values, the sixteen pairs have these contrasts: `--text` 11.67 on `--surface` and 10.77 on `--page`; `--ink` 15.67 and 14.46; `--muted` 5.41 and 4.99; `--primary` 5.72 and 5.28; `--muted` 5.23 on `--head` and 4.78 on `--line-soft`; `--on-primary` 5.72 on `--primary`; `--primary-ink` 6.77 on `--primary-tint`; `--green-ink` 5.83 on `--green-tint`; `--amber-ink` 5.42 on `--amber-tint`; `--red` 4.75 on `--red-tint` and 5.43 on `--surface`. `--green` has 4.25 on `--surface`: it is used for the tick alone, which the spec calls a sign and not text.
11. **`--highlight` is `#fff1b8`**, the value `mark` had, and **`--shadow`** is the drawing's two shadows. `--faint` is used for what is not text: the border of a field or a button under the pointer, and the colour of a scroll bar inside a card.
12. **Outside the first block the words white, black, gray and grey stand nowhere but in `white-space`**, not in a selector and not in a comment either, and no comment writes a colour. So a reader, or a check simpler than the test, finds a colour in one place only.
13. **`#root` is laid out by the style sheet**: as tall as the window, and a column. That is what lets the side navigation reach the foot of the window and a sign-in card stand in the middle of the page, with no element added around either. `web/index.html` is not this piece's to change.
14. **Two newer rules of CSS are used where a browser without them still draws the page whole.** `:where()` gives the row under the pointer and a table's last row the weight of a plain cell, so that a page's own rule outranks them. `text-wrap: balance` breaks the owner's balance sentence into lines of like length, so that a date is not cut at its hyphen.
15. **Fields are set at 14px**, wherever they stand. In the drawing a field takes the size of the label around it, 12px, which is small to type in.
16. **The rules are ordered so that Biome reports no warning for the file.** It reported three for the old one, of a rule that outranks a later one. No rule of Biome was turned off.

### Cards, and where an element was put around a table

17. **These are cards**: `div.table-card`, which is new; `section.statement-fund`; `div.statement-receivables`, which is new; `.reconciliation-summary`; `.inbox-list` and `.inbox-detail`; `form.packet-form`; `.packet-cover` and `.packet-section`; `.document-search`, `.documents-list` and `.document-shown`; `.portal-balance`; and `main.signin`.
18. **`div.table-card` is put around a table in these places**, each a table of a page this piece may change: the associations, each fund of the trial balance, the bills, the bank's statement and each of its two lists of what the bank has not seen, with the list's heading inside the card, the owners, the list of packets, the audit log, and an owner's activity. It is the card, and it is what scrolls sideways.
19. **Nothing is put around a table inside `.board-packet`.** There `section.packet-section` is the card and scrolls. A fund inside it is a part of that card, with its name on a band, and not a card of its own.
20. **On the statements page one element stands around the statement**: `div.statement-view`, with a second class that names the statement, such as `statement-receivables`. `statementTables.tsx` is not changed, so a table of it cannot be wrapped by itself. A fund's `section.statement-fund` is the card and scrolls; the owners' balances by age have no such section, so there the new element is the card.
21. **The inbox's list stays a table**, as the tests hold it, in the card `.inbox-list`. Who sent an email is set smaller and quieter than its subject, as in the drawing.

### Pills, buttons and notes

22. **A row's own button stands on `--primary-tint`, in `--primary-ink`, and is not filled with `--primary`.** The spec's table says the button that acts is filled. Read to the letter that fills "Invite" on every row of the owners' table, fifty to a page, and "Approve" or "Pay" on every bill. The drawing has one filled button on a screen and quiet pills in its rows, so a row follows the drawing. Filled are: a form's own button, which is its `type="submit"` (Sign in, Set password, Record approval, Record payment, Record rejection, Make packet, Search); "Approve" in the inbox; and "Try again" in the place of "Make packet". On the tint, in a row: "Approve" and "Pay" on a bill, and "Invite", "New link", "Reset link" and "Enable" on an owner. On the surface with a border: every other button. "Sign out" is quiet, as the drawing's.
23. **The class of a pill is `pill` and the name of its colour**: `blue`, `green`, `amber` or `grey`. The style sheet has no rule for `grey`: a pill with no other colour is the quiet one, which keeps the word out of the style sheet (item 12).
24. **Where the spec's last row, "any other state", was applied**: the outcome of an audit entry, and the word "Replaced" before a search hit in a replaced section. Not taken for states: "Yes" and "No" under "Matched" on the bank page, "With a note" in the list of packets, and the kind and date of a document.
25. **A state inside a sentence is a note and not a pill.** "Needs a person: …" under an email, "Replaced by …" over a replaced section and "A newer version of this packet exists." are each a line on `--amber-tint`, as wide as the text or the card and with corners of 10px, not a pill.
26. **The tick is drawn by the style sheet from two borders**, and is not a character, so that it does not depend on a font. Its colour is `--green`. "Coding", the heading above the list, is drawn as the heading of a table's column.
27. **The links under a title are small, in `--muted`, with a faint line under each**, and take `--ink` under the pointer.

### The owner's pages, small windows and print

28. **A home is two columns**, as the drawing: the sentence of the balance in a card at the left, the activity at the right, and one column below 900px. The bar's ends stand in line with the page under it, which is held to 980px as the drawing's.
29. **Below 480px the three links are set smaller**, so that they stand in one row at 390px. Nothing is hidden. **Below 1100px the inbox's list and the email, and the documents' list and the document, stand one above the other**: beside the navigation a window of a tablet has no room for both. The spec names 900px for the navigation alone.
30. **On paper the header is named with each of its two classes as well**, because the rule that lays it out on a screen names both and would outrank a rule that names one. On paper a card also gives up the space it kept inside its edge, so that what stood in line with a card's head stands at the edge of the paper, as before this piece.

### The tests

31. **The photographs are of the window, 1440 by 960, and not of the whole page.** The spec says "at 1440 by 960". A page longer than the window is photographed from its top. Of a screen `web/e2e/zz-look.spec.ts` checks no more than that it shows its heading. Of itself it checks two things more: that the page sent nothing but the sign-in, which is how the file shows that it issues no command, and, in a last test, that this run took all fourteen photographs, in order, and that each file is there and not empty, which is D1-13.
32. **The fourteen names**: `01-sign-in`, `02-associations`, `03-trial-balance`, `04-bills`, `05-bank`, `06-statements`, `07-packets`, `08-packet`, `09-owners`, `10-documents`, `11-document`, `12-audit-log`, `13-invoice-inbox`, `14-owner-home`, each `.png`.
33. **Two files under `web/e2e/` are named `zz-…` and are not tests**: `zz-staff.ts`, which signs in as the admin, and `zz-portal-mock.ts`, which answers an owner's requests with made-up values.
34. **The test of the style sheet reads the file from the disk.** Vitest hands a test an empty text for a style sheet, with `?raw` as well, and `web/vite.config.ts` is not this piece's to change. The screens have no types for Node, so the test describes the two functions it uses, `process.cwd` and `process.getBuiltinModule`, where it uses them. No dependency was added.
35. **The texts of D1-12 were written and run before any page was changed.** Commit `940f427` holds `web/src/look.test.tsx` and nothing else, and its five tests passed on the pages of `63ea868`. They have not been changed since.

## Why

- The spec's rule 7: a choice it leaves open about how something looks is made as the drawing shows it, within "No text is added", and recorded.
- Where a test of the product fixes a structure, the structure was kept and the look given to it: that is why a table is wrapped and not replaced, and why the inbox is still a table.

## Revisit

- Item 22, when the founder has looked at photographs `04` and `09`: whether a row's button is to be filled.
- Item 31, if the founder's session wants the whole of each page: one option of the screenshot changes it.
- Item 14, if a browser without `text-wrap: balance` matters: the sentence then breaks where it fits.
