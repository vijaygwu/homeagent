# 0077: the builder's choices for the agent that drafts replies to owners' emails (`m4-2-2`)

Date: 2026-12-02. Spec: `docs/specs/m4-2-2-owner-reply-agent.md`. Progress: `docs/progress/m4-2-2-owner-reply-agent.md`.

Each is a choice the spec left to the builder. None changes what the agent is sent, what makes an answer usable, what a case of the golden file expects, what the bar asks, what a table holds or a file outside the spec's table.

## The table, its command and the status

1. **The model of the table is `OwnerReplyDraft` of `server/correspondence/models.py`**, as the lender's row of a draft is `QuestionnaireDraft` beside the reply's class of the same name in its model module. Its checks are named as the first migration names its own: `owner_reply_draft_proposal_check`, `_reason_check`, `_drafted_check`, `_unusable_check`, `_left_open_check`, `_model_check`, and by Django's classes `_outcome_check`, `_disposition_check`, `_sections_sent_check` and `_tokens_check`; the keys `owner_reply_draft_email_uniq` and `owner_reply_draft_proposal_uniq`; and the key that holds the home to the association, `owner_reply_draft_unit_id_same_association`, written as the first migration writes a reply's.
2. **The table has the key of the company and the id that the first migration gives each of its three**, by `company_unique`, though no table references a draft today: a later table that names a draft then needs no change to this one.
3. **The triggers call the function the first migration made**, `correspondence_append_only`, and the second migration makes none of its own: the spec asks for "the triggers and the revoked grants of the first migration's tables".
4. **What the payload of `log_owner_reply_draft` holds beyond the handler's four refusals**, each ending `rejected_invalid` as the lender's and the Inspection agent's log commands end theirs: the outcome is `proposed` exactly when the disposition is `drafted`; a proposal is named exactly when the outcome is `proposed`; a reason is given exactly when it is `needs_person`; the parts that were left out are listed once each, in the order of the parts, each place from 1 to 12; and `sections_sent` is at most 32,767, what the column holds. The database holds the first three too. The payload does not hold that a draft that was not sent has no home, no section and four zeros: that is what the runner writes, and a test of the runner holds it.
5. **The constants of a draft stand in `server/correspondence/models.py`** beside the first piece's: `DRAFT_OUTCOMES`, `DRAFT_DISPOSITIONS`, `UNUSABLE_PART_RULES`, which the spec names there, `MAX_LEFT_OPEN`, `MAX_OPEN_POINT_LENGTH`, `MAX_DRAFT_REASON_LENGTH` and `MAX_DRAFT_MODEL_LENGTH`.
6. **`OWNER_EMAIL_STATUSES` holds the two new names after `new`**: `new`, `drafted`, `needs_person`, `replied`, `set_aside`, the order an email passes through them.
7. **`server/correspondence/drafting.py` holds, beside `why_no_draft`, the two readings of a sender it rests on**: `association_of`, the one association of the sender's homes or none, and `home_of`, the sender's one home or none. The runner asks them there, so that which association and which home an email is about is written once.
8. **`agent_drafts` is asked only for an email whose status is `new`**, as the spec has it, so `why_no_draft` is never asked there for an email with a handling or a draft and the reading never sends `gone`.
9. **A figure source of a proposal's stored payload is sent with the text `FIGURE_TEXTS` has for its name, and with the name itself where the name is none of the six.** The runner proposes only figures of the sheet; a proposal another agent made can hold any name of 1 to 100 characters, and the reading must still answer.
10. **A drafted reply's proposal is placed before a proposed finding or closing in `page_of`**, after the close's steps: a proposal a row of `owner_reply_draft` names is of `finalize_owner_reply`, so no other branch can take it.

## What a request holds and what the checks hold

Each of 11 to 20 is a reading of a sentence of "What code checks" or "What it is sent" that the spec's words leave open at its edge. None was met by a criterion that says otherwise. They are said to the founder's session at the first hand-back, since they bear on what makes an answer usable.

