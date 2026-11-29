# 0061: Choices made while building what waits first

Date: 2026-11-29
Decided by: the implementing agent, inside the room `docs/specs/u4-what-waits-first.md` leaves. Nothing here was put to the founder item by item. Items 3, 6, 19, 22, 23 and 27 are the ones to look at first: how the lines of bills get the board's order, how a step of a close is found, where the link "Close" stands and why, how a list knows it stands alone, that a rule the pages no longer use was left in the style sheet, and what a made packet does with `make`.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The server

1. **An item holds the month of its target apart from its own month**: `target_period` beside `period` in `Item` of `server/work/items.py`. A drafted report's proposal says no month of its own, as the spec asks, while its target holds the draft's month; a bank account, a month to close and a packet to make give both. `_item_out` writes the target's month from that one field, and no longer chooses by the page's name.
2. **Which kinds hold lines has a public name**, `LINE_KINDS` of `server/work/items.py`, made of the two kinds of bill. `work_queue` reads it to know which kinds it puts in order, so the endpoint names no kind itself.
3. **The lines of bills stand in the order the database gives the names.** The one statement that reads the names of the items' associations (`server/work/api.py`) gained `order_by("name", "id")`, which is the board's own order, and a line stands by its association's place in that answer. No statement is added. The names are not sorted in Python: the database's collation is `en_US.utf8`, and a sort by code points could differ from the board's order for a name with another letter case or an accent. On this image the two orders are the same; under another collation the lines would still stand as the squares do. A test holds the lines to the order of the board's squares.
4. **`Tally` keeps `unplaced` and gains `unplaced_by_kind`.** The number every reader of the tally has is still a field, and is the sum of the new one. `tally` fills the new one where it added the two parts before, so the board asks what it asked.
5. **`totals` is written in the order of the seven kinds.** The page orders the kinds by its own table and does not rest on this; a test holds it all the same, so that an answer read by a person reads in the order of the page.
6. **A step of a prepared close is found by its proposal's id as text.** The steps of every preparation of the associations of the proposals shown are read with one statement, `ClosePreparation.objects.filter(association_id__in=…).values_list("steps", flat=True)`, and a proposal is a step when its id, as text, is among their `proposal_id`s. No outcome is filtered by: a preparation that needs a person holds no step. With no proposal of any association the statement is not sent at all. A proposal is looked for in the spec's order, a coding, a questionnaire's draft, a drafted report, a step, and the first that names it decides.
7. **A page of one status still writes that status on each item**, as on `main`; a page under `waiting` works each item's status out with `email_status`. So no answer of a state changed, and no item reads `waiting`.
8. **A line of bills has its association's id as its place in the kind.** `Item.row_id` orders the items of the kinds that rest on the books; a line is ordered by the endpoint, and its `row_id` is read by nothing.
9. **Two tests hold a count of statements by what the statements are**, beside the two counts each test compares: the queue names `vendor_bill b` in exactly two statements, each of which groups by association, and none holds `invoice_number`. So "the queue asks two statements fewer for the bills" is held, and not only "no more with thirty than with three".

### Today and Work

10. **`web/src/work.ts` exports the table, the kinds in order, and two functions**: `KIND_WORDS`, `KINDS`, `kindOf` for the kind an address names, and `kindCount` for a count with its noun. Work reads a card's heading from the table itself.
11. **A count of a kind of work is drawn as a link on the surface with a border**, with corners of 10px, the look of a button that is not the one that acts. It has no tint and is not fully round, so that it does not read as a pill, and its words are in `--primary` on `--surface`, a pair the look already holds. The list wraps.
12. **A group is named by its pill through `aria-labelledby`**, with an id React makes (`useId`). The pill is the `span` it was, with the class and the words it had.
13. **"Show them" stands in the head of its group, after the pill**, in `p.board-counts`, as a plain button with the class `quiet`. Whether the squares are shown is kept in the group and is closed when the page opens; asking the board again, as choosing the other scope does, closes it too.
14. **A square that is no link is a `div`** with the classes of a square. The rule for the pointer names `a.square`, so it has no shadow under the pointer.
15. **The associations with work are ordered by a stable sort** on the number of their items, the most first, so that two with the same number keep the answer's order.
16. **`ScopeLinks` takes the kind as an optional property**, and both links keep it. Today gives none.
17. **"All work" on a page of one kind keeps whatever else the address holds**: the address's own parameters without `kind`. With an association it is the one link of before, to `/work`.
18. **A row of a kind of bill is known by the kind**, not by a null date: the page words a line from the kind and its `count`.
19. **`addressOf` gives `null` for the page `audit`.** The row then holds its name as text. Nothing else of the page reads the audit log's address.

### The two lists and their panes

