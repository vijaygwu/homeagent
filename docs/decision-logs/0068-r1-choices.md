# 0068: Choices made while building who checked and what was sent

Date: 2026-11-30
Decided by: the implementing agent and the copies of its session that built the parts, inside the room `docs/specs/r1-who-checked-and-what-was-sent.md` leaves. Nothing here was put to the founder item by item. Items 7, 24, 27, 32, 46, 52, 60, 66, 72, 79, 80, 85, 93, 136 and 137 are the ones to look at first: that the commits were built in git's index; what the Bank reading sends for an agent and for a staff member whose row is gone; that R1-14's count is held in two halves; what the Bank page takes for no answer; that a row's button answers to its whole name; that a day's field has no least day; that the sheet's form reads nothing again after a refusal; that the page's two forms can be open at once; that an earlier record is a line joined by middle dots; that the sheet's rules stand in a section of their own; that a record's day is not bold on the sheet; that a seed says a failed call after its transaction has ended; that the demo's tests find the operating account by its name; that the browser reads a form's box where the page leaves it; and that the browser file's second test opens the packet's own form, since the file the spec names does not show the rows' buttons drawn beside it.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires. What is no choice, the one stop and the file changed on the founder's session's word, the lines of existing tests outside rule 4's places, the breaks that could not be made as worded and the deviations from the spec and from the job's rules, is said in the progress file, `docs/progress/r1-who-checked-and-what-was-sent.md`.

### How the build was made

1. **The build was split into parts by the files they touch**, each made by a copy of the builder's session, some side by side: the review's tests; the tables and only a person; a packet's and a sheet's records with their readings; the three readings together and what a call names; the demo; the three pages, one part each; the style sheet and the tests that read several pages; the migration's breaks; the browser files; the two documents. The builder's own session wrote the app, its commands, its readings and the fixture first, so that every part tested against one code. A file had one part at a time.
2. **A server part ran its tests on a database copy of its own**, one of the eight `scripts/test_db.sh 8` makes, so that two parts never shared a database and no part rebuilt one under another. For the migration's breaks a spare copy was dropped and built again from a changed migration by the script's own steps for one database written out (the database, its privileges, the migrations as the owner role), since the script itself drops every copy.
3. **A server part made its breaks in a copy of `server/` under `var/`**, mounted in the place of `/repo/server` for a run, so that the worktree stayed whole while other parts tested. A page's part made its breaks in its own file, which no other part read at that time. The job's rule 11 allows both.
4. **A page's part wrote the rules it needed to a note and did not touch the style sheet.** One part then put them in, so that the three pages' rules were read against each other once and the file had one writer.
5. **`make types` was run when the server's core stood**, so that the screens could start, and again before the generated files were committed, which left both byte for byte as they were.
6. **Each part kept notes under `var/r1/notes/`**, which is not tracked, and the progress file and this log are written from them and from the tree.
7. **The commits were built in git's index, with the working tree never changed.** The parts were built side by side and committed afterwards, in the spec's order. A file that holds lines of more than one part was committed part by part from versions made under `var/r1/commit/` by taking the later parts' lines out of the whole file, and each version was put into the index as a blob. The other way, cutting the working tree's files down and restoring them, would have changed files that a part's tests and the browser read.

### The tables and the migration (part 1)

8. **The two small functions of the migration are written out** in each of the four models, and three long lines are broken as the formatter breaks them. As the spec writes the file, mypy refuses the functions' return types without type arguments and `ruff format --check` refuses the lines. The spec leaves both to Django and the formatter. What the migration does is unchanged, and `makemigrations --check` finds nothing to add.
9. **`GIVEN_METHODS` and `SENT_METHODS` of `server/signoffs/models.py` are lists**, as the spec's migration writes the two checks, so that the model's check and the migration's hold one value. `MAX_TO_LENGTH` is 200, written once for the tests of the database's two checks.
10. **A model writes what the record is of first, then its values, then who recorded it.** The spec leaves the order of a model's fields to Django.
11. **A model's docstring says that the day of a review is the UTC day of its row's time**, and that a row holds no actor's type: the two things the tables do not hold.

