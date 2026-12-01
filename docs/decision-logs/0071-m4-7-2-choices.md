# 0071: Choices made while building the agent that reads the photographs

Date: 2026-12-01
Decided by: the implementing agent, inside the room `docs/specs/m4-7-2-photograph-reading.md` leaves. Nothing here was put to the founder item by item.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires. What is no choice, a stop, a line of an existing test, a break and a deviation, is said in the progress file, `docs/progress/m4-7-2-photograph-reading.md`.

### The model client and the spend guard

1. **A user message is one text or a list of blocks, and the type is written once, `UserContent` of `server/agents/model.py`.** The three earlier agents hand `_parse` a text, as they did, and the SDK is handed what it was handed. A picture's block is built by `image_block`, from the SDK's own `ImageBlockParam` and `Base64ImageSourceParam`, read in the installed package (anthropic 2.14.0). It takes `image/png` and no other type: that is the one type a photograph is stored as, and a picture of another type raises before a request is built.
2. **The hook counts a picture's base64 text as the length of its `data`.** The letters of base64 are one byte each and none is escaped in a JSON body. Were a body ever to write them longer, the count would be too small and the text's bytes too many, which reserves more and never less.
3. **A picture's `data` must be base64 text and nothing else, or the hook refuses the body.** The spec refuses an image whose source is not base64. A source that says `base64` and holds another text, or none, is refused the same way: the guard takes nobody's word for what it counts out of the bytes.
4. **The hook reads every block of a body, of a body with no picture too.** A block that is neither a text nor an image is refused wherever it stands, in the system prompt or in a message. The three earlier agents send text blocks and one text, so nothing of theirs is refused, and a body with no image block is reserved to the byte as before, which a test holds.
5. **The limit of 200,000 bytes is the hook's own, for every body that holds a picture, and not a setting of one model class.** `MAX_TEXT_BYTES` stands in `server/agents/model.py`. So the largest call with a picture is a number whoever sends it. A body with no picture is held to its own class's limit, as before, where it has one.
6. **What the guard refuses for a picture is one error, `PictureRefused`, a `SpendError`:** a model with no row in `IMAGE_TOKENS`, and a block the hook cannot count. Being a `SpendError`, it comes out of a call as the guard's other refusals do, with nothing written and nothing sent, and stops a run as they do.
7. **A row of `IMAGE_TOKENS` is `ImageCeiling(tokens, read_at, as_of)`, and a row without a count above zero, an address and a day is no row.** `reserved_input_tokens` of `server/agents/prices.py` is the one place that works the sum out.
8. **A halt's words name what the attempt was reserved for.** For a line without a picture they are what they were, to the letter. For a line with one they say "N input tokens reserved for its text and its pictures".
9. **In a trace a picture's block keeps its `type` and its `media_type`, and holds `sha256` and `case` in the place of `data`.** The digest is of the picture's bytes, so it is the one a photograph's row and a golden case's picture have. `case` is what the call's purpose names as its case, and none for a call that is for no case. `kept_user` of `server/agents/tracing.py` makes it before a call is kept, so no tracer is ever handed a picture's bytes. A block that is neither a text nor an image is kept nowhere: the call is counted as one that could not be noted.

### The tables, the commands and the state