20. **The choice of Status is one type on each page**, `"waiting" | Status | "all"`, read from the address by `filterOf`, which gives `waiting` for none and for any value that names no choice. The list's cache key is the choice, so "Not finished" and "All" are two readings.
21. **"Show all emails" and "Show all questionnaires" lead to the page's own path with `status=all` alone**, and keep the open email or questionnaire in the path.
22. **A list knows that it stands alone from the style sheet**: `.inbox:has(> .inbox-detail)` and `.questionnaire-columns:has(> .questionnaire-detail)` have the two columns of before, and without a pane the same elements have one. The page draws the pane or does not, and gives no class for it. Below 1100px the same two selectors are named again beside the plain ones, so that the rule for two columns does not outrank the one for a narrow window, and `order: -1` puts the pane before its list. The form that takes a questionnaire in left the columns, so no rule lays anything out by named areas any more.
23. **The paragraph of "Close" stands in a head of its own**, `div.pane-head > p.pane-close`, and not as a child of the pane. An existing test reads the pane's own paragraphs to hold what a questionnaire's pane says of its draft (`web/src/pages/Questionnaires.test.tsx`, the test "says why a questionnaire has no draft to finalize, and what to start from", `:scope > p`), and rule 4 does not name its lines. With the paragraph one level down that test passes unchanged, the link still stands in a `p` of the pane with a class of its own, and the pane still begins with it. The inbox has the same head, for one form of a pane.
24. **An id that names no email is no failed read.** The reading gives `null` for a 404, as the questionnaire's does, and the pane says "No such email." in a quiet line with nothing to press.
25. **A form opens and closes by a state of the page**, and is drawn only while it is open, so it asks the associations when it opens and keeps nothing when it closes. The keyboard's place is put in the first field by the form when it is first drawn, and on the button by the page when the state goes from open to closed.
26. **A form's own button and "Cancel" stand side by side** in `div.form-buttons`, for both forms. The questionnaires' form is at most 44rem wide now that it is a card of its own above the list.

### The packets and the drafted reports

27. **A packet that was made takes `make` out of the address and then goes to the packet; it does not close the form by its state.** Closing it would draw the list once more after the list's reading was removed, and ask the server for it again: an existing test holds the requests of that press (`BoardPackets.test.tsx`, `test_packets_list_page`). The form goes with the page. `make` is taken out first, with no step of history, so that Back from the packet leads to the list and not to the form again.
28. **`make` is read in an effect that runs once**, guarded by a reference, when the packets and the months have both come back. A value it ignores is left where it is.
29. **The form's heading stands inside the form**, as the questionnaires' does, and the button that opens it in a paragraph of its own, `p.packet-open`, where the form then stands.
30. **The version is the highest of the month's versions in the list plus one**, not a count of rows. A test gives a list in which a month has versions 5 and 1 alone.
31. **An empty `?period=` is a month that has no draft**: the address holds `period`, so the line of links stands and the page says "No report was drafted for that month."

### The style sheet

32. **A row of the filter that follows a title stands off from it by a rule of its own**, `h1 + .filters`, with the 18px the pages of an association already have. The three pages that lost their line of links would otherwise have the filter against the title.
33. **The rule `button.link` is left in the style sheet though no page draws such a button any more.** The inbox's subject was its one use. Taking a rule out is not among what the spec lets this piece change in that file, and its comment still names the inbox's subject. It is reported, not changed.

### Tests

34. **The helper `board` of `Today.test.tsx` adds the totals up from the answer it is given**, each kind over the squares and the items of no association as invoice emails, unless a test gives totals. So the tests of `main` that draw an answer with no association meet "Nothing waits." without a line of theirs changing beyond what rule 4 names.
35. **`web/src/work.test.ts` also reads the generated schema** for what U4-37 says of it: the nine names of an item, the seven of a target, the nine pages, the four of the board, and `waiting` as a value of the two lists' parameter and of no answer. The gate's own comparison holds that the file is the generated one; this holds what it says.
36. **U4-27 is held in Vitest with a history of two entries**, a page before the Board packets page, so that "no step of history" is seen without a browser: after "Cancel", the router's Back leads to the page before. The browser file holds it again.
37. **The made-up board of photograph `51` adds up**: each total is that kind over the three squares with work and the three items of no association, and the squares with work come in an order that is not the order of their items, so the photograph shows the page's own order.
38. **`makePacket` of `web/e2e/board-packet.spec.ts` takes what the form says of the version as a third argument**, null for the first packet, so that each of the three packets is made through the open form and the sentence is read where it is shown.

### The deliberate breaks

39. **Break 17, another company's bills in a line, is made where the fence is.** No statement of this piece filters by a company, and no code that runs as the application's role reads across the fence, so no edit of the worktree puts another company's bills in a line. The break takes row-level security off `vendor_bill` and `association` in `homeagent_test` of this worktree's own Compose project, as the owner role, the way `scripts/test_db.sh` reaches that database; the test of U4-10 is run, the two tables are put back, their two flags are read before and after, and the test is run again. That database is dropped and built again by every `make test`. The brief asks for breaks in the worktree or in a copy under `var/`; this one is neither, and is reported as a deviation.
40. **"Cancel sending the command" is made twice for each form**: once as the form's second button of the type `submit`, which sends and leaves the form open, and once as a button that sends and then closes the form, which is what a person would not see. The second is the one the questionnaires' test missed at first.
41. **The three breaks the spec gives to a browser criterion are made in the worktree while this project's own development servers read it**, with the world as the files named `zz-…` meet it, built again by the six scripts and one run of every browser file. Each is also caught by a server test or a Vitest test.

## Why

The spec gives the readings, the words and the tests, and leaves how the parts are held together. Where a choice had two ways, the one taken keeps a rule in one place (3, 6, 7), keeps an existing test as it is (23, 27, 34), or leaves a decision that is not this piece's to the one who owns it (33).

## Consequences

- The lines of bills stand as the board's squares do under any collation, at the price of one `ORDER BY` in a statement the endpoint already sent.
- A pane holds one element more than it needs, `div.pane-head`. A piece that may change the questionnaires' test can take it out.
- `button.link` is a rule with no use. Whoever owns the style sheet's shared rules takes it out or keeps it.