### The commands (part 2)

12. **`recording_staff_id(ctx)` of `server/signoffs/commands/__init__.py`** is the one function that gives the caller's id or raises `CommandDenied`, as `staff_member_id` of the portal's commands does. Each of the four handlers calls it first.
13. **`utc_day(moment)` stands beside it**, the UTC day of a stored time, for the three commands that hold a day against the day a thing was made.
14. **`why_not_to_review(reconciliation)` of the review's module** answers `superseded`, `not_current` or nothing. The handler asks it, and so does the demo's seed, which must send nothing where the command would refuse: so the two cannot part. It asks `reconciliation_is_current` with what `figures` gives, and works nothing out itself.
15. **The review's handler reads the reconciliation and then locks its association**, as `reconcile_bank_account` reads its statement first: the lock needs the association's id, and a reconciliation is never changed. The caller is refused before either.
16. **`association_of_packet` is one function of `record_packet_given.py`**, which the ratification's command imports, as `association_of_statement` is shared by the bank's commands.
17. **The four ways of each kind are written out as a `Literal` in its command**, `GivenMethod` and `SentMethod`, so that the generated schema types them. A test holds each to the model's list and to the reading's type, in order.
18. **A command reads the time its thing was made with one statement of `values_list`**, and compares days in Python. No statement holds a clock.
19. **The wrong payloads of `web/src/api/commands.typecheck.ts`**: a statement's id for a review, a way of the other kind for a packet and for a sheet, and a ratification with no day.

### What a call names (part 2)

20. **Three rules, `_a_reconciliation`, `_a_packet` and `_an_answer_sheet`**, and two readers under the keys `reconciliation` and `answer_sheet` of `_TABLES`. `_a_packet` takes the month from the packet's own row, so that a proposal, which has no result, names the same thing as its entry. `_make_board_packet` still takes its month from the payload and passes over the month it is now handed.
21. **The four rows stand in `RULES` beside the commands they read as**: the review after `reconcile_bank_account`, a packet's two after `make_board_packet`, the sheet's after `finalize_lender_questionnaire`.

### Which row stands (part 3)

22. **`server/signoffs/standing.py` gives three names**: `ORDER_BY`, the order as the ORM takes it; `ORDER_BY_SQL`, the same as a statement written out takes it; and `recorded_last_first`, the same for rows in a list, with the protocol `Recorded` for what it needs of a row, its id. The packets' list reads the rows of all its packets with two statements and orders them by the function; the sheet's reading orders its one statement by `ORDER_BY`. No reading uses `ORDER_BY_SQL`; a test holds the three to each other.

### The readings (part 4)

23. **The types of what the readings add live in `server/signoffs/reading.py`**, and the three API modules import each its own. The spec has the module build what each adds; the types then stand with what they type, and no API module of another app gains a class.
24. **What `reconciled_by` holds.** The type and the id as the reconciliation's row has them: an agent's id for an agent, none for the system. The label only for a staff member whose row is found; a staff member whose row is gone has a null label, and the pages then write "A staff member", by `makerText`. An id is looked up as a person's only where the row says a staff member reconciled.
25. **One statement reads the labels of both people**, the one who reconciled and the one who reviewed.
26. **`review` is null where the stored reconciliation holds no id.** The id is a last name of `StoredReconciliation` with a default, so that the existing test that builds one by place is not changed; a view built without it has no review to show.
27. **R1-14's count is held in two halves.** The criterion says "at most three statements more than a reading with no reconciliation sends". For a reconciliation the system made that is so, to the number. For one a staff member made, the reading sent one statement more before this piece, the email for `by`; the test names it and holds this piece's own to two with no review and three with one.
28. **`sheet_records` is handed the sheet's company and reads its name by id**, with one statement, inside the fence.
29. **A packet with no record has two empty lists**, and a list of no packet sends no statement.