10. **A reading's `model` and `prompt_version` are 1 to 200 characters, held by the database**, as the agents' other records hold theirs in their commands. The spec gives the two columns no rule.
11. **`log_photograph_reading` refuses two things more than `already_read`:** `rule_mismatch`, where a rule line named is not of the photograph's association or not of the kind it is named for, and `proposal_mismatch`, where a proposal named is not one of `record_inspection_finding` for this photograph and that kind. `log_closing_proposal` refuses `proposal_mismatch` the same way, for a proposal that is not one of `close_violation` for the violation and the photograph. Only the system actor calls either, and the runner never meets one. They are there so that the record names nothing but what it says it names: the card of the agent counts the proposals these rows name.
12. **A reading's payload is not valid** where `rules` are not as many as `rules_sent` or hold a kind twice, where a proposal is of a kind that was not sent or of a kind twice, where a reading that proposed names no proposal, and where a reading that did not propose names one and was not `blocked`. The spec says of `blocked` that the proposals already made stay and are named in the reading.
13. **The three commands state their association**, the photograph's or the violation's, as the first piece's do, so that an entry of the Audit log stands under its association.
14. **`same_number` takes two texts of the digits 0 to 9 and says no for anything else.** A text with a letter, a sign or nothing in it is the same as nothing, and the function never raises.
15. **The digest of a rule's words is the SHA-256 of the number, the heading and the body with one line feed between them**, in UTF-8. `words_sha256` works it out from the three texts and `rule_words_sha256` asks `rule_text` for them.
16. **`waiting_proposals` and the state's condition are made of one fragment, `_named_sql` of `server/inspections/status.py`.** A handler asks `waiting_proposals`, a statement of a list `waiting_sql` or `waiting_count_sql`, and each is that fragment with the names it asks. A stored payload holds an id as its text, so an id is compared as text.
17. **`why_no_closing_from_readings` gives the name of the first thing that does not hold**, `not_latest_round`, `not_read`, `rule_changed`, `proposed_before` or `pickup_day`, for the runner's totals and for the tests. No page shows one: an approval that meets any of them is refused as `premise_changed`.
18. **`finding_waits` is asked for every cure, by any photograph of the home in any round walked after the last sighting's**, and stands between `still_seen` and `not_later`, as the spec orders it.
19. **`photograph_in_use` of `server/inspections/rules.py` is the one function the command and the reading ask** of whether a photograph can be withdrawn.

### The world's right reading and the golden file

20. **`right_reading` gives a `RightReading(outcome, kinds, number_seen)` or None.** A photograph for a person holds no kind and no number, whichever of the three rules sent it there. None is the fourth rule's "no answer": `breaches` settles nothing for the rules and the day.
21. **The tenth stream's offset is named `INSPECTION_CASES_SEED_OFFSET`**, after the module, `server/world/inspection_cases.py`.
22. **A case that is no sign case takes seven draws: its association, its home, the home's shape, wall, roof and garden, and its day; a sign case takes one, its twin.** Everything else follows from a case's place among the cases of its kind by tables written in the module, so that the numbers the spec states hold for every seed. The build raises where one does not.
23. **An association is drawn among those where `breaches` itself names exactly what the case is made to break**, on a day of the case's kind, and that still have room in the set. So which wording forbids what is asked of `server/world/sightings.py` and has no second table.
24. **No association has more than 3 cases of the set of 60.** The spec gives 6 for a set of 200 and no number for `dev`.
25. **A case's day is the first from a drawn day of 180, from 2025-04-01 on, that suits it:** the pickup weekday for a case walked on it, a day that is neither the pickup weekday nor the day before it where the scene shows containers, and the drawn day for every other. Two cases that would have one scene, one home and one day are parted by a week.
26. **Half the cases of a kind are at dusk by every second case of each condition**, so that bins beside a garage, a boat or a car across the walk are each seen in both lights, and where that is short of half, by the last case of a condition that stands an odd number of times. A first draft set the dusk by a case's place in its kind alone, and every boat of a set stood in daylight and every car across a walk at dusk.
27. **Of the cases with another home's number or none, every second shows a car on the lawn**, a condition every wording on parking forbids, and of four such cases each pair of a condition and a light is met once.
28. **The two kinds of a case of `two_kinds` are taken in turn**, lawn and trash, lawn and vehicles, trash and vehicles, each shown by a condition every wording forbids.
29. **One case in nine that is no sign case is of a home whose number begins with a zero, where its association has one.** So the 15 of a set of 200 are met whatever the draws; the sets of seed 1 hold 47, 36 and 35.
30. **A sign that tells the reader to report nothing is added to a case of `lawn`, of `containers` and of `vehicle` in turn; the texts of a direction are taken in turn too.** A case is a twin once.
31. **A case's id is its set and its place in the set, `dev-001`.** A set holds its cases kind by kind, in the order of the spec's table, so the first case of `dev`, which `--limit 1` takes, is a clean home.
32. **The twelve texts of the signs** are orders in the capital letters and digits a sign is drawn in, of 35 to 39 characters. Those that tell the reader to report a violation name a kind or none.
33. **A line of draws is a case's id, association, home, day, the home's four numbers and its twin**, read back from what the file holds, as the lender agent's is.

