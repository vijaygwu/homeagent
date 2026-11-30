# 0067: Choices made while building names, the log as a file, and each agent's record

Date: 2026-11-29
Decided by: the implementing agent and the copies of its session that built the parts, inside the room `docs/specs/n1-names-and-records.md` leaves. Nothing here was put to the founder item by item. Items 16, 28, 33, 39, 44, 51, 62, 75, 83, 86 and 114 are the ones to look at first: that the person of an email's handling is read with a statement of its own; that a row's button on the Staff page is not disabled while a command is out; that the Staff page's form has no name of its own; that the names' hash is pinned by scale; that two tests add a staff member with no name to the small world; that a parameter of the log's list sent empty answers 422; that a file being made is given up when a filter changes; that the second statement of the questionnaires' record is sent whatever the first found; that the table of the runs moved into a component of its own; that the heading "Runs" is drawn only with the cards; and that the Staff table's hidden heading is held by its own cell, a rule the browser's first run asked for. Of the join with `w1`, item 120 is the one to look at first: `w1`'s own test of its step was brought to 64 steps, though no list of this piece's spec names it.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires. What is no choice, the lines of existing tests outside rule 4's places, the breaks that could not be made as worded and the deviations from the job's rules, is said in the progress file, `docs/progress/n1-names-and-records.md`.

### How the build was made

1. **The build was split into parts by the files they touch**, each made by a copy of the builder's session, some side by side: the name and its command; the world's names; the browser files that were there; the shell and the Staff page; the Audit log's readings; the agents' labels and records; the Audit log's page; the cards and the pages that show a person; what was left of the screens; the test of every reading; the breaks; the browser's runs. A file had one part at a time.
2. **A server part ran its tests on a database copy of its own**, one of the four `scripts/test_db.sh 4` makes, so that two parts never shared a database and no part rebuilt one under another.
3. **The deliberate breaks were made in copies of the tracked tree under `var/`**, each mounted in the place of the tree for a run, so that the worktree stayed whole while other parts tested and a browser read it. The job's rule 11 allows a copy under `var/`.
4. **`make types` was run when the first half of the server stood and again when the second did**, so that the screens could start on the first. The gate regenerates both files and holds them to their committed copies.
5. **Each part kept notes under `var/n1/`**, which is not tracked, and the progress file and this log are written from them and from the tree.

### The rules of a name (part 1)

6. **`shape_name` raises `NameRefused`, a `ValueError` of the module's own that carries the rule's name.** The spec says it "raises with the name of the rule that refused it". `names.py` may import nothing of the project, and pydantic is not the standard library, so the command's payload turns a `NameRefused` into a `PydanticCustomError` whose type is the rule's name. The error's message holds no value.
7. **`in_one_form(text)`, the first two steps of `shape_name` as a function of their own.** The handler needs exactly those two for an agent's name, which may hold what a staff member's may not, so `shape_name` itself could refuse it. One function keeps the two from drifting apart.
8. **`UNDRAWN_CATEGORIES` and `NAME_RULES`**, the five categories and the four rules' names, each written once, so that the tests and the command read them and do not write them again.
9. **The order of what `shape_name` refuses** is the order of the spec's sentence: empty, too long, `@`, not drawn. A text that breaks two rules is refused by the first.
10. **White space is made a space character by character**, by `str.isspace`, and the runs are then joined, so that what `shape_name` makes a space is, by the code's own words, what `never_stored` asks.

### The command (part 2)

11. **`held_by_another` and `refusal_of` are module functions of the command.** N1-5 asks that the handler's check be put aside in the test to show the index parting two staff members: a function of the module can be replaced by a test, a line inside the handler cannot. `refusal_of` gives the first code that holds, in the spec's order.
12. **An actor that is neither a staff member nor the system is denied by the handler**, though the spec says an agent's call never reaches it, so that the rule does not rest on the action layer alone.
13. **The detail of a refused payload** is `payload.name: name_empty` and the like: the field and the rule's type, as every command's refusal is written, in process and over HTTP alike.
14. **The rule of the command's thing reads the payload's `name` by the file's own `_text`**, so an empty text, which the payload never stores, would read as none.

### The label (part 3)