### The fixture (part 5)

30. **The fixture reads the two days from the rows with the ORM**, which adds three import lines to `server/conftest.py`. The spec says "read from its row".
31. **`server/signoffs/tests/conftest.py` and `support.py` were written first, by the builder**: the commands' names, their tables and roles, payloads the commands accept, and the UTC day a packet was made and a sheet finalized. A part kept every other helper inside its own files, so that no two parts wrote one file.

### The Bank page (part 6)

32. **What "no answer" is.** A request that fails, and an answer of 500 or more whose body carries no error code, as the Board packets page reads a packet's command. An answer of 500 with a code is "any other refusal". A gateway's 502 says nothing of the command, so the page must not say the review was refused.
33. **Any other refusal** is every answer below 500, or with a code, that is none of the four named. The reconciliation is read again after each.
34. **Inside `div.review-action`**: the sentence, the button or the confirmation first, and the line that follows an answer last.
35. **The line after an answer has no class of its own**: a `p` with the shared class `error` when it is an alert and no class when it is a status. The confirmation's buttons are laid out by `.review-confirm` itself. So the page gains exactly the six classes the spec lists.
36. **After an answer the keyboard's place goes back to "Record my review"** wherever that button is drawn again, as on Cancel.
37. **A read-only member who reconciled under an earlier role is shown nothing**: the spec has `div.review-action` not drawn for a read-only member, and the sentence stands in it.
38. **The person who reconciled, on the page**, is the signed-in person where `reconciled_by` has the type `staff` and that person's id. The type is compared, as the server compares it.
39. **A `review` that is null beside a current reconciliation**, which the server does not send, draws nobody and no review.
40. **The count is written as a plain number**, as the page writes its other counts.
41. **The state of the review's part is kept by account and month**, so that a line said of one month does not stand under another.

### The Board packets page (part 7)

42. **Six classes beyond the shared eight**, all of this page: `signoff-cell`, `signoff-form-heading`, `signoff-form-of`, `signoff-fields`, `signoff-to`, `signoff-message`. None begins `packet-`.
43. **A row's button is `button.primary` in a cell**, which the style sheet already draws as a row's button.
44. **"Recorded."** is `p.signoff-message` with the role of a status, in the table's card where the form stood. It goes when a form of a record is opened again.
45. **A refusal's words stand inside the form**, under its buttons, as an alert.
46. **A row's button answers to its whole name**, "Record given, February 2025, version 2", by its `aria-label`, and not to "Record given". A test finds it by the whole name or by its text.
47. **No answer** is read as the packet's own form reads it (item 32).
48. **Where the list cannot be read again after no answer, the form is closed for good**: after "Read again" the page stands as it opens. Where it cannot be read again after a command that was carried out, "Recorded." stands after "Read again", since it is true.
49. **How starts on the first way**, "By email", and has no empty choice.
50. **Given to is cut to 200 characters as it is typed**; a NUL character is taken out and the text trimmed when it is sent; a text that is then empty sends nothing.
51. **The NUL character is written `String.fromCharCode(0)`**, since the file tools turn an escape into the character itself (name rule 6).
52. **A day's field has no least day.** With one, a browser would stop the press before the server could refuse a day before the packet was made, and the browser file reads that refusal. It has a greatest day, 9999-12-31, and starts empty.
53. **The keyboard's place on close** is put on the row's button through a map of the rows' buttons, by record and packet.
54. **Who may record is who may make a packet**, the page's own `MAY_MAKE`.
55. **A way the page does not know is shown as it came.**
56. **A row's buttons are drawn for every packet's row**, also where the page holds no month as closed.
57. **The test of the words changes the two tables of words for its own length** and puts them back: it is the only way one file can tell a word taken from the table from the same word written in the page.

### The answer sheet (part 8)