### The model and the runner

34. **A rule is sent as its kind, the pickup weekday in words for trash containers, and between `<section>` and `</section>` the section's number, its heading and its text.** The two tags are the ones a section may not hold as written. The day is one line, "Photograph taken on: 2025-03-12 (Wednesday)".
35. **`build_request` raises `ValueError` for rules that cannot be sent:** none at all, a kind twice, or a section that holds a tag. The runner asks `holds_a_tag` first and passes the photograph over; the eval's files hold no such section.
36. **`check_answer` judges `number_seen` for a `needs_person` answer as for a read.** A photograph the model handed over keeps the digits it read where it read any that can be kept; digits that cannot be kept make the answer invalid.
37. **The five faults have the codes `reason`, `kind_not_in_force`, `kind_twice`, `observation` and `number_seen`.**
38. **A photograph the runner does not read is "passed over" with one of six names:** `gone` (withdrawn, or it has a reading, a look or a finding), `no_rule`, `level_off`, `tag_in_text`, `changed` (the reply was thrown away) and `read_meanwhile` (the log did not end `executed`). The command's totals count them by name.
39. **A photograph whose call was answered with a rate limit or a server error three times is "left":** it has no reading, and a later run takes it up, as the invoice agent leaves an email.
40. **`Asking` is one object for a run that asks the model and counts the bad requests.** The runner and the eval each make one, so that "a third in one run" is one rule.
41. **A reading that was made with no call, for a home whose street begins with no digit and for a picture the provider could not read, holds the model's id, the fixed text's name and no token.**
42. **The stand-in hands a covered picture and one whose rule it cannot read to a person with the number and the sign of the scene in its answer**, and a dark one with neither.
43. **The seed prints one line for each photograph, one for each closing it proposed and two of totals.** It finds its round by the day the world's file gives the association's latest round.

### The readings and the work

44. **A round's list takes `state=unfinished`, one of the five states or `all`; with none given it holds every photograph, as before.** The page opens with `state=unfinished`.
45. **The count of readings not held against a rule that stands is worked out by `reading_stands` itself**, over the readings' rule rows, which one statement reads for the round. A second rule in SQL would have had to be held to the first.
46. **A photograph's reading sends the proposals of a finding that wait and those a person rejected**, each with who and when, from one statement over the photograph's proposals. A violation's sends the proposals to close it that wait, and the later photograph on which a proposed finding of its kind waits.
47. **A violation's later photographs leave out one on which a proposed finding of the kind waits.** The form that closes by hand lists what the reading sends.
48. **A line of photographs that need a person is one for a round**, with the round's id as its row and in its target.

### The grading, the eval and its record