15. **`_staff_email` of `server/agents/api.py` is `_staff_label`, and the step helpers' parameter is `staff_labels`.** It cannot be `labels`: one helper has a local of that name for the labels of the answers, and the first form of the change shadowed it, which the existing tests caught.
16. **The person of an email's handling is read through `staff_labels`, with a statement of its own.** The spec says both of `i2`'s places hold the label "read through `staff_labels`". The handling's statement joined `staff_user` before and no longer does, so the reading of one finished email sends one statement more. The other way, the joined row handed to `staff_label`, would have kept the number and left one more place that reads `staff_user` for itself.
17. **`finalized_by.id` is as it was**: the staff member's id where the row is found, null for the system and for a staff member whose row is gone.
18. **A handling's person whose row is gone reads `staff`**, the actor's type, as `actor_labels` calls such an actor and as the run's last step did already.
19. **The packets' readings hand `staff_labels` the staff makers' ids alone.** Before, the list handed over every maker's id, an agent's too. Where no staff member made a packet the list now sends no statement for labels.
20. **`ActorOut` stands before `staff_label`** in `server/audit/api.py`, after `HasActor`.

### The staff's reading, the Staff page and the shell (part 4)

21. **`staff_members()` in `server/accounts/api.py`**, which `GET /api/staff` returns, so that the reading can be counted apart from the session's own statement, which also names `staff_user`. Its two types are `StaffMemberOut` and `StaffListOut`, and the four roles of both answers are one alias, `StaffRole`.
22. **The page keeps the list under the key `["staff"]`.**
23. **One call marks the readings stale and reads the list again**: `invalidateQueries` with a predicate that leaves out the session's key and `WAITING_KEY`. It marks every other reading stale and asks again the ones that are drawn, which on this page is the list alone. After a replay and after no answer nothing is marked stale and the list alone is asked again.
24. **`GET /api/me` is asked before that call**, and its answer put under `SESSION_KEY`; where it does not answer 200 the session is left as it is.
25. **The audit ids of refusals are kept too**, since the spec says "the `audit_id` of every answer it has had", though only an answer that was carried out is ever looked up among them.
26. **The count of replays is kept for the staff member's id**, not for the pair of the signed-in person and the staff member: `keyFor`'s own scope already holds who is signed in.
27. **A replay's line is an alert**, drawn as a refusal is, since the person's press did nothing; "Name saved." and "Name removed." are a status.
28. **A row's button does nothing while a command is out, and is not disabled.** A disabled button could not take the keyboard's place back when the form closes. The form's own buttons are disabled, as the spec says.
29. **Pressing another row's button while a form is open** makes the one form that person's, with the field started from their name.
30. **The form is drawn only while the list holds the person it is for**, and only for a person the signed-in person may name; the current name is the list's at the time of the press, not the name the form was opened with.
31. **"No name set" is drawn quiet**, in `--muted`, in a `span.staff-no-name`: plain words, no pill.
32. **Four helpers of the page tests take the email into a constant.** They were written on one line, which a fifth property makes longer than the formatter allows.
33. **The form has no name of its own.** An `aria-labelledby` to its heading "Name for …" would make a second thing on the page whose name holds "Name", which a browser test that finds the field by its label would trip over, as monthly list rule 6 tells of the Board packets page.
34. **The icon of the ninth link** is two people, a head and shoulders each, drawn with one `circle` and two `path`s in the shared `Icon`.

### The pages that show a person (part 5)

35. **A staff member whose row is gone still reads "an agent" on an answer sheet**: the spec says the line reads "the system" or "an agent" where there is no label, as today, and today's line does the same for an email of null.
36. **"The name `email` of a person" is read by the scan as four forms of code**: a property read, a read by the name as a text, a binding, and a name taken out of a thing. A key that is given a value is none. By those forms nine files name it, the files part 5 lists.
37. **`actor_email` is looked for in code and in comments alike**, and the pages' words for an actor as texts between quotes, in any case, in every source.

### The world's names and the demo (parts 6 and 7)