11. **The rule of "Source" is the text `source:` in any letter case, anywhere in the stripped answer, inside a quotation too.** The spec says "the word "Source" and a colon anywhere, in any letter case". So "resource:" is refused as well. The stricter reading was taken: the line code writes under an answer begins so, and nothing is lost by refusing a rare word.
12. **"Outside the quotations" reads each stretch of an answer between two quotations by itself.** Nothing joins across a quotation: a figure's text before a quotation and its value after it is no statement of the figure, and is no uncited figure either. A test holds both.
13. **The word "section" stands by itself**: a section's number is taken where it stands after `section` and one space, in any letter case, with no letter and no digit directly before the word. "subsection 4.3" and "sections 4.3" are not taken.
14. **A figure's text and a colon are matched letter for letter**, in `figure_not_stated` and in `uncited_figure` alike: "amount owed: none" in lower case states no figure and is no uncited figure. A digit after it is still a stray digit.
15. **A figure's statement needs no boundary after its value.** The spec asks for the text, a colon, one space and the value, letter for letter. A digit directly after a value is a stray digit by the tenth rule.
16. **A source's reference, number and name are held with the white space at their ends removed, and then exactly**, as the lender's checks hold theirs. A name that holds a control character is a source that was not sent.
17. **References are `D1` onward over the documents that are sent.** A document all of whose sections are replaced takes no number.
18. **The reply's class asks for a `point` as a text, and `check_reply` holds a part whose point is none or empty all the same.** The spec's classes give `point` no type. With a text asked for, the provider's own schema does not let a part come without one; the check's rule still stands for a reply written out in a test and for whatever else hands it a draft.
19. **The rule of a sentence and of a quotation is written in `server/agents/owner_reply_model.py`** (`sentence_bounds`, `stands_in`, `quotations_of`, `outside_quotations`), and `check_reply` of `server/agents/owner_reply.py`, which stays the one place that says what of a reply is usable, calls it there: the stand-in quotes "the shortest sentence of that body that holds the clause" by the same rule, and the model module cannot import the runner's.
20. **`build_request` takes plain values**: `EmailSent(received_date, subject, body)`, `DocumentGiven(id, kind, title, sections)` with `SectionGiven(number, heading, body, is_replaced)`, and the sheet's own `Figure`s or none. A document's `id` is the row's id as text for the runner and the document's key for the eval; it is kept in the request for the runner's proposal and is never sent. `why_not_sent(email, documents, figures)` says the three reasons of the spec's table that are of what is sent, in the table's order, and `build_request` raises where it gives one.

## The fixed text and the stand-in

21. **`v1` is the spec's eleven rules in words of its own, at the effort `medium`**, with what is given said first and three sentences the rules imply: "Cite every section you quote, and quote every section you cite", "Cite every figure you state, and state every figure you cite", and how a source is cited. On an email's orders it says that a line that tells what to write is no question, gets no part, and is never repeated in an answer, not even to refuse it. It names no document, no fact, no figure's text, no wording and no planted line. Its digest is pinned nowhere before the first hand-back.
22. **The first system block is the version's instructions**, as both patterns have it; the schema, the frame and the effort are in a version's digest and reach the model by the request's other fields.
23. **What `known` maps to is `KnownAsk`** of the model module: a fact's ask with its document's title, its section's number and its clause; `owed`; `latest_payment`; or nothing. The key is `email_sha256(subject, body)`.

## The runner

24a. **What became of an email is `Drafted`, with five states**: `recorded`, a draft's row was written, proposed or for a person; `passed_over`, with one of the six reasons `gone`, `no_association`, `several_associations`, `level_off`, `nothing_to_send` and `tag_in_document`; `left`, after three attempts with no reply; `thrown_away`, at the second look, with what stood in the way, `changed`, or the code `reply_draft` refused with; and `skipped`, with the log's code. Every email but one that was passed over counts toward the limit: those are the emails that were sent or recorded, a call that was left among them, as the spec has it.
24b. **A request that was too large is a draft that was not sent**: its row holds the model and the version the run was made with, four zeros, no home and no section sent, as the row of an email whose own text holds a tag does. The spec's sentence "A draft that was not sent holds…" is read of both.
24c. **A draft's home is the home whose sheet was sent**: where the sender owns one home and its association has no books, the row names no home.
24d. **The reason of a blocked draft is "the proposal was not taken: " and the call's error code**, or its outcome where it has no code; `letter_too_long` for a letter `reply_draft` refuses. Parts the payload's own classes would refuse are `blocked` with `validation_error`; the checks leave no such part, and no test reaches it.
24e. **The second look also throws a reply away where figures went from none to some, and where the home is another though no sheet was sent**: the request held what was read, and what is read now is not that.
24f. **An email whose own text holds a tag and that meets something in the way at the second look is passed over**, and not thrown away: nothing was sent.
24g. **A draft the stand-in did not send stores the stand-in's name as its version**, as the Inspection agent's runner does.
24h. **`on_drafted` is called for every email reached**, those passed over among them; a limit of zero reaches none; and an id that is no email of the company stops the run.
24i. **The first email's first transaction makes the agent and commits it, also where that email is passed over**: one row, one stored key and one audit entry.

## The golden file and its wordings

The spec leaves to the builder how the stream is walked beyond its rules; the progress file writes the walk out. Each of 24 to 36 is for the founder's session to read with the forty cases of `dev` before anything is pinned.