58. **The view's own notice stays directly after "Print"**, where it was, and `div.sheet-sent` after it: the notice is about the sheet above it.
59. **The form's own line stands inside the form**, as an alert, and not in the view's notice: nothing of `div.sheet-sent` is printed, so the line is on no paper.
60. **After a refusal nothing is read again**, as on the packet's forms. The page's other commands read the questionnaire again after one.
61. **While the questionnaire could not be fetched again**, both buttons are disabled and the line holds the button "Fetch the questionnaire again", as the page has for a finalizing.
62. **"Recorded."** is `p.signoff-done` with the role of a status, inside `div.sheet-sent`, after the records.
63. **The cut of Sent to**: the contact's lines joined by a comma and a space and cut between two characters, so that the text is never longer than the 200 units the field counts.
64. **A required field left empty sends nothing**, moves the keyboard's place into it and says nothing: the spec gives no words for it.
65. **The form starts afresh each time it opens.** The button's roles are a constant of their own, `MAY_RECORD_SENT`.
66. **The page's two forms can be open at once**, the one that takes a questionnaire in and the record's. The spec asks for one form at a time on the Board packets page only.
67. **The form has no name of its own**: a name that held "lender" would answer to the label "Lender", by which the browser files find a field of the page's other form.
68. **The block's first line is `makerText`'s**, "The system" and "An agent" with capitals, where the line "Finalized" writes them small. Both are held by tests.

### The words and the look (parts 9 and 12)

69. **`SIGNOFF_WORDS` has five keys**: `not_reviewed`, `not_given`, `not_ratified`, `not_sent`, `earlier`. `GIVEN_HOW` and `SENT_HOW` are typed by the generated schema's two types of a way, so that a way the server gains fails the type check until it has its words.
70. **A record is drawn the same way on both pages**: `div.signoff-record` with `p.signoff-day`, `p.signoff-how` and `p.signoff-by`; `p.signoff-none`; `p.signoff-earlier`; `p.signoff-note`; `form.signoff-form`. The builder named the eight before the pages were built, so that one set of rules serves both.
71. **A person of a record is written by `makerText`**, as a packet's maker is.
72. **An earlier record is one quiet line joined by middle dots**: "Earlier record: Dec 5, 2026 · Through the lender's portal, to Marlow Quince · Recorded by Morgan Ellery on Dec 1, 2026". The spec says "the same facts in one sentence". The ways keep the capital the table gives them, and the dot is `BETWEEN` of `web/src/things.tsx`, which joins a thing's values.
73. **The Bank page's rules** stand after `.bank-page .sum-verdict`, and its one rule for paper after `.bank-page .sheet-head`.
74. **The eight shared classes have rules with no page's class in front**; the Board packets page's own stand behind `.table-card >` or `.signoff-cell`. The two cells ask for 21% of the table each, with a least width of 13rem, and wrap anywhere.
75. **Two new rules name `.packets`**: every cell of the table starts at the row's top, and the first column stays on one line. No digest holds a rule of `.packets`. The first is written `.table-card .packets td`, since as `.packets td` Biome warned of descending specificity.
76. **The day of a record has no rule**, and a test says so, so that a second set of rules for a record cannot grow under a page's class.
77. **The one height of a form's fields is written once, for the class alone**: `.signoff-form input, .signoff-form select`.
78. **In the sheet's form the buttons and the line after an answer take a row of their own by `> :not(label)`**, so that `form-buttons` keeps its one rule.
79. **The sheet's rules stand in a section of their own, the last before "Small windows"**, and not beside the sheet's other rules. There Biome warned eleven times of descending specificity, and `main`'s style sheet has no warning.
80. **A record's day is not bold on the sheet.** The part that wrote the sheet's rules had a block that made it so; it was dropped, as that part's own comment says to where the shared rules are written for the class alone. A record then reads the same on both pages.
81. **"As closely as" is held by counting the classes a selector names**, and by the block for paper standing after the rule for a screen.
82. **The third new test of the style sheet holds the piece's rules to a list written out**, sorted, so that a rule that names a class of the piece cannot be added or taken out unseen.