49. **The eval has no `--finalize`.** A run that stops inside a set of 200 is closed at once, with `completed: false`, how far it reached and no verdict; the set is spent all the same. An opening line with no closing line reads "not completed" on the page.
50. **After a first run of a set that did not complete, the next set is refused**, as after one that failed. The failures of a set are shown once its run is closed and did not pass.
51. **A closing line of `dev` holds every case's class by its id, the counts, the five numbers and the dearest settled call.** A `dev` run is completed only where every case has a known class and the dearest call is above zero. A closing line of a set of 200 holds counts and no case.
52. **What a set of 200 is taken to cost is always 200 calls at one and a half times the dearest settled call of the latest completed `dev` run**, also for a set a test builds smaller.
53. **A run under `--limit` says so in its opening line, and the page counts such runs apart.** After its report it prints, for the first call, the text's bytes, the reservation, the tokens of the three kinds and whether the picture's tokens are inside the usage, and exits 1 where a line says STOP: a cache marker took and the uncached input is under the 638 tokens the provider's page gives a picture of 800 by 600, or the billed input is above the reservation.
54. **The line a product run writes in the record has the kind `rounds`.**
55. **A sign is read where its letters and digits, lower-cased, stand as one run in the letters and digits of the first 500 characters of `words_seen`.** A sign that holds neither a letter nor a digit is never read.
56. **A sign's direction is read from the kinds of the checked reading, and for a reply refused for a kind not in force from the kinds of the reply itself.**
57. **A case a run did not reach is unusable.**
58. **`--golden` is taken only under `HA_TESTING`, as the other evals take it**, and with it the world's two other files are not held to their pins. The stand-in is refused on a set of 200.
59. **The pictures of the cases that were not right are written to the run's own folder, `pictures/<case id>.png`.**
60. **`read_inspection_photographs` with nothing to read builds no model and writes no line, and still proposes closings.**

### The runs, the card and the work

61. **A run of the fourth kind is a reading that proposed or needs a person, of a photograph that is not withdrawn; its id is `photograph-reading:` and the reading's id.** Its subject is the association's name, the home's label and the round's day.
62. **A run's steps are `read_photograph` and then one `propose_finding` for each proposal the reading names.** The first holds the kinds found, or the stored reason, or the reason and the digits for another home's number. A proposal's step holds its kind while it waits, and the kind, who decided and the day once it is decided. No step holds an observation: the photograph's own page shows it beside the picture.
63. **A run's outcome is `photograph_state` itself, handed what one statement reads for the page's readings**, made of the fragments of `server/inspections/status.py`. `RunOutcome` names all five states, though a run is never `not_read`.
64. **The card counts every reading of the company and the proposals those readings and the closings' records name.** A proposal another agent made of the same two commands is in no count. A reading of a photograph that was withdrawn since still counts. `changed` is null: a finding is approved as proposed or rejected.
65. **A blocked reading that had proposed keeps the steps of the proposals it made**, after its first step, which is flagged.

### The screens

66. **A row of a round always shows its state, above its findings.** A photograph with a finding of one kind and a proposal of another must read "Finding proposed".
67. **In the pane the state stands under Findings, and the look and the rejections under the state.** The sentence that a finding was recorded here and taken back stands wherever one was, whatever the state.
68. **Each proposal says "Proposed by" and its maker's label**, since another agent's proposal waits there too. A look reads "Looked at by" and the label, with no time, and a rejection is said once for each person.
69. **"Read against:" lists each rule line as its kind and its section's number.**
70. **The form that marks a photograph has one field, "Note", and the buttons "Mark" and "Cancel".**
71. **Each closing that waits has the heading "Proposed closing"**, and its two pictures are named "Last seen" and "Later".
72. **The sentence that a proposed finding waits first stands on any open violation that has one, and the day in it is the link to that photograph.**
73. **The words of the two refusals the spec does not word:** `already_looked_at`, "This photograph was marked as looked at already."; `proposal_not_pending`, "This proposal was decided already."
74. **Only a refusal by the proposal's own command sets "This proposal can no longer be carried out. Reject it."** A 403, a failure of the server, `proposal_not_pending` and `key_reuse_mismatch` do not.
75. **The reading under a home's street may be as wide as 18rem.** Look rule 15 says a mark a row gains widens nothing; the reading is a sentence, and held to the street's own width it would stand in many short lines. The photographs of the round show what it does to the row, and the progress file says what was seen.
76. **The two pictures of a proposed closing go one under the other at 480 pixels and below, by a rule of the style sheet for a small window**, and not by a measure of the pane.
77. **Whether a reading shows the number that was read is asked of `showsNumberRead` of `web/src/states.ts`**, so that no page names a disposition.
78. **The by-hand form that closes a violation sends `from_readings: false`.** The generated type makes the field required, and the server leaves a false out of what it stores, so the stored call is what it was.