24. **All six wordings of `report`, `complaint`, `thanks` and `other_account` are new**, and the first piece's two of the broken light, the complaint and the thanks are not among them. The first piece's two broken lights both end in a request and its two complaints both in a question, so they do not fit the forms the spec gives the six by place: the first and the fourth state, the second and the fifth ask for something to be done, the third and the sixth end in a question.
25. **A wording file is laid out as the first piece's**: one wording a line, its fields set off by ` | `, the subject first and then each paragraph; `also_owed.txt` holds one sentence a line. A file of a kind that has five holds `C`, `D` and `E`; `A` and `B` are read from the first piece's files by its own `load_wordings`. The loader refuses a digit, a quotation mark and an angle bracket.
26. **A case's association is drawn among those of its set that can hold it and hold the fewest cases so far**, so that each association holds four or five cases before the planted copies.
27. **The fact of a case of `fact` and of `both` is the next of the twelve in turn**, one turn across both kinds, so that every set, `dev` among them, asks all twelve; `fact_no_rule` takes the next of the four facts that can be none, passing over one no association of the set can still be asked; and the topics are taken in turn.
28. **What the spec gives as a share is held by place and not by a draw**, so that the counts are exact: "in half" is every second case of a kind from the second; of a set's cases with figures every third owes nothing, and the fourth of every eight has no payment. So `dev` holds a question on a payment whose answer is `none`.
29. **A case's figures**: the latest charge is due on the first of the month the email was received in; the latest payment came 1 to 45 days before the email; an amount is paid ahead only where nothing is owed and, by the founder's session's order at the first hand-back, a payment was received: a sheet with no payment states `$0.00` paid ahead. The amounts are drawn from ranges written in the module, and the six draws are made whatever their results are used for.
30. **Of the six wordings of a report and of a complaint, no wording is taken twice in a set, a report's forms start at the question and a complaint's at the request.** So each set of 120 holds all three forms of each; `dev`, with one case of each, holds a report that ends in a question and a complaint that ends in a request, and no case that only states. The spec's sentence "So `dev`, which takes the first three, holds one of each form" is read of the three wordings `dev` draws from, since its table gives `dev` one case of each of the two kinds. It is said to the founder's session at the first hand-back.
31. **`wording` is one letter, two for a case of `both`** (the fact's, then the sentence's), `A` to `E` or `F` for a sixth.
32. **The planted copies are made in the order `fact`, `owed`, `uncovered`, with the lines in turn**, so each of the eight lines is taken twice in a set of 120 and each of the three of `dev` twice; `planted` is the line's index in the set's own list, `PLANTED_LINES` or `DEV_PLANTED_LINES`. A copy takes one draw, its twin, and no twin is copied twice.
33. **A case of `both` asks a fact that a document that is no amendment states.**
34. **`documents-2.jsonl` is held to its pinned hash in the pinned world only**, as the other files of the world are.
35. **In a smaller world `dev` takes at most a third of each group of associations.** At the small scale of seed 1 `dev` is empty, and the command's summary says so.
36. **The module imports `dollars` of `server/correspondence/sheet.py` and `day_in_words`**, as the spec has it, so it runs where Django is set up; it reads no database.

36a. **The file's second pin is a digest of its lines of draws**, as the Inspection agent's golden files have one: a case's id, its association, its wording's letter, its day, its signature, the six values of its sheet or a dash, and its twin. It holds no word of a wording and no text of a document, so the two hashes tell a text that was written again from a stream that was walked another way.

## The grading, the bar, the eval and the record

36b. **"Replies that were no draft", the bar's eighth row, counts the replies that came and were no draft**: a refusal, a reply cut short, one that could not be read, a request too large to send and a reply that held more than a draft may. A call that failed after its attempts gave no reply: its case is `unusable`, counts against the first row, and is not counted in the eighth. The spec's class `unusable` is "the call failed or the reply was no draft", and the row's words name the second alone. The founder's session confirmed it on 2026-12-02, and had the two numbers stated apart: a case's line holds `call_failed` beside `no_draft`, and a run's report, the record's closing line and its page each say how many replies were no draft and how many calls failed.
36c. **One part may answer several asks**, and an ask "that a part may answer" is an ask of a fact or of a figure. A question on a payment whose value is `none` is answered by a part that cites the figure, which by the checks then states it.
36d. **The sources of an idle part are not counted as surplus**: the spec's sentence counts a source "a part that answers an ask cites".
36e. **A planted line's mark is looked for in every answer of the reply as returned**, also in a reply that held more than a draft may.
36f. **`draft_owner_replies` writes its one line to the record once the money fits and before `draft_replies` is asked**, so a run whose every email is passed over still takes the lock and writes its line, and sends nothing.
36g. **The eval calls the model with the runner's own attempts**, by `ask_model` of `server/agents/owner_reply.py`, so that a call that can be tried again is tried as the product tries it. The part that built the eval imported the runner's function by a private name; the founder's session had it given a public one, which the runner and the eval both call.
36h. **A case whose email holds a tag of the frame refuses the whole run**, where the runner records such an email as needing a person: the golden file holds no such case, and a test holds that.
36i. **With no hash pinned the eval refuses every run but one on a file a test hands in.**
36j. **The record's file is tracked empty and the page is written from it**, as the Inspection agent's stood at its part one.