### The demo (part 10)

83. **The seeds' constants**: `DEMO_VERSION` 1, `DEMO_METHOD` `email`, `DEMO_GIVEN_TO` "The board of directors", `DEMO_ACCOUNT` `operating`. The seed finds the account by the role of its cash account, through `BANK_CASH_ROLES` of the replay.
84. **A seed's lines** are in the form `make_packet` has: the association, the month, the command and how it ended, with "(replayed)" where it was. Where nothing was sent the line says why: a record is there, a review is there, the account was reconciled again, or its figures are no longer the books'.
85. **A call that did not end `executed` is said after the seed's transaction has ended**, by `SeedError`, so that the call's audit entry stays. The review's seed imports `SeedError` from the packet's.
86. **Each seed reads, decides and sends inside one transaction** with the company set, as `make_packet` does.
87. **The walk's eighteenth line** names what a visitor reads: "By email, to The board of directors", each recorded by Dana Whitcombe, the line under the table, and the two accounts' reviews. The hosting procedure also gains one sentence on what a later release does with the three records.
88. **The three commands a whole load executes are written `+ 3` in each sum of the demo's tests**, with a comment that says what the three are. A constant in each of the seven files would have been a line outside rule 4's places in each.
89. **The 64 steps before this piece's are held to `expected_steps` of the load's own test**, as the demo tests of the pieces before hold theirs. That those 64 are `main`'s is read once from the diff.
90. **R1-22's three visits are each undone before the next**, so that one load of the first 64 serves all of them.
91. **Three things more than R1-22 names**: a step sends the one record that is missing where a visitor recorded the other; a step exits 1 with its one line when a call does not end `executed`; and each step exits 1 where there is nothing to record for.
92. **In `scripts/check_prod.sh` the day and the manager are worked out so that a wrong database fails with the two printed lines** and not with a traceback.
93. **The demo's test and the production check find the operating account by its name**, "Operating account", where the seed finds it by the cash account's role: so a seed that took another account would be seen.

### The server's tests