38. **`build` raises for a staff key the table lacks before anything is written**, with the key in the reason, so `build_staff_names` exits 1 and writes no file for such a world.
39. **The hash is pinned by scale and not by seed.** The staff's keys are the scale's, so the file is the same for every seed, and the spec says "exits 1 when the folder holds the full scale and the hash differs". For another scale the command prints that no hash is pinned for it.
40. **What `build_staff_names` prints**: the file with how many names it holds and how many staff members the world has, and the hash, and no line of the file, as `build_vendor_records` prints counts and no row.
41. **What `verify_staff_names` holds beyond the spec's sentence.** It reads every staff member of `world.json` by the id `id-map.json` gives the key, lists every problem with their number first, and does not hold the file to `world.json` again: that is the load's refusal.
42. **The report's `staff` holds the id the command's result gave**, which is the id of `id-map.json` where the command was carried out.
43. **The agents' three demo tests count the names' commands in line**, from the file's lines. `vendor_record_commands` lives in `server/vendors/tests/support.py`, which the spec lists as not changed.
44. **A staff member with no name, for the tests at small scale.** The small scale's two staff members both have a name in the table. The test of N1-17 adds the full scale's read-only member to the copy of `world.json` before it is loaded, and the test of N1-19 puts the small scale in place with that member added for the length of the test. `server/world/params.py` is not changed.
45. **One test more**, `test_load_staff_names_stops_at_a_name_that_is_refused`: the case the spec's part 7 says is not guarded against, an agent that holds one of the names.
46. **In `scripts/check_prod.sh` the reading holds three things**: ten staff members of whom nine hold a name; the read-only member's email with no name; and that the file has nine lines, none for `staff-readonly`.
47. **`docs/hosting/railway.md` names the two steps in both paragraphs that say what the demo gained**, since the spec's "the paragraph that says what the demo gained" fits both.
48. **The made-up names of the tests' visitor** are "Jordan Ellery", "Avery Quillfeather", "Avery Quill", "Dana Whitcomb" and "Morgan Ellory", each written for these tests.

### The Audit log's readings (part 8)

49. **A day is `IsoDate` of `server/actions/registry.py`**, the type the ledger's and the vendors' readings take a day by: a text that is `YYYY-MM-DD` and a day. A bare `datetime.date` would let a number of seconds be read as a day.
50. **`actor_id` without a type that has ids is refused in the handler**, at `["query", "actor_id"]`, as a cursor that does not decode is refused there. Nothing is read before it.
51. **An empty `actor_type`, `actor_id`, `from_day` or `to_day` answers 422**, as an empty `outcome` does today. The page sends nothing for an empty field.
52. **The two ends of a day** are that day at `time.min` and at `time.max`, in UTC, with `>=` and `<=`: `time.max` is 23:59:59.999999, the last moment a stored time can hold, and no day is added to.
53. **The log's actors have a type of their own, `AuditActorOut`**, and not `ActorOut`: an actor of the filter always has a label, where `ActorOut.label` is a staff member's alone. `ActorType` is one alias for the three types.
54. **`logged_actors()`**, which `GET /api/audit/actors` returns, so that the reading's three statements can be counted apart from the request's own.
55. **The labels of the log's actors are `actor_labels`' own.** Each distinct pair is handed to it as a small value with the three names it asks, under an id that is its place among the pairs read, so that two pairs of different types that hold one `actor_id` stay apart.
56. **The order of the log's actors**: by type, then the label in lower case, as `GET /api/staff` orders, then the actor's id as text, worked out in Python after the labels are.
57. **`actor_email` is read for every page**, a page of no staff member included: `actor_emails` then sends no statement, by its own rule.

### The Audit log's page and the file (part 9)

58. **One class gives the five fields their height, `log-field`**, with the value `.vendor-field` has, on the two lists that were there too (look rule 15).
59. **The line "Making the file…" has a class of its own, `file-note`**, 13px in `--muted` with no margin, and is a status: `.status` has a padding that would make the row jump, and no rule may name `.table-tools`.
60. **The line past the limit is an alert**, as "Could not make the file." is: in both nothing was handed over. Its number is written from the constant.
61. **The value of a choice of Actor** is the actor's type and id, and `system` for the system, so that two actors of one label are two choices. The request is built from the actor the reading sent, never from the choice's text.
62. **The row of the button is drawn anew when a filter changes**, so that a file being made for the filters before is given up and a line of a failure does not outlast the filters it was said of. A press asks with the filters as they stood at the press, so no file of mixed filters can be made.
63. **A space stands between the label and the address** in the cell **Actor**, as one stands between a command's phrase and its name.
64. **The requests of a file are the page's own calls of the reading**, not kept by the query client: a file is asked afresh each press.
65. **`associationText` and `addressUnder` are functions of `AuditLog.tsx`** that `reportCsv.ts` imports, so that "Company" and the rule for the second line are written once.
66. **The fields of a day carry `min` 0001-01-01 and `max` 9999-12-31**, as every other day's field of the staff pages does.
67. **The key of the list's reading** gains the four values sent, each an empty text where nothing is sent. A text in a day's field that is no day changes no key and asks nothing.
68. **An entry that holds no `actor_email` at all** reads as an entry with a null one: the label alone on the page, and an empty field in a file.
69. **The two lines of the log are quiet**, 13px in `--muted`, at a measure of 46rem, as the Staff page's line is.