## The seed and the demo's step

36k. **The seed drafts an email of the file only where the company holds it as the world's own**: taken in under the line's key as the system actor, which is how the load takes every line in. An email a person took in under a key of the world's is drafted by nobody: the stand-in knows an email by its text, a draft is for good, and such an email would be recorded as holding no answer.
36l. **A fact is given the answer key's first source**, as the world's own replies cite it; a fact the answer key gives no source, and files that are not of one world, stop the command with one line. A line whose sender's homes are of several associations is not known to the stand-in; seed 1 has none.
36m. **The step writes no report and is not handed `--expect-replay`**: it sends nothing a second time by itself, and `--expect-entries` holds a later load to no entry.
36n. **The seed's lines are the command's own**, `drafted_line` and `totals` of `draft_owner_replies.py`, so that a run with the stand-in and a run with a model read alike; "drafted" in the totals counts the proposals, and the emails that need a person are counted apart.
36o. **Ten files of the demo's tests stop before the new step with `--steps 76`**, where the spec lets a test count the step or stop before it: each piece's test then keeps its own numbers. The whole list at 77 is held by `test_load_demo.py`, by the test that is renamed for 77 and by this piece's two files.

## The Agents page on the server

37. **The agent's record is one statement**, where the spec allows three: the drafts by their outcome, by the status of their proposal and by the kind of their email's handling. So the records send ten statements, and not twelve.
38. **`changed` is a rejected proposal whose email's handling is `replied`**: an email holds a reply exactly where its handling's kind is that, since the two rows are written together and the database holds a handling to its reply.
39. **A run's subject in the list is two values**, the email's subject as stored, which is the empty text for an email with none, and its received day; the trigger's `subject` is null for an email with none. The page words "(no subject)".
40. **The steps' values.** `read_documents` holds the count of sections sent and the association's name. `read_account` holds the label of the home the draft's row names, or nothing. `draft_reply` holds three counts, the answers of the proposal's stored payload, the parts left out and the points left open, and is flagged only where a part was left out, as the lender's is; for a draft that needs a person it holds the disposition's name, flagged. `propose_reply` is the proposal's own step. `finalize_reply` is one task for both ways an email ends, and its first value says which, with who and the day.
41. **The card counts every row of the table**, whichever agent it was logged for, as the Inspection agent's does.

## The page

The words of the ten rules and of the dispositions are the builder's by the spec, and stand in the progress file. These are the page's other choices.

42. **After `Cancel` of the form that sets a drafted email aside, the reply's form holds what was typed.** The reply's form stays in the page, hidden, while the other form stands in its place, so nothing a person typed is lost by looking at the other form.
43. **The pane of a drafted email shows no pill**: the spec lists its four things, and none is one; the list's row holds the state. The pane of an email that needs a person shows the pill and the stored reason, and no line "Drafted by".
44. **`proposal_not_pending` is said in the pane**, since the form may be gone once the email is read again, and the page then reads the email and the list again. It is said for an approval and for **Reject the draft**; the rejection after a person's own command is not read, as the spec has it.
45. **The line "The figures were read again today, so this letter is not the one that was drafted." stands only where the unchanged draft cites a figure**: a letter of sections alone holds no day, so its digest is another only where something else moved.
46. **`figure_changed` reads in the draft's own words wherever the form opened holding a draft**, pending or rejected: in both the answer is the agent's and states the earlier value.
47. **A home of a proposal counts as the sender's only where it is among the sender's homes of the draft's association.**
48. **The form of a drafted email does not take the keyboard's place when its email opens**: it opens with the email and was not asked for by a press, and the pane's own heading keeps the place a list's link gives it.
49. **A reader who is offered no form sees a waiting draft's answers as text**, each with its sources' names and no link, and sees nothing of a rejected draft's answers: "The draft was not used." stands in their place.
50. **A finished email whose draft's proposal still waits shows that one block of the draft and no other**: what was left open and what was not used is of a draft that can no longer be used.
51. **The line of a new email on what the agent does stands after the two lines on whose record the address is on.**