94. **`test_registry.py` holds three things**: the four commands of the package, their roles, their payloads and results; that they register in a new process, with and without the testing switch; and that the ways and the length of to whom are written once in each place.
95. **`test_sends_nothing.py` reads every module under `server/signoffs/`, the tests among them, but itself**, and also refuses Django's own module for email and its three names.
96. **A statement of no line.** The reconciliations a test needs many of are of new books with a bank account and a month's statement with no line, which agrees with those books.
97. **R1-3 is one flow on one statement**, reconciled four times, the fourth with nothing in the books changed, so that the third is an earlier reconciliation whose figures are still the books'. Without it a review accepted for one that is not the latest is seen only as `not_current`.
98. **R1-38's command half writes two reconciliations by raw SQL, not three**: the criterion's second is there for the trigger's half.
99. **R1-4's sixth payment is from the reserve account**, so that the operating account's reconciliation stays current while the count moves.
100. **One test more than R1-14 names**: the fixture's own review read through the Bank reading, and a 404 for the other company's account.
101. **R1-5's conditions are compared two ways**, the same month before and after its review and a reviewed month against one with none, and its static test reads the text as well as the imports. `KINDS` is written out.
102. **Raw inserts of the four tables live in `test_tables.py`**, and the owner role's rows are built by a helper of that file under a company of its own.
103. **The trigger's test holds two cases more than R1-38 asks**: an agent's own id and the system, each reviewed, and another person's review of the staff member's reconciliation stored.
104. **The owner role's tests hold three things more**: with another company set the owner role reads no row of the four; its raw review by the person who reconciled is refused; and each of the three parents alone is refused for the reference, and with its children by the parent's own trigger.
105. **The catalog test** counts Django's own single-column references, names the rest, leaves PostgreSQL 18's not-null constraints out and says so.
106. **In `test_only_a_person.py`** a manager approves the agent's proposal for all four commands; `auto` is tried for the company and for the association, by the command and by a raw row; at Off the agent's call is blocked; who may not carry the command out may not approve a proposal of it; and a second test holds that the system actor is refused before anything is read.
107. **The database accepts a read-only member as the one who recorded**: who may record is the command's rule. A test writes such a row and claims nothing by it.
108. **The days are also tried on rows stored by raw SQL at a time the test names**: a microsecond before the UTC day ends, and written five hours behind UTC. Only a row at a known time shows that the day is the UTC day.
109. **The statements a handler sends are read with the handler run by itself**, for all four. Through `execute`, the action layer's own statements would be read with them. A payload with its day left out is held through `execute`.
110. **The source's reading for a clock** is of every module of the app but its tests. The database's `Now` is allowed only as a column's default, held to four uses in the models and four in the migration.
111. **R1-12 is shown on a packet and a sheet made in the test**, with the third row dated between the two. The rule's three forms are held to each other, and the module is read as text for a row's days and times.
112. **R1-13 runs six calls**, each compared with what was read just before it, one of them on a packet that holds the tracked sample's content.
113. **R1-15 makes a packet before the reviews and one after** and holds their contents equal.
114. **The text of to whom holds markup in R1-16 and R1-17**, to show that the server stores and sends it as it came.
115. **R1-7's "id that is no sheet's" is tried with four ids.**
116. **In the test of every command's thing the reviewer is the world's accountant**, and the UTC day a row holds is read by a helper inside the test, so that the file gains no import line.
117. **In `n1`'s test of labels the first admin's packet is a new version made after the second reconciliation**, which keeps every assertion as it was.
118. **`test_readings.py` reconciles the fixture's statement again as the accountant**, so that the one who reconciled is a staff member with a label, and takes in a questionnaire with a contact, so that `contact.email` is shown to stay.
119. **"Every label of the three readings" is held for ten people**: the eight this piece adds, the packet's maker and the sheet's finalizer.
120. **`signoffs/tests/test_things.py` writes out the fifteen kinds, the nine pages and the names of a thing and of its target**, for "no kind and no page is added". Entries that name another company's row are of two kinds: real calls, which end `not_found`, and entries the test writes as carried out, which a target built from an unread id needs to be seen.

### The screens' tests

121. **The Bank page's test of R1-31 draws the whole app**, so that the shell asks its count and the header its reading once each. The Board packets page's does the same. The questionnaires' page is no page of an association, so its test holds that nothing of an association's header is asked.
122. **R1-39 is drawn for two readers' zones**, Los Angeles and Kolkata, on both pages.
123. **In `pills.test.tsx` the Board packets page is drawn with no closed month**, so that the list of what boards commonly review, which reads two things more, is not drawn.
124. **In `words.test.tsx` the records stand on January's packet and February's has none**, and a record that stands and an earlier one were recorded at an early and at a late time of a UTC day. The four commands are also held there by their phrases written out.
125. **`states.test.ts` holds the ways in the order a form lists them**, and that none of the three constants is a table of `STATES`.

### The browser files

126. **The helper counts the reviewer's payments from `events.jsonl`**, by the rule written out again, and takes a label from `n1`'s helper.