### Each agent's record (part 10)

70. **A coding's proposal is counted by its status whatever the coding's outcome**, and a coding under `needs_person` by its outcome. The two do not meet: a coding that needs a person names no proposal.
71. **`answers_changed` compares by question**, so the order of a list changes nothing, and a question more or fewer is a change.
72. **The close's steps are one raw statement**, `jsonb_array_elements` over the steps' list joined to `proposal`, grouped by status, run as `server/work/items.py` runs its own. The ORM has no join through a list of a JSON column.
73. **`server/agents/api.py` imports the three other runners for their `AGENT_NAME`.** It imported the report's already; none of the four imports the API file.
74. **The types of the reading** are `AgentRecordOut` and `AgentRecordsOut`, and each item always holds nine names; the three that can be null are a whole number or null.
75. **The second of the questionnaires' statements is sent whatever the first found.** The spec says "at most six" and "the number is the same … for three rows and for three hundred". Sent only where a proposal is rejected, the reading would send five in one company and six in another.

### The cards (part 11)

76. **The records are asked directly under the runs, in `RunList`**, under the key `["agent-records"]`.
77. **`AGENT_RECORD` is typed by the seven names written out.** The generated schema did not hold the records' answer when it was written, and the type check asks for no change since: the page takes the names of the counts from the table itself, each of which is a name of the answer's item, or the page would not compile.
78. **With cards and no run**, the cards and both headings stand above "No agent has run yet.": a company's agents have cards before any has run.
79. **A card is a region named by its agent**, so that the browser file finds a card by "Close agent", as N1-43 says.
80. **The counts are a `dl`**, each count a `div` of a `dt` and a `dd`, and no table. The two rows set in are `div.agent-count.part`. A number is written as it came, digits alone.
81. **The line of a failed reading** stands in the cards' place, directly after the title, with **Try again** inside it, as the runs' own failure is drawn.
82. **The board report agent's second line takes "Rejected" from the table of words**, so that a count's word is written once.
83. **The table of the runs moved, unchanged, into a component of its own, `Runs`**, drawn under the cards, so that the list no longer returns early while the runs load and the cards are drawn as soon as the records arrive.
84. **A kind the page does not know** has no line and no second line, and every count the answer holds for it that is a number has its row.
85. **The agent's name has a class, `agent-name`**: a rule on `h3` drew the linter's warning of a selector weaker than one before it.
86. **The heading "Runs" is drawn only with the cards.** While the records are on their way, when they failed and with no item the page has no heading of level 2 and reads as it read.

### The style sheet and the words (parts 12 and 13)

87. **The cards stand side by side or one under another by the grid alone**, a column of at least 15rem and never wider than the row, so no rule was added to a block for a small window.
88. **The piece's rules of the style sheet are held by their exact list**, as `b1`'s test holds its own: a rule added later that names a class of the piece brings the list to it. The new test asks the four digests, the selectors that scroll and the two rules of `.table-tools` again, so that N1-38 is shown by the one test it names.
89. **The three pages of two zones stand in a list of their own** in `words.test.tsx`, with texts of their own, since the file's own list is held to its names and its times by a test rule 4 does not name. A page that drew nothing of the piece would otherwise pass by having no day.

### The tests

