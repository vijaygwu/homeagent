# 0049: Choices made while building clean-up piece 1

Date: 2026-11-28
Decided by: the implementing agent, inside the room `docs/specs/c1-agents-in-view-and-small-repairs.md` leaves. Nothing here was put to the founder item by item. Items 15, 16, 20 and 24 are the ones to look at first: a shade that stops a pixel short of the row's top and foot, which is not the spec's "as tall as the row"; a rule for the box of a run that names no agent; one line of an existing test of the Agents page that was narrowed so that it compiles; and where two of the hosting file's new sentences stand.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires, but for item 15, which changes two words of the spec's part 3.

### The runs, on the server

1. **A trigger is one of three schemas, told apart by `kind`**: `RunEmailTriggerOut`, `RunQuestionnaireTriggerOut` and `RunMonthTriggerOut`, joined with a discriminator. The schema `RunTriggerOut` is gone; an invoice coding's trigger holds the four keys it held, and no key of another shape. In the generated types `trigger` is a union, so a reader narrows it by `kind` before reading a field one shape has alone.
2. **A questionnaire's trigger names its association and its home with the schemas the questionnaires' endpoint has**, `AssociationRef` and `QuestionnaireUnitOut`, which stand above `RUN_KINDS` and are not changed.
3. **The list asks each of the three tables for its `limit` newest rows after the cursor, with `page_newest_first`, and merges them**, as the spec allows. A page's runs are among those rows whichever kinds it holds. `next_cursor` is set when the merged rows are more than the page, or when a table said it has more: the second is what holds when one table alone has runs left, as the demo's codings have.
4. **The list reads what a page is shown with in four queries more**, whatever the page holds: the proposals of the page's rows, the agents, the associations and the answer sheets. An email, a questionnaire and a month are read with their row, by a join. A query whose list of ids is empty is not sent, so a page that holds no questionnaire's draft asks once less; C1-3 compares two pages that hold all three kinds.
5. **The agents of a page are read in one query**: by id, for the codings', the questionnaire drafts' and the proposals', and by the report runner's name as well when the page holds a drafted report with no proposal. A company's agent of that name is one row, by the unique name.
6. **`report_run_outcome(draft_outcome, proposal_status)` is the rule of a report's outcome**, public, in the runs' section. A row that is `drafted` and has no proposal cannot be, by the table's check; the function answers `needs_person` for it and does not fail.
7. **`month_label` is imported from `server/agents/report.py` beside `AGENT_NAME`**, so that a month is written `YYYY-MM` by the runner's own function, for a report and for a questionnaire's figures alike.
8. **Each runner's two keys are written in `server/agents/api.py` again**, as the invoice runner's were (decision log `0041`, item 21): the runners' modules are not this piece's to change and export no function that builds a key. C1-6 makes its runs with the runners, and fails if a runner's keys change.
9. **`_proposal_step` is one function for the three kinds**: `propose_bill`, `propose_answers` and `propose_packet` wait, are done or are flagged by one rule. The invoice coding's steps call it and answer what they answered.
10. **Who finalized is the staff member's email, or the actor's type**: `system`, `agent`, and also `staff` where the staff member's row cannot be read, which no command causes. The questionnaire's own endpoint gives a null email there.
11. **A run of a kind is read from that kind's table and no other.** An id whose kind and row do not go together answers 404, also where the row's id is another kind's row.
12. **`board-reports` takes its association from the proposal**, which `make_board_packet` gives its association, and not from the draft: the two are one, and the item already holds the first.

### The screens

13. **A pair of a kind and an outcome the table lacks is shown as it came, in the grey pill**, by the look's last row, "any other state". The server's types allow no such pair today.
14. **The second line of a report's box and the third of a questionnaire's are set as an email's subject is**, with the class `run-trigger-subject`: what the run was about. No rule was added for them.
15. **A shade stops a pixel short of the row's top and of its foot** (`12px calc(100% - 2px)`), where the spec says each of the four is as tall as the row. At 390 wide the row is 39.5px tall, and Chromium draws what moves with the links a part of a pixel shorter than the row's box: a cover of the row's height then left a hairline of the shade under it at an end of the row, seen in a photograph enlarged eight times. Making the cover taller did not help, since it is cut at the same place. The covers are as tall as the row. The two tests that read the row's backgrounds hold the two heights.
16. **A run that names no agent has its box 18px under the title** (`h1 + .run-trigger`), as the list stands off from it. Without the rule the box stood against the title. It is a rule for one of the two new boxes, with no colour, which the spec's table allows.
17. **The shell looks at the row after every drawing and acts when the path is another than the last it looked at**, with a remembered path and no list of dependencies: the linter refuses a dependency that the effect does not read, and no suppression is added. It runs before the browser paints, so the row is not seen to jump.
18. **A link's edges are measured from the row's and the link's boxes**, less the row's border and plus how far it is scrolled, which is the start of what the row scrolls. The room, 4, is written in `Shell.tsx` beside the function; the style sheet gives the row the same room.
19. **The Vitest tests of the row give it a layout** in one test more than the spec asks: eight links of 100 in a row of 366. jsdom lays nothing out, so without it no Vitest test could tell a shell that moves the row from one that does not.

### Tests

20. **`AgentRuns.test.tsx`, one line of an existing test**: `fields.trigger?.subject === null` became `fields.trigger?.kind === "invoice_email" && fields.trigger.subject === null`. `tsc` refuses the first, since `trigger` is a union now; the test's stubs are as they were and it checks what it checked. Rule 4 allows a change "only if `tsc` refuses it for a field whose type is wider now" and speaks of a stub; this is the test's reading of its stub's field.
21. **C1-18's test is a file of its own**, `server/ledger/tests/test_vendors_names.py`, beside the vendors' tests, which pass unchanged.
22. **C1-13's test also reads the two new kinds' runs in the demo**: the steps and the trail the demo's own steps leave, and the list paged one, two and four at a time.
23. **A drafted report whose packet another agent proposed is made by having the runner go by another agent's name for one month**, in one test. No runner of the product does that; without it no test could tell a report's agent read from its proposal from one read by the runner's name.

### The hosting procedure

24. **Where two of the new sentences stand.** The sentence of part 4, on the three steps the demo has gained, is a paragraph of its own after the three lines of "What each service needs", so that the words "the ones to go by:" still lead to those lines. The sentence on lines 9 to 12 is a paragraph of its own after the list of section 7: the sentence on lines 7 and 8 stands inside a paragraph that begins "Found on", which is not changed.
25. **The test of the file also holds that the first deploy's finding still quotes twelve steps.**

## Why

- Items 1 to 12 keep the runs' section to one way of doing each thing for three kinds, and keep every other part of `server/agents/api.py` as it was.
- Items 15 and 16 are what the photographs showed. The look is judged by eye, and the brief asks for what is off to be put right.
- Items 20 to 23 are the least that lets each criterion be held by a test that can fail.

## Tradeoffs accepted

- A shade is two pixels shorter than its cover. Nobody sees the row's box, so nobody sees the difference, and the spec's words are no longer exact.
- The room around a link is written twice, in the style sheet and in `Shell.tsx`. A row at its end can show the last link with 3.6px of room and not 4, since a row cannot be moved by a part of a pixel; the browser test holds 3.
- A page that holds runs of one kind alone asks the database a few times less than one that holds all three.
- The three kinds of a run are told apart with `isinstance` in the list. A fourth kind is one more branch there, and one more table to merge.