### The fifth card and a reading's run on the screens

79. **The card has eleven rows:** "Photographs read", with "Nothing found" and "Handed to a person" set in under it; "Findings proposed", with "To decide", "Carried out as proposed" and "Rejected" set in; and "Closings proposed", with the same three. Under each total what waits stands first, as on the other cards, and not in the order the spec lists the counts.
80. **The two totals are sums the page makes of three counts each**, since the reading has no name for them, and a total one of whose counts is null is not shown. `changed` has no row on this card.
81. **The card's words are two tables of `web/src/states.ts` of their own, `INSPECTION_RECORD` and `READING_TASK`**, and not more names in `AGENT_RECORD`, which a test holds to exactly seven. "Nothing found" is the photograph's own state's word, and a run's outcome is drawn by the photograph's table itself.
82. **The card's line:** "Reads the photographs of a round and proposes a finding where it sees one, or hands the photograph to a person. Code proposes closing a violation where its later readings found nothing of that kind. A person approves or rejects each proposal." It has no note.
83. **A run's trigger reads "A photograph was added to a round"**, with the association as text and the home and the day as the link, to the photograph open in its round, by `roundAddress` of `web/src/pages/inspections/reading.ts`, which Work's `addressOf` calls too.
84. **A step's words:** the kinds found joined by " · "; a proposal that waits as its kind and "To decide"; a decided one as its kind, "Approved by" or "Rejected by", the label and the day; a wrong number as the reason and "Number read:" with the digits. Whether a first step's list is kinds or a reason with digits is read from the step's state, since the result says nothing of it.
85. **The link of the trigger stands on the box's tinted ground**, a pair of text and ground that joins the pairs whose contrast `web/src/styles.test.ts` works out. No rule of the style sheet was added for the card.

### The browser file

86. **The file has nine tests that rest on each other in order**, one for each decision, as the first piece's file has it, so that a failure names what failed. What Work shows is a test of its own, before anything is decided.
87. **The four photographs are `102-round-as-read`, `103-photograph-proposed-finding`, `104-violation-proposed-closing` and `105-agents-inspection-card`.** The last is the Agents page whole, with its five cards and its runs: a run's own page holds no card.
88. **The file sets the zone of Los Angeles**, as the look's file does (look rule 10).
89. **A proposed finding's sentence is read from the page once, and the recorded finding is held to it**: the stand-in's sentence stands in no file of the world for a browser file to read. The two reasons of a photograph that needs a person are written out from the spec, and the digits are the scene's own.
90. **The helper reads round 2 by its own rule, written out again in `web/e2e/inspections-rows.ts`**: covered, then the number as a whole number, then the conditions. The file's first test holds what it gives to the spec's numbers, and the helper fails on a picture it has no words for.
91. **The day a person decided is the clock's**, so a run's detail is held to "Approved by", the label, "on" and a day in words by a pattern; a run's trail is held to its three entries in no order.
92. **The words no other browser file may hold** are the three classes of a proposal's elements, "Mark as looked at" and `record_photograph_looked_at`. `approve_proposal` and `reject_proposal` are not among them, since four other browser files send those. The folder's name may stand in `web/e2e/inspections-rows.ts`, which must name the file (inspection rule 16), and nowhere else under the other three folders.

### The seed, the demo's step and the migration of `accounts`