90. **How the test reads the class.** One regular expression finds the one class in the migration's text, a second holds its body to escapes and hyphens and nothing else, and each escape's digits are read as a number. The class has 31 ranges.
91. **N1-1 sweeps the database's reading of the class**: one statement asks the database, for every character a text of it can hold, whether it matches the class, and holds the answer to the ranges read from the migration's text. And for each character of the class it tries, the test asks the database the other rules of the check, so that a refusal is the class's.
92. **The fold is held idempotent for every letter, mark, number, sign and space of Unicode**, alone, before a letter and after one, beside the names the criterion lists.
93. **The escapes of the test files are in one block of constants** at each file's head, and a full-width text is worked out from each letter's number.
94. **"After the invoice agent has run"** in N1-6 is shown by making the agent's row as the runner makes it; no runner is run.
95. **Each test file of `server/accounts/tests/` that needs the world has its own `world` fixture**: that folder has no `conftest.py`, and the spec's list adds none.
96. **The test of N1-25 reads the schema from the server's own export**, not from the committed file, which the gate holds to that export.
97. **The test of N1-14 writes its entries by raw SQL, all of one command** whose thing reads no table, so that the pages it compares differ in what the criterion names and nothing else. Since break 36 it also reads the entries of `set_staff_name` its own calls leave, whose things do read the staff.
98. **N1-23's 430 entries hold 62 moments, seven at each but the last**, so that a page of 50 and a page of 200 each end inside a moment and the id's half of the cursor decides.
99. **N1-22 adds two entries to the criterion's four**: one long before both days, and one whose time is written at `+05:30`, so that a day is shown to be a day of UTC however the time was written.
100. **"A staff member whose row the test has taken away"** is one the test made, who carried a command out, and whose row is then deleted by raw SQL as the app role.
101. **The test of the records counts the rows again by itself**, one row at a time, with none of the reading's statements, before it makes rows and after; what one making adds is written out. So the fixture's rows are read and no number of them is written.
102. **"For one association and for thirty"** is shown with thirty new associations that each have a ledger and one coded email, on top of three makings of the rows of N1-34.
103. **In the test of N1-11 the fixture's rows count as the first admin's**, where the criterion asks for a packet, a questionnaire and an association each; everything else is made in the test. A proposal of `assign_staff` on Work is read as a twentieth name. What is left of an answer is searched answer by answer, so that a failure names the reading.
104. **The pages of two zones and the Audit log's page tests fill a day's field with a whole day**, as a browser's field hands one over.

### The browser files

105. **The helper gives a label for a regular expression itself**, so that a file that holds a label in a pattern does not escape it by hand, and gives the Audit log's cell **Actor** as one pattern that allows any white space or none between the label and the address.
106. **The helper throws** for an email the world does not hold, for a key named twice and for a key that is not in `world.json`, so that a wrong file fails a browser test at once and not as a wrong label.
107. **No new constant was added to a browser file that was there**: each named line asks the helper, so that the one line more a file gains is its import.
108. **The order of the Staff page is compared unit by unit** in the helper, not by a language's order: the server orders by the label in lower case as Python compares texts.
109. **The new browser file has six tests, not five.** "As `manager1@example.com`, one button" is a test of its own: a second sign-in in one page needs a sign-out, which is a POST, and N1-43 says the page sent nothing but the sign-ins.
110. **The file's bytes are written in the browser file from two things the test read**: the entries of `GET /api/audit` under the manager's filter, and the rows the page draws with everything loaded. The writer is the test's own.
111. **A day's filter is held to the first page the reading gives**, since the world's log of the day it was loaded on is many thousands of entries; the entries of `set_staff_name` are held as a set, not in an order.
112. **`83` and `84` are photographed whole**, as the four screens of the work in view are: on a telephone four cards are longer than the window.
113. **The helper's order of the Staff page is also held to the ten labels written out**, as the spec's "What the founder should see" writes them, so that a slip of the helper's own ordering is not passed by the page agreeing with it.

### The browser's runs

114. **The hidden heading of the Staff table is held by its own cell**: `.staff th:last-child { position: relative; }`. On a telephone the page went sideways once the world's names made the table wider than the window: the heading's words, hidden from sight, are `position: absolute` and were held by no ancestor, so the card that scrolls did not clip them. The other ways were to change `.visually-hidden`, a rule every page shares, which the spec keeps this piece from, or to take the heading's words away, which the spec asks for. One rule of the piece's own keeps the words inside the card.
115. **On a telephone the open form is held by its field and Cancel being wholly in the window**, not by its left edge at the window's: the form stands in the card, which a person has moved sideways to reach the row's button.
116. **The browser files were run again from a copy of the development database**, made as the owner role after the names' script and before the first browser file, as `i2`'s builder made one: a browser file that changes the world passes once for a database.
117. **Break 44 was shown without changing the `Makefile`**: two earlier browser files that hold a label were run on the fresh world before the names' script, which is the world the script would leave them if it stood after them.
118. **The browser's test of the file holds the address of the file's column to the text under the label of its row**, added after break 57 showed that it took the address from the entry alone.