127. **The first test moves between the two accounts and the two months inside the page**, by the field **Account** and the link "Next month", and loads the Bank page once. So "`GET /api/work/waiting` was asked once, when the shell was drawn" is held over all four pages the test reads: the requests are counted from the load of the Bank page to the test's end. A new load for each page would draw the shell again and ask the count again, which is no fault of the page.
128. **The number 21 is written in the file**, as the spec states it from the world's files, and held to the helper's count from `events.jsonl`; the page's sentence is then held to the helper's sentence and to the spec's words. The reading's own `reviewer_payments` is not read for the sentence, so that the page is held to the world's files and not to the product's answer.
129. **What a test sent is held twice**: the commands' names as they were requested, and each name with the status it was answered with. The refused delivery is `record_packet_given 409`, the status the server gives a handler's refusal. A name alone would not tell a refusal from a record.
130. **The text of 200 characters is one made-up sentence of words**, counted to 200 in the test itself, which does not hold "The five directors", so that the packet's own page can be held to hold neither. The second text is the spec's.
131. **"The row's two buttons are in view" is read as**: each, brought into the window, is wholly in it, so that none is cut off by the card's or the window's edge.
132. **"The table is no wider than its card" is two things**: the card does not scroll sideways, and the table's right edge is not past the card's. Either alone can hold while the other fails.
133. **A packet's own page is held by the text of `main`**, on a screen and under print media, to none of "Given to the board", "Ratified by the board" and "The five directors".
134. **The finalized questionnaire is opened from the list under "All"**, by the link of the one row whose cell reads "Finalized", as `zz-look.spec.ts` opens it. Its id is taken from the address, and its reading is asked with the page's session for the days the test holds the page to.
135. **The fourth test opens January's Bank page too**, as the first test left it, before February's with its confirmation, so that break 57 shows there. On the Board packets page and on the questionnaire it holds the form's own box, and the box of every field and button of the form, to the window.
136. **The form's box is read where the page leaves it.** On a telephone the table is wider than its card, so the card is scrolled to press a row's button; the keyboard's place in the form's first field brings the card back to its start, and the form then stands inside the window. The test does not scroll the card itself: it holds what a person meets.
137. **The second test also opens the form "Make a packet" and cancels it**, to hold that no row's button is drawn while it is open and that the label "Month" then finds that form's field alone. Added after break 48, which `zz-waits-first.spec.ts` did not catch.
138. **The photographs**: `86`, `87` and `92` as the window shows them, with the review brought into the window, `92` with the sum's card at the window's top; `88` to `91` whole, since the table's card, the form under it and the sheet with its block are longer than the window. Before `89` the page is brought to its top again: a whole-page photograph of a page the keyboard's place has scrolled draws the side navigation where the window stood.
139. **The helper gives three things more**: `dayBefore`, by a calendar of its own, `monthInWords`, and `asOfLine`, the line "As of January 31, 2025", by which a test knows which month the page shows. Two functions nothing used were taken out.
140. **The two browser files that run before the new one do not press the new buttons.** `lender-questionnaire.spec.ts` holds the list of the buttons, and `board-report.spec.ts` the two cells' text with a pattern that allows white space between the words and the button's. So each of the two sends what it sent before, and the records are the new file's to make.

## Consequences

- Whoever adds a way a packet is given or a sheet is sent adds it in a new migration, in the model's list, in the command's `Literal`, in the reading's type and in `GIVEN_HOW` or `SENT_HOW`: a test holds the first four to each other, and the type check the fifth.
- Whoever adds a step to the demo that is given more than the folder finds the loops of `test_vendor_records_demo.py` and `test_staff_names_demo.py` bounded to the steps that stood after their own, and holds what the new step is given in its own test.
- Whoever adds a step after this piece's two brings `signoffs/tests/test_demo.py::test_the_two_steps_are_the_demos_last` to it, as each piece before brought the one before.
- Whoever changes a page's words searches the screens' tests for every place that page is drawn: `BoardReports.test.tsx` holds the Board packets page's words.
- Whoever adds a class to the rules of a record brings the list written out in the third new test of `styles.test.ts` to it, and keeps the rule free of a page's class where both pages draw it.
- A test that wants a person's reconciliation of the fixture's statement reconciles it again as that person. The fixture's own is the system's, and its review stays with it.
- A reading with a staff member's reviewed reconciliation costs three statements more than it did, and the packets' list three, whatever the packets.
- A choice of this log that a later part of the build changed is said in the progress file, which is the later of the two.