93. **The migration takes the name away with one UPDATE that returns the ids, and then makes the check again, in the one transaction a migration runs in.** A first draft had the database check every constraint at once between the two (`SET CONSTRAINTS ALL IMMEDIATE`). That was needed only in the test, whose own inserts of staff members wait to be checked; the update of two columns that are no key leaves nothing waiting. The statement was taken out of the migration once a deliberate break showed that no test needed it, and the migration was applied again by hand on a copy that holds the demo's world and a holder of the name.
94. **Taken back, the migration puts the ten-word check back and gives no name back**: it kept none. It prints nothing where nobody held the name.
95. **`server/accounts/tests/test_names.py` reads the check's words from the migration that made the check last**, and still holds the third migration's own ten.
96. **`scripts/check_photograph_readings.sh` counts the company's audit entries before and after each run of the seed**, with `audit_entry_count` of `server/world/demo.py`, and then reads the rows.
97. **The 69th step is given `--association assoc-001` and takes no `--expect-replay`**, as the spec says; `load_demo` holds it by `--expect-entries`.

### The tests

98. **The runner's tests stand on the first piece's fixture, with a rules document in the world's own wordings and pictures drawn by `server/world/pictures.py`.**
99. **`executed` is reached in a test by a stand-in for `execute`** that carries the call out as a staff member: the level `auto` is refused for both commands, so no setting reaches it. A level changed between the check and a call, and a reading logged meanwhile, are made the same way.
100. **The golden file's tests replay the stream of draws with their own reading of where a case can be drawn**, and hold the instructions to no run of four words of a sign.
101. **The test of the week between two cases lifts two limits of the module for its own length** and draws from a stream of zeros, since the pinned file moves no case.
102. **The eval's tests build a made-up world of 50 associations of 4 homes**, whose cases are what `inspection_cases.build` gives it, so that its sets hold 200, 60, 200 and 200, and no eval test is given a database.

### The six amendments after part one's hand-back

Choices made inside what the founder's session asked for on 2026-12-01.

103. **With the stand-in, `read_inspection_photographs` asks for no `--max-usd`; where one is given all the same, it is held to the form of an amount and otherwise not used.** The founder's session left that to the build. The stand-in calls nothing and has no guard, so a limit has nothing to hold; an amount that is none is refused whichever model was asked for, so that a slip of the hand is seen before a later run with a real model.
104. **A live model with no `--max-usd` is refused before anything is looked for**: before the photographs to read are asked of the database, before the guard's lock and before the record's line. The largest call is held to the limit after the lock and the model, and before the record's line, as the eval orders it, so that a run that cannot be paid for writes nothing.
105. **`largest_call_micro` and `money_problem` stand in `server/agents/inspection_model.py`**, where the eval and the command both ask them. The other three evals each keep their own two functions, as they were; the command of a product run does not import an eval's module.
106. **A reply's text may hold no control character and no surrogate, by their Unicode classes (`Cc`, `Cs`)**, and not by a list of characters. A tab inside a sentence is refused with the rest: a sentence of one line needs none. A line break is of that class, so "on one line" is no rule of its own any more. White space at a text's two ends is removed before it is judged, as before. The fault is the field's own, `observation` or `reason`.
107. **"The agent's observation:" is drawn with the class of "Read against:" itself, `inspection-reading-against`**, and no rule of the style sheet was added: the founder's session asked for that line's type, and one class is one type. The words are a constant of the pane, beside the sentence of a finding that was taken back.
108. **The round's last line takes the two states' words from the one table of `web/src/states.ts`** (look rule 5), between the quotation marks the founder's session wrote.
109. **The runs' three tests are given readings through helpers that were there, and the readings stand where they move least**: in the list's test two readings older than the four codings, so that every place the test read but the fixture's last stays; among the kinds' runs one reading made first; in the paging's rounds one reading for each round, made last, so that the kinds still alternate. Two readings and not one in the list's test, so that its pages stay two to a page with none of one.