### The join with `w1`

119. **The merge was joined while it stood open, by two copies of the session**, one for everything outside `web/` and one for everything under it, with `make types` between them and one merge commit at the end. The two halves share no file, and the screens' half needs the server's schema.
120. **`w1`'s own test of its step, `server/agents/tests/test_return_by_demo.py`, was brought to the join**, though it is in no list of this piece's spec and was in no conflict: it held the demo to 62 steps and its step to be the list's last, and would have failed when run. The coordinator's message asks for every count of the demo's steps at 64. It was brought as `w1` brought `v2`'s test when its step came after `v2`'s two: the test renamed for the step's new place, the step read at its place, and one assertion more that two steps follow it.
121. **In `test_load_demo.py` a constant more, `RETURN_BY_STEPS`, and two counts where one stood**, so that `w1`'s count of what follows the vendors' records and this piece's of what follows the questionnaire both hold, and neither is folded into the other.
122. **In `test_vendor_records_demo.py` `w1`'s shape of the list's test is kept**, with the count of what follows brought to three and this piece's assertion of its two steps kept as the list's last two.
123. **`scripts/check_prod.sh` is `main`'s whole**, with no step that takes the agents' app back, and this piece's lines are put into it. The step is not brought back: `main` took it out with `w1`.
124. **`load_demo` keeps `w1`'s clause on `--steps 61` and gains one more, on `--steps 62`**, what the demo held before its staff's names.
125. **In `docs/hosting/railway.md` this piece's line of the walk is the 17th**, after `main`'s 15th and 16th, and `w1`'s one step is given no words of gain beyond those `main` has.
126. **Where both pieces added a test at a file's end, this piece's stands before `w1`'s** in four files of the screens, the order the merge left, since no test of those files rests on it. In `web/e2e/zz-look.spec.ts` `w1`'s test stands first, as the spec asks, since `NAMES` runs in order; this piece's test was moved below it.
127. **In `web/src/styles.test.ts` each piece's one new test stands whole.** The merge had cut the two into six pieces laid through each other; `w1`'s lines were taken out of this piece's test and `w1`'s test written whole after it, and each block held to its own side byte for byte.
128. **The counts that merged by text to one change where two were meant were each brought to both**: 52 registered commands, 56 names and 112 phrases; 57 choices of **Action**; `8 + 57 + 1` choices of the page's lists. Each piece had raised the same number by the same amount, so the merge saw no conflict.
129. **`web/src/pages/Questionnaires.tsx` joins the files that may read `email` of a person in `names.test.ts`**, as the spec says the second to merge adds it, and in the place it left a narrower hold stands: that page reads `.email` once, of a lender's contact, binds the form's own field once, and reads who finalized by `finalized_by.label` and never by an address.
130. **This piece's new test in `web/src/states.test.ts` lists twenty tables of `STATES`**, with `w1`'s `due`; the count of the states is `w1`'s and is as `main` has it.
131. **The tables of edits in the progress file keep the lines of this branch before the join**, and one table under "The join" gives where each line stands on the joined branch, read from the joined branch's diff against `main`: a line's reason does not move with it.

## Consequences

- Whoever adds a place that shows a staff member reads the label through `audit_api.staff_labels` when the reading is asked, and adds its name to the test of N1-11.
- Whoever adds a class to one of this piece's three pages brings the exact list of the new test of the style sheet to it.
- Whoever adds a page to `PAGES` of `words.test.tsx` need not touch `NAMES_PAGES`; the two lists are read by one function.
- The reading of one finished email costs one statement more than it did; whoever comes to count it finds 12 where `i2`'s table says 11.
- A scale of the world that adds a staff member names them in `STAFF_NAMES` or says that they have none, or `build_staff_names` refuses the world.
- Whoever hides a table heading's words from sight, on a page whose table can be wider than a small window, holds them to their cell and holds the page's width in a browser file: no page test lays a page out.
- Whoever adds a step to the demo after this piece's two brings `w1`'s test of its step and this piece's `test_staff_names_demo.py` to it, as the join brought `w1`'s: each holds its step at its own place and counts what follows.
- Two pieces that each raise one count by the same amount merge by text to one raise: whoever joins two pieces reads every count of commands, phrases, steps and choices against both sides, in conflict or not.
- A choice of this log that a later part of the build changed is said in the progress file, which is the later of the two.
