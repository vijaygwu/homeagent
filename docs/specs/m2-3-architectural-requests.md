# M2-3: architectural requests by hand

Status: approved by the founder on 2026-12-22, with its ten decisions as proposed and its changes in shared folders. The founder added the owner's home page the same day ("fold those page fixes into architectural requests and incorporate changes that will make the page a 9.5").

## In one page, for the founder

An owner who wants a new fence, color, roof or tree must ask their association first. Today the product has no place for that. This piece gives it one, by hand: people decide, and the product keeps the record.

**What an owner sees.** A page in the portal, "Changes to your home". They choose the kind of change, describe it and send it. Under the form stands each request with one state: with the staff, approved, approved with conditions, denied, more information needed, or closed. An approval or a denial says who decided, on which day, and which section of the documents it rests on, with that section's text to open. If the staff correct a decision, the page says so.

**What the staff do.**

1. They find the request on **Work** and on a new page, **Architectural requests**.
2. They read the association's time limit in its documents, which the page puts beside the request, and record **the day to decide by**. Past that day the request is marked "Overdue".
3. The committee or the board decides, outside the product.
4. A manager or an admin records what was decided. They see the owner's page word for word before it is saved.
5. If they recorded it wrongly, they record a correction. Staff see both, and the owner sees the one that stands.

**What it does not do.**

- It decides nothing. In 20 of the 50 associations, silence past the limit counts as approval. The product marks the day and never says a request was approved because a day passed.
- It does not work out the day. A person reads the limit and counts.
- It takes no drawings, photographs or samples. The page tells the owner to give those to the company.
- It emails nobody, calls no model and moves no money. All of its data is made up.

**What it costs to build.** Three tables, three commands, one page for owners, one for staff, and a better home page for owners. That is a little more than `m3-6`, where a vendor sends an invoice, and running it costs nothing. It changes files in shared folders, listed under "Files", which need your yes.

**What was decided.** The ten decisions below stand as proposed.

This is the first piece of what the plan calls "architectural requests" (M2). The plan's agent 7 drafts them later, and a person still decides.

## For the builder, before anything else

1. Written against the branch `m4-3-1b-homeowner-assistant` at `2826b55`, with that build's last changes still uncommitted and its gate running. Build from `main` once it is merged. Hold every count below to the code, and write what moved in the progress file. Where the two differ on what exists, the code wins.
2. The two patterns are `docs/specs/m3-6-a-vendor-sends-an-invoice.md` (`server/vendorportal/`), and part 1a of `docs/specs/m4-3-homeowner-assistant.md` (`server/assistant/`). Read `submitting.py`, `submissions.py` and `return_vendor_submission.py` of the first, and `asking.py`, `ask_owner_question.py` and `reply_to_owner_question.py` of the second, before writing their siblings.
3. The changes in shared folders are listed under "Files". A yes to this spec is a yes to those and to no other. If another is needed, stop and ask.

## Context

Every association of the made-up company requires approval before the outside of a home is changed. Today an owner has no way to ask for it in the product but a free question on **Ask a question** or an email. Neither holds what kind of change it is, who decided or which rule the decision rests on, so nobody can later find what was approved for a home.

## Current state

Read in the code, and in the world's files for seed 1 at full scale, on 2026-12-22.

- **No such record exists.** No table, command or page holds a request to change a home. The world's `events.jsonl` holds 500 made-up ones, 10 for each association, of the type `arc_request_submitted` and six kinds: paint, fence, roof, solar, landscaping and addition (`server/world/params.py`, `ARC_PROJECT_TYPES`). Nothing loads them.
- **The rule is in every association's documents**, in three places (`server/world/documents.py`, and the templates named below in `server/world/templates/documents/`). No amendment of the world changes any of the three.

| Section | What it says, in one of its wordings | Template |
|---|---|---|
| Declaration 7.1, Review of Requests | "No change to the outward look of a home may be made without the consent of the architectural committee. Once a request is complete, the committee owes the owner a written decision within 45 days." | `declaration_review_of_requests.txt` |
| Declaration 7.2, Requests Left Unanswered | "The parties agree that a request the committee fails to answer in time is treated as approved. A request is complete when the committee has every plan and sample it asked for." | `declaration_unanswered_requests.txt` |
| Rules 7, Architectural Requests | "Owners send requests for outside changes to the manager, who passes them to the architectural committee. Each request includes drawings and samples, and no work begins before approval." | `rules_architectural_requests.txt` |

- **The response time and what silence means differ.** The time is 30 days in 16 associations, 45 in 16 and 60 in 18. Silence counts as approval in 20 and as denial in 30.
- **The product does not know those figures.** They stand in `document-facts.jsonl`, the answer key the tests use. The database holds a section as text alone (`server/documents/models.py`), so no command can read "45 days" from a field.
- **The product knows no architectural committee.** It holds board seats (`BoardSeat`, `server/tenancy/models.py`), and no board member has a login.
- **An owner is no actor of a command.** The system asks for them, with the login of the session in the payload (`server/assistant/asking.py`). Which homes are theirs is `units_owned_today` of `server/portal/ownership.py`.
- **The documents have a search**, `GET /api/associations/{id}/document-search`, which marks a replaced section and gives, for each, a part of its text and not always all of it (`server/documents/api.py`). The documents page opens at a section its address names (document rule 6). The Owner emails page picks a section from the same search and offers no replaced one (`web/src/pages/owner-emails/AddSection.tsx`).
- **An owner can already be shown a section's whole text**, under an answer of the assistant (`server/assistant/shown.py`).
- **No file from outside is stored**, but pictures the world itself drew. A hosted copy takes in no photograph from a person (inspection rule 5).
- **Two patterns for a row put right later exist.** A bill's due day is a row of its own table, and the row recorded last stands (`server/ledger/due.py`, `record_vendor_bill_due_day`). A sign-off recorded wrongly is put right by a later one, and the earlier is still shown (`server/signoffs/standing.py`, sign-off rule 1). The mark "Overdue" is `dueState` of `web/src/states.ts`, from the reader's own day.
- **Counts today:** Work has 12 kinds, the side navigation 11 places with a count beside 5, and `GET /api/work/waiting` sends 6 figures. There are 80 commands, 17 of them in `CONTROL_COMMANDS`. `make check` runs the browser 10 times, and the highest photograph is `125`.

## Decisions for the founder

| # | Question | Proposed | Why, and what it costs |
|---|---|---|---|
| 1 | Who decides | The association's **architectural committee** or its **board**, outside the product. An admin or a manager records which of the two decided, and on which day | All 50 declarations give the decision to the committee, so staff are not offered as the ones who decided. Committee and board members have no login. The cost: the product takes the staff member's word for the vote |
| 2 | Whether a section is required | Yes, exactly one, for an approval, an approval with conditions and a denial | It is what makes a decision one an owner can check. A decision that rests on two sections names the main one, and the other can stand in the text |
| 3 | Whether a file or picture can be attached | Not in this piece. The owner describes the change in words, and the page says to hand drawings and samples to the company | A file from outside brings a type check, a size limit, a scan, a way to delete, and a rule for hosted copies. The cost is real: the associations' rules ask for drawings, so staff will often need them by another way |
| 4 | Whether there is a day to decide by | Yes, **recorded by a person** for each request, after reading the limit in the documents. It can be recorded again, and the last one stands. A request that waits past it is marked "Overdue", and what is due first stands first. It blocks nothing and decides nothing | In 20 associations silence past the limit counts as approval, so a page with no warning is not useful by itself. The cost: one table and one command, and a day nobody records gives no warning, though the page says that none is recorded. **The alternative is no day at all**: the oldest stands first, and nothing warns |
| 5 | Whether conditions are free text | Yes, 1 to 2,000 characters, as the owner will read them | A list of ready-made conditions would have to be written for each association first. The cost: the product cannot check whether a condition was met |
| 6 | Whether an owner can withdraw a request | Not by a button. The owner tells the staff, who **close it without a decision**, with a reason the owner reads | The same act also ends a request whose owner sold the home, one sent twice, and one that needs no approval. The cost: an owner waits for the staff to do it |
| 7 | How a request is sent again | For more information, the staff write what is needed, which ends that request. The owner presses **Send it again**, which opens the form filled in, and sends a new request that names the earlier one. A denied request can be sent anew in the same way, at any time | Each request is whole in itself: the committee reads one text and not a thread. The documents set no limit on asking again. The cost: a home can show two or three rows for one fence, linked to each other |
| 8 | How a wrong decision is put right | By a **correction**: a later record that takes the place of the one that stands. Staff see both. The owner sees the one that stands, and a line that says it corrects what was shown before. It is not possible once the owner has sent the request again | It is how a wrong sign-off is put right today. Without it, a denial recorded on the wrong home would stay on that owner's page for good. The cost: an owner may have started work on an approval that is then corrected, and nothing is emailed, so the staff must call them |
| 9 | Who reads a request, and how many can be sent | The login that sent it, for a home that login's owner owns today. Five a login a day, by the database's date | It is the rule of **Ask a question**. The cost: a co-owner does not see it in the portal, and 975 homes have more than one owner. The staff see every request of a home |
| 10 | Whether the demo gains a step | No. A visitor invites an owner, asks as that owner and decides as the manager | Hosting rule 4: data made only by a person's presses adds no step. The cost: the page is empty until somebody tries it |

## Proposed change

### What the owner sees

The owner's home page in the portal gains a link beside **Ask a question**: **Ask to change the outside of your home** (see "The owner's home page"). It leads to `/portal/changes`, headed "Changes to your home". The page holds:

- "Your association decides whether the outside of a home may be changed. The staff of {company} pass your request on and show the decision here. Sending a request is not an approval."
- "Your association's documents may set a time limit for the decision. This page does not show it: ask {company}."
- **Home**, where the owner owns more than one. None is chosen for them.
- **What do you want to change?**: Paint or color; Fence or gate; Roof; Solar; Trees and planting; Addition or structure; Something else.
- **Describe the change**, 1 to 2,000 characters, with the line "Say where it is, its size, its materials and its colors. This page takes no drawings or samples: give those to {company} directly."
- **Send request**. Once sent, the form is cleared and says "Your request was sent to the staff of {company}." After a failure the typed values stay. After no answer it says "We could not confirm that your request was sent. It may or may not have been. Try again without changing it: it will not be sent twice."
- **Your requests**, newest first, a page at a time: the home, the kind, the day, the owner's own words and one state.

| State | Pill | What the owner reads under it |
|---|---|---|
| Waiting | "With the staff", blue | "The decision will be shown here." |
| Approved | "Approved", green | "The architectural committee of {association} approved this on {day}." |
| Approved with conditions | "Approved with conditions", green | "The architectural committee of {association} approved this on {day}, with these conditions:" and the conditions |
| Denied | "Denied", grey | "The architectural committee of {association} denied this on {day}:" and the reason. The button **Send a new request** |
| More information | "More information needed", amber | "The staff of {company} need more information before this can be decided:" and what is needed. The button **Send it again** |
| Closed | "Closed", grey | "The staff of {company} closed this without a decision:" and the reason |

- Where the board decided, the sentence says "The board of {association}".
- Under an approval and a denial: "This rests on {title}, section {number}, {heading}." **Read the whole section** opens its text. Where an amendment has replaced the section since, a line says so.
- Where the decision that stands is a correction, a line above it says "This corrects what was shown here on {day}." Where the correction is that nothing was decided, the state is "With the staff" again, with "The decision shown here on {day} was recorded by mistake. Your request is with the staff again." A decision recorded after that carries no line of a correction. The earlier text is never shown to the owner.
- No day to decide by is shown to the owner, and nothing on the page changes when it passes.
- Either button opens the form with the home, the kind and the text of the earlier request, all of which the owner may change but the home, and a line: "This follows your request of {day}." Once it is sent, the earlier request shows no button and says "You sent this again on {day}."
- No page of the owner's names a staff member.

What each refusal says:

| Code | The page says |
|---|---|
| `too_many_today` | "You have sent five requests today. You can send more tomorrow, or contact {company} directly." |
| `login_disabled` | "This login can no longer send requests. Contact {company} directly." |
| 404 | "This login cannot ask about that home today. Contact {company} directly." |
| `cannot_be_followed`, `already_followed` | "This request has changed since you opened the page. It is shown here as it is now." The list is asked again, and the typed text stays |
| `key_reuse_mismatch` | "Your request was not accepted. Try again." The next press is a new one |
| 422 | "Your request was not accepted as it is written. Change it and try again." |
| 401 | Nothing of its own: the page goes to the sign-in |
| Any other answer | As for no answer |

### The owner's home page

The founder asked on 2026-12-22 that the owner's home page be made better in this piece. It was scored 6 of 10 from a screenshot: dates as `2025-02-28`, a heading that says the number twice, two links that look like text, half a page left empty, a sign-in address 70 characters long, and amounts with no currency. The aim is 9.5, judged from photographs at 1440 by 960 and 390 by 844.

It stays one page of stated figures. It gives no advice, takes no payment, and works out no figure of its own (Portal rules 5 to 9). No endpoint is added for it but the one the page of requests has.

**One home**, from the top:

1. **The heading**: the street, with the zeros at its front left off, "616 Maria Junctions"; under it "Home 0001 · Taylor Homeowners Association". The zeros are left off in what the owner's pages show and nowhere else.
2. **The balance card**, on the left. One sentence, set in three sizes: "You owe" / "$347.00" / "as of Feb 28, 2025." For a credit "You have a credit of", and for nothing "Nothing is owed" / "as of Dec 22, 2026." Under a line, two facts from the activity the page has already read: **Last payment** and **Last assessment**, each with its amount and its day. Each is the newest of its kind on the first page of the activity; where that page holds none and more follows, the fact is left out, and where nothing follows, it says "None since {the owner's first day}". Where money is owed: "This page takes no payments. Ask {company} how to pay.", whose second sentence is a link to **Ask a question**
3. **What you can do**, under the balance: three links, each a whole row with a name and a line that says what is behind it.

| Link | Line |
|---|---|
| Ask a question | "Your home, your account or the rules" |
| Ask to change the outside of your home | "A fence, a color, a roof, solar, planting" |
| Where the assessments go | "Your association's budget, line by line" |

4. **Your questions and requests**, under those: the three newest of this home, of both kinds together, each line leading to its page as a whole, with its first words, "Asked {day}" or "Requested {day}", and its state as a pill. It reads the first page of the two lists the owner's other pages read. A request that was sent again is left out, since the later one stands for it. Where the home has none, the card is not drawn. Where one of the two cannot be read, the card says so in one line and the rest of the page stands.
5. **The activity**, on the right: "Amounts in US dollars" in its head; days as "Feb 1, 2025"; "February 2025 assessment" for "Assessment 2025-02"; a payment in green as well as in a column of its own; the balance brought forward as before, and a credit as "Credit brought forward". It shows twelve at first, and **Show earlier activity** adds more.

**A home with no account yet** says so in the balance's place, has no activity, and shows items 3 and 4 on the right.

**More than one home**: each has all of it under its own heading.

**At the foot**: "Bookmark your sign-in page", a link to the address, and "You need it to sign in again: each management company has its own."

**At 390 by 844**: one column in the same order, nothing moves sideways, and every link of item 3 is at least 44 pixels high. The activity shows a charge and a payment in one column there, a payment with the word "Payment" in its own description, so that no table scrolls.

The words of the states on the card:

| Of a question | Pill |
|---|---|
| `looking` | "Looking for an answer", blue |
| `with_staff` | "With the staff", blue |
| answered or replied to | "Answered", green |
| `closed` | "Closed", grey |

A request has the pill of its own page.

### What the staff see

**Architectural requests**, a new place in the side navigation directly after **Owner questions**, with the count of those that wait. It is the ninth of twelve places and the sixth with a count. Each request has an address of its own, `/architectural-requests/<id>`.

**The list** opens on "Not finished": by the day to decide by, the first due first, then those with none, oldest first. The other choices of **Status**, each state and All, stand newest first. **Association** narrows it. Its columns are **Sent** (the day, and on one that waits "Decide by {day}" under it with the mark "Overdue" where that day is past, or "No day to decide by"); **From** (the owner, with the home and the association under the name); **Request** (the kind, with the first lines of the text under it, and the link); and **Status**. An empty list says "No request waits for a decision." or "No requests to show."

| Status | Pill |
|---|---|
| `waiting` | "Decision needed", amber |
| `approved`, `approved_with_conditions` | "Approved", "Approved with conditions", green |
| `denied`, `closed` | "Denied", "Closed", grey |
| `more_information` | "More information asked for", blue |

**An open request** shows, in this order:

1. The owner, the association, the home, when it was sent, the kind, the state and the owner's text.
2. Where it follows an earlier request, "This follows a request of {day}, which was denied." or "…, for which more information was asked." with a link; and where a later one follows it, "The owner sent this again on {day}." with a link.
3. "Other requests for this home": up to twenty, newest first, each with its day, kind and state, whichever owner sent it.
4. Where the owner no longer owns the home: "This owner no longer owns this home and will not see a decision here."
5. On one that waits, **Decide by**: the day that stands, with who recorded it and when, the mark "Overdue" where it is past, and **Change the day**. Where there is none: "No day to decide by is recorded. The association's documents may set a time limit and say what silence means." Under that stand the link **Find the time limit**, which leads to the results of item 6, and **Record the day**, one field and one press.
6. **What the documents say**: the documents' search, already asked with the word "architectural", which a person can change. Each result links to its section on the documents page, since a result can leave out the very sentence that gives the time.
7. The button **Record what was decided**; or, on a decided one, what was recorded, by whom and when, and **Correct this**. A corrected record stands under the one that took its place, marked "Earlier record", with its text, who recorded it and when.

A request past its day still says "Decision needed". No page says or suggests that it was approved because the day passed.

**The form** asks **What was decided?** and then shows only the fields that go with the answer:

| Answer | Fields |
|---|---|
| Approved | **Decided by** (the architectural committee, or the board), **Decided on**, **Section** |
| Approved with conditions | The same three, and **Conditions** |
| Denied | The same three, and **Reason** |
| Ask for more information | **What is needed** |
| Close without a decision | **Reason** |
| Nothing was decided (offered in a correction alone) | None. The request waits again, with the day to decide by it had |

- **Section** is chosen from **What the documents say**, whose results offer **Choose this section** while the form is open and needs one. A replaced section is shown, marked as replaced, and is not offered.
- Above the text: "The owner reads this in the portal. Nothing is emailed."
- **Continue** shows what the owner will read, word for word, and "This is kept for good. If it is wrong, you can correct it, and both stay on record." In a correction it says also "The owner may have acted on what was shown before. Nothing is emailed: tell them yourself." **Record it** sends the one command, and **Back** returns to the form as it was filled in.
- A read-only member and an accountant read everything and are offered no button.

What each refusal says:

| Code | The page says |
|---|---|
| `already_decided`, `duplicate` | "Somebody has already recorded something on this request." The request is asked again, and what was typed stays on the page to copy |
| `already_followed` | "The owner has sent this again since. Decide the later request." with its link |
| `decide_by_before_sent` | "The day to decide by is before the request was sent." |
| `decided_in_the_future` | "The day of the decision is in the future." |
| `decided_before_sent` | "The day of the decision is before the request was sent." |
| `unknown_source` | "This section was not found in the association's documents. Choose it again." |
| `replaced_source` | "An amendment has replaced this section. Choose the section that stands now." |
| 403 | "Your role cannot do this." |
| No answer | "The result is not known. The request has been fetched again." Nothing else can be sent until it has been |
| Any other failure | "Could not save. Try again." |

### The status: one rule

In `server/architectural/status.py`, asked there by both lists, Work, the count and the commands. The decision that stands is the one no other takes the place of. A request with none is `waiting`, and so is one whose standing row is `not_decided`. Any other has the outcome of the row that stands: `approved`, `approved_with_conditions`, `denied`, `more_information` or `closed`. "Not finished" is `waiting` and nothing else: one for which more information was asked waits for the owner and not for the staff.

The status is not stored on the request, and no day changes it: `status.py` reads no day and no clock. Whether a later request follows is not a status: it is read beside it, from the later request's row.

### The day to decide by

It is a third table and a third command, and not a field. A field would have to be filled in at one of the two steps there are. At the first, the owner sends, and an owner cannot be asked to judge the limit. At the second, it is decided, which is too late. A day given to the request later would change a stored row, which no table of this product allows. The next smaller form, one limit for each association, would count from the day of sending on its own, and the documents count from when a request is complete, which a person judges.

It follows the due day of a bill (Due day rules 4 to 8):

- A row of `architectural_decide_by` for each time a day is recorded. The row with the greatest id stands, by one rule in `server/architectural/due.py`, for a row and for a statement.
- "Overdue" is worked out by the page, from the reader's own day, by `dueState`. A request due today is not overdue. No server reading counts what is overdue, and no reading holds a clock.
- First due first, on the list and on Work. Those with no day come after, oldest first.
- It blocks nothing. A decision can be recorded with no day, before the day and after it.
- The product never reads a number of days out of a document's text. No agent, script or step of the demo records a day.
- A request sent again is a new one and has no day until a person records one.

### The tables

Three, in a new app, `server/architectural/`. Each is the company's, fenced with `FORCE`, append-only for every role, with composite keys to the rows it names.

| Table | Holds |
|---|---|
| `architectural_request` | The login, the home and its association, the kind, the text, the day it was sent by the database's date, and the earlier request it follows, or null |
| `architectural_decide_by` | The request, its association, the day, and the staff member who recorded it |
| `architectural_decision` | The request, its association, the decision it takes the place of or null, the outcome, who decided, the day of the decision, the document and the section's number, the text, and the staff member who recorded it |

The database itself holds that:

- a request has one first decision or none, each decision is replaced by one other or none, and a decision replaces only one of the same request. So the records of a request are one line and exactly one stands;
- a request is followed by one request or none;
- `not_decided` stands only on a row that replaces another;
- a request's home is a home of its association, and a decision's document is a document of the request's association;
- the kind and the outcome are each one of the lists above;
- who decided, the day, the document and the section are all set for the three decisions, and all null for the other three outcomes;
- the text is null for `approved` and `not_decided`, and 1 to 2,000 characters for the other four.

White space at the ends is taken off first. A text of nothing else is refused, and so is one with a NUL character. The kinds are the world's six and `other`.

### The commands

| Command | Who | Refuses, in this order |
|---|---|---|
| `submit_architectural_request` | The system alone, for the owner's endpoint. It has no `permission_roles`, so no staff member can call it, and it is in `CONTROL_COMMANDS`, so no agent can. Its handler asks for the system actor | `login_disabled`, `not_the_askers_home`, `cannot_be_followed`, `already_followed`, `too_many_today` |
| `record_architectural_decide_by_day` | Admin and manager. A person alone, as below | `already_decided`, `decide_by_before_sent` |
| `decide_architectural_request` | Admin and manager. A person alone: neither this nor the one above is ever carried out for an agent, whatever level is set (`agent_may_execute` is False), nor for the system | `already_decided`, `already_followed`, `decided_in_the_future`, `decided_before_sent`, `unknown_source`, `replaced_source` |

- An id that is not the company's is refused `not_found` by the action layer, before either list.
- A correction is the same command. Its payload names, in `replaces_id`, the decision the person was shown as the one that stands, or null where there was none. If that is not what stands now, it is refused `already_decided`. `already_followed` is for a correction alone: once the owner has sent the request again, the later one is decided instead.
- `record_architectural_decide_by_day` refuses `already_decided` where the request does not wait.
- `cannot_be_followed`: the earlier request is another login's or another home's, or its state is neither `denied` nor `more_information`.
- A payload whose fields do not go with its outcome, such as a denial with no section, is not valid and stores nothing.
- All three commands first lock the row of the owner's login, `FOR NO KEY UPDATE`, and only then read what stands. So two first decisions at once leave one, as do two corrections of one row, and the sixth request of a day is refused also when two are sent together.
- `decided_in_the_future` is a day later than tomorrow, and `decided_before_sent` and `decide_by_before_sent` a day earlier than the day before the request was sent, each by the database's date, which is a day of UTC. The day's room on each side is for a reader whose own date is not UTC's.
- Whether a section exists and still stands is asked of `server/agents/papers.py`, which asks the documents piece.
- The owner's press carries a UUID the page made. The key is `architectural-request:<login id>:<press id>`. The page keeps the UUID while the values are unchanged and no answer came.
- The system actor is built in one module, `server/architectural/submitting.py`, which takes the login from the session and never from the body.

### Endpoints

For an owner, behind `PortalSessionAuth` and marked not to be stored:

- `GET /api/portal/architectural-requests?cursor=&limit=`: the login's own requests, for homes owned today, newest first. An item holds what the owner's page shows and no more: no staff member's name and nothing of another login.
- `POST /api/portal/architectural-requests`: `press_id`, `unit_id`, `kind`, `text` and `follows_id` or null; any other name is refused. It answers 200 with the request as the list gives it, 404 for a home that is not theirs, whether or not it exists, 409 with `{error}`, or 422.

For staff, behind `StaffSessionAuth`:

- `GET /api/architectural-requests?status=&association_id=&cursor=&limit=`: under `waiting` by the day to decide by, none last, then by id, with a cursor that holds both; otherwise by id, descending.
- `GET /api/architectural-requests/{id}`: everything the open request shows.

All but the `POST` only read: they write no row and no audit entry.

### Work, the count and the log

- Work gains a thirteenth kind, `architectural_request`, last: "Architectural requests to decide". An item is titled by its home, as an owner's question is, and opens the request. Its `due` is the day to decide by, or null. The page writes "Decide by {day}" where it writes "Return by" for a questionnaire, with the same mark, and the kind's items stand first due first.
- Work's target, and the thing the Audit log names, gain a field `architectural_request_id`, null for every other kind.
- `GET /api/work/waiting` gains a seventh figure, `architectural_requests`, by the same condition as `status=waiting`. Recording a decision invalidates `WAITING_KEY`.
- The Audit log names a request by its home and the day it was sent. No text of a request or a decision stands on a page of the log. As with every command, both are in the stored payload.
- Phrases: "Ask to change a home in the portal", "Asked to change a home in the portal"; "Record a decision on an architectural request", "Recorded a decision on an architectural request"; "Record the day to decide an architectural request by", "Recorded the day to decide an architectural request by".

### The gate

- No step of the demo, no line of the world's files and no script.
- A browser file of its own, in `web/e2e-architectural-requests/`, with its own configuration. It runs directly after the vendors' invoices' run and directly before the inbox's, so late, like the owners' questions': `scripts/check_owner_questions.sh`, the owners' questions' file, the vendors' invoices' file, **this file**, the inbox's file, `scripts/check_return_by.sh`. Every earlier browser file then meets a company with no request.
- It works in `assoc-004`, which no browser file and no script of the gate names today, as the manager the world assigns, `manager4@example.com`. In its documents silence counts as approval. The manager invites the first owner of the home with the lowest key who owns no other home. The owner asks for a fence. The manager finds no day recorded, records the day before today and sees "Overdue" on the request, the list and Work, then records a later day, and the mark goes. The manager asks for more information, and the owner sends it again. The manager records an approval, corrects it to one with conditions, citing Declaration 7.1, and the owner reads that with the line that says it is a correction. It is done at 1440 by 960 and read at 390 by 844, with nothing moving sideways.
- It photographs `126`, the staff's page with the form open, and `127`, the owner's page with the conditions.
- It leaves one more owner with a login and two decided requests, and nothing that waits. The inbox's file meets the counts it meets today.

## What it costs

No model call and no money. By what it adds it is somewhat larger than `m3-6`: three tables and three commands where that has two of each, a page on each side, a kind of work and a browser file. Leaving out the day to decide by (decision 4) takes off one table, one command and one form. Leaving out corrections (decision 8) takes off no table and no command.

## Acceptance criteria

**Who may do and read what**

1. The three tables are fenced with `FORCE` and append-only for every role. The database refuses a second first decision, a second row that replaces the same one, one that replaces a decision of another request, a second request that follows the same one, a home or a document of another association, a row that names another company's, and each combination of outcome and fields the tables above do not allow.
2. An owner sends and reads as their own login alone. A co-owner's login, a former owner, a staff session and a vendor's session each read none of it, and an owner's session opens neither staff endpoint.
3. A home that is not the owner's answers 404 with the same body whether or not it exists.
4. The owner's answers hold no staff member's name, no email address, no day to decide by, no text of a replaced decision and nothing of another login.
5. An agent's call of either staff command is never carried out, whatever its level, and `set_autonomy_level` refuses `auto` for both. The system's call is refused, as are an accountant's and a read-only member's.

**Sending and deciding**

6. Each refusal the three commands list has a test of its own, as has the order of each list.
7. The same press sent twice stores one request and answers 200 both times. The sixth of a day is refused also when two are sent at once.
8. Two first decisions sent at once leave one, and so do two corrections of one row. The second person reads that somebody has already recorded something and keeps what they typed.
9. An approval, an approval with conditions and a denial each need who decided, a day and a section in force of that association. A replaced section, one of another association and one that does not exist are refused, and nothing is stored.
10. A denied request and one for which more information was asked can each be sent again, once. One that waits, was approved or was closed cannot. Both sides show the link between the two.
11. A correction takes the place of what stood: the status, Work, the count and the owner's page follow the new row, and the staff's page shows both. The owner's page says that it was corrected and on which day the earlier one was shown. A correction to "Nothing was decided" makes the request wait again, with the day it had. A first record cannot be `not_decided`. One the owner has sent again cannot be corrected.

**The day to decide by**

12. Of two days recorded for a request, the later record stands, also where its day is earlier. A test holds the row's rule and the statement's rule to each other.
13. On the list, the open request and Work: a day before the reader's own is marked "Overdue", and that day itself and a later one are not. A decided request is never marked. The mark follows the reader's clock and zone, as `dueDay.test.tsx` holds for the three pages that have it.
14. The list under `status=waiting` and Work's kind stand first due first, then those with none, oldest first, and a page of the list neither repeats nor leaves out a request where several share a day.
15. With a day long past, the status is still `waiting`, both pages show the request as undecided, and each of the five outcomes can still be recorded. A test reads `status.py` and the decision's command and finds neither names a day to decide by.
16. With no day, the open request says so, and **Find the time limit** leads to the search, which opens on "architectural". On the world's documents that search finds sections 7.1 and 7.2 of the declaration and section 7 of the rules for each of the 50 associations, and each result opens its section.

**What the pages show**

17. The status has one rule: a test holds the row's rule and the statement's rule to each other for all six states, and for a request put back by a correction. The list under `status=waiting`, Work under the scope of all associations and the count beside the side link give one number.
18. The owner's page shows the words of the table for each of the six states, with "The board" where the board decided. The section's text is the document's own, and a section replaced after the decision is marked so.
19. What **Continue** shows is what the owner's page then shows, word for word.
20. Every typed text, one that holds markup among them, is shown as text on both sides, and Work and the Audit log's page show none of it.

**How often the database is asked**

21. The staff's list sends as many statements for a page of fifty as for a page of two, with and without days and corrections. The owner's list sends more only for each further document its decisions cite.
22. The open request sends the same number for a request with one other of its home, one day and one decision as for one with twenty others, ten days and ten corrections. It may send more only for each further document the decision that stands cites, which is one at most.
23. The board sends one statement more than before this piece, the queue two under every scope, and the shell's count two, and none of the three sends more with three hundred requests than with three, nor with fifty associations than with two. The day to decide by is read in those statements and adds none.

**The whole**

24. No file of the new app imports a client of a model, of email or of any outside service.
25. `make check` and `make check-prod` pass, with the browser file above.

**The owner's home page**

26. No day on the page is written in figures alone, each amount has a dollar sign or stands in a table that names the currency, and the heading shows the street once, without the zeros at its front.
27. The balance's sentence is whole to a reader of the screen, in one element, for what is owed, a credit and nothing. The last payment and the last assessment are the newest of the first page of the activity; one that is not on it is left out while more follows.
28. The three links lead where they say, and each is at least 44 pixels high at 390 by 844.
29. The card of questions and requests holds the three newest of its own home, of both kinds by day, and none of another home. It is absent where there is none, and says that it could not load where a reading fails, with the balance and the activity as they were. A 401 of either leads to the sign-in.
30. At 390 by 844 neither the page nor the activity scrolls sideways, with a charge of six figures.
31. The page issues no command, and asks nothing but the homes, each home's activity and the two lists.

## Files

**Shared folders, which need the founder's yes:**

| Path | Change |
|---|---|
| `server/architectural/migrations/0001_initial.py` | The three tables, their checks, keys, triggers and grants. No other app's table is touched: the keys it needs on `unit` and `document` exist |
| `server/actions/registry.py` | `submit_architectural_request` in `CONTROL_COMMANDS`, 17 names to 18, and the comment above it |
| `server/actions/tests/`, `server/tenancy/tests/test_fence.py` | As "Existing test files that change" says. No code of `server/tenancy/` changes |
| `db/init/` | Nothing |

**The rest:**

| Path | Change |
|---|---|
| `server/architectural/` | `models.py`, `status.py`, `due.py`, `submitting.py`, `api.py`, `apps.py`, three commands, tests with `raw_rows.py` |
| `server/homeagent/settings.py`, `api.py` | The app and its router |
| `server/work/items.py`, `api.py`, `server/audit/things.py` | The thirteenth kind, the seventh figure, what the log names |
| `web/src/portal/` | `PortalChanges.tsx` and its route; `PortalHome.tsx`, its parts and its words, as "The owner's home page" says |
| `web/src/pages/architectural-requests/` | The list, the open request, the search beside it, the form, the words. The search is a component of this folder: the Owner emails page's takes the keyboard's place and always offers its button, and stays as it is |
| `App.tsx`, `pages/Work.tsx`, `things.tsx`, `states.ts`, `commands.ts`, `work.ts`, `styles.css`, `shell/Shell.tsx`, `shell/waiting.ts`, `shell/marks.tsx` of `web/src/` | The route, the kind, the states, the phrases, the place, its count and its mark |
| `web/e2e-architectural-requests/`, `web/playwright.architectural-requests.config.ts`, `Makefile` | The browser file and its place |
| `web/src/architecturalFiles.test.ts` | New: the browser file's place, its photographs, and what no earlier browser file sends |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Made again by `make types` |
| `README.md`, `CLAUDE.md`, a decision log, a progress file | The counts `docs/check_readme.sh` holds, the rules below, the choices made |

### Existing test files that change

Found by searching the tests for the lists the vendors' invoices and the owners' questions extended, on `2826b55` with that build's uncommitted changes. New tests of the new app and its pages are not listed. The builder searches again: a file missed here fails, and does not pass unseen.

| Server test files | What in them |
|---|---|
| `server/actions/tests/test_permissions.py` | `SYSTEM_ACTOR_FILES`, 14 files to 15 |
| `server/actions/tests/test_registry.py`, `test_agents.py`, `world.py` | The commands that are control commands, and sample payloads |
| `server/tenancy/tests/test_fence.py` | The three tables and what they reference |
| `server/world/tests/loading.py` | Three lines in the counts of the tables, each 0 |
| `server/ledger/tests/test_registry.py` | The command packages, 13 to 14, and a row of each table for another company |
| `server/actions/tests/test_api.py`, `server/packets/tests/test_commands.py`, `server/inspections/tests/test_cross_company.py` | A row of each table for another company |
| `server/portal/tests/test_signin.py` | The endpoints that need an owner's session, two more |
| `server/portal/tests/test_tables.py`, `server/documents/tests/test_tables.py` | Truncates that name every table which references `portal_user`, and `document` |
| `server/work/tests/`: `support.py`, `test_due_first.py`, `test_inspection_things.py`, `test_items.py`, `test_photographs_line.py`, `test_proposed_notice_item.py`, `test_reading_things.py`, `test_things.py`, `test_totals_and_lines.py`, `test_violations_line.py`, `test_waiting.py` | The kinds, the new field of a target and of a thing, the seventh figure, the number of statements |
| `server/correspondence/tests/`: `readings_support.py`, `test_draft_work.py`, `test_receive.py`, `test_things.py`, `test_work.py` | The same |
| `server/signoffs/tests/test_does_not_block.py`, `test_things.py`; `server/agents/tests/test_runs_demo.py` | The kinds, or the new field |
| `server/assistant/tests/test_work_and_log.py`, `server/vendorportal/tests/test_submission_work_and_log.py` | "12 kinds", and the last of them |

No test of the demo's steps changes, nor `server/world/tests/test_load_demo.py`: the demo gains no step, so its 78 stand.

| Page test files, under `web/src/` | What in them |
|---|---|
| `commands.test.ts`, `words.test.tsx`, `api/commands.typecheck.ts` | 80 commands to 83, 86 phrases to 89, a call of each |
| `work.test.ts`, `pages/Work.test.tsx`, `things.test.tsx` | The thirteenth kind, its address, the new field, "Decide by" |
| `dueDay.test.tsx` | A fourth page that marks what is overdue, and the new field |
| `pills.test.tsx`, `pages/AgentRuns.test.tsx`, `pages/AgentRunsOwnerReply.test.tsx`, `pages/AuditLog.test.tsx`, `pages/inspections/ProposedNotice.test.tsx`, `pages/owner-emails/wiring.test.tsx` | The new field of a target or a thing |
| `states.test.ts` | The words of the new states, and where "Approved" and "Denied" stand |
| `shell/Shell.test.tsx`, `App.test.tsx`, `pages/Today.test.tsx` | Eleven places to twelve, their order, and the sixth count |
| `test/helpers.tsx`, `stubFetch.test.tsx` | The seventh figure of the stubbed count |
| `portal/PortalDues.test.tsx`, `portal/PortalApp.test.tsx`, `portal/SignOut.test.tsx`, `portal/tabs.test.tsx`, `portal/PortalAsk.test.tsx`, `look.test.tsx`, `pills.test.tsx`, `styles.test.ts` | The heading, the links and the words of the owner's home page, and the rule of its link |
| `closeDeskFiles`, `inboxFiles`, `inspectionFiles`, `kindsFiles`, `ownerEmailFiles`, `ownerReplyFiles`, `violationFiles` (`.test.ts`) | The gate's last 19 lines become 20 |
| The same but `closeDeskFiles`, and `vendorSubmissionFiles` | Ten browser runs become eleven |
| `ownerQuestionFiles`, `vendorSubmissionFiles` | Nine other configurations become ten, and in the second the run that comes next and the highest photographs |

| Browser files, under `web/e2e/` | What in them |
|---|---|
| `zz-navigation.spec.ts`, `zz-rows.spec.ts`, `zz-small-window.spec.ts`, `zz-names-and-records.spec.ts`, `zz-work.spec.ts` | The eleven places of the side navigation. The browser files in other folders do not count them |
| `portal.spec.ts`, `zz-portal-mock.ts`, `zz-look.spec.ts`, `zz-small-window.spec.ts` | The words of the owner's home page |

## Rules that change in `CLAUDE.md`

A new section, "Architectural request rules":

1. The association decides, and a person records it. No request is approved, denied or closed because a day passed. No code and no agent approves, denies or closes a request, and no page says that the staff decided one.
2. An approval and a denial name one section in force of that association's documents. The command holds that, and not the page.
3. A request, a decision and a day to decide by are never changed or deleted. A wrong decision is put right by a later one that names it, the owner is told that it was corrected, and the staff's page shows both. A request the owner has sent again is not corrected. More information is given by a new request that names the earlier one.
4. Only `server/architectural/submitting.py` sends a request as the system, for the login of the session.
5. A request's status has one rule, in `server/architectural/status.py`.
6. The day to decide by is recorded by a person, and the row recorded last stands, by `server/architectural/due.py`. It marks and never blocks. No code reads a time limit out of a document's text.
7. The text of a request and of a decision is data, and is shown as text. Work and the Audit log name a request by its home and its day.

Changed:

| Rule | Change |
|---|---|
| The row of `make check`, and look rule 4 | The browser file; twelve places, six with a count. **Audit log**, **Agents** and **Staff** each move one down |
| Work rule 2 | The status and its one place |
| Work rule 6 | One statement more for the board, two for the queue and two for the shell's count |
| Due day rules 5 and 6 | A request that waits past its day to decide by, and its order |
| Look rule 10 | The photographs `126` and `127` |
| Homeowner assistant rule 15 | `portal_user`, `unit` and `association` are referenced by tables of this piece, which a truncate names. The same is written of `document` |

## Known limits

- **A day nobody records gives no warning.** Such a request stands after those with a day, however old it is, and says "No day to decide by".
- A person counts the days and can count wrongly. The product cannot check the day against the document, and does not say that it did.
- **A day that has passed decides nothing here.** In 20 of the 50 associations a request nobody answers in time counts as approved, while the page still says "Decision needed" beside "Overdue". Staff who find one can close it without a decision and say in the reason what the documents say of silence.
- The product does not check that a committee or board really voted, or that the section chosen supports the decision.
- An owner may act on a decision before it is corrected. The product tells them only on its page.
- A denial, or a call for more information, that the owner has already answered with a new request is no longer corrected. The later request is decided instead.
- Drawings and samples travel outside the product, and nothing records that they arrived.
- An owner who sells the home stops seeing its requests, and the next owner does not see them either. The staff see all of them.
- Two owners of one home can each ask for the same thing. The staff see both under "Other requests for this home".
- The search opens on one word. An association whose documents call it something else finds nothing until the person changes the word.
- Nobody is told when a request arrives or is decided. Each side sees it on its page.
- An owner may still ask "May I paint my door?" under **Ask a question**. It stays a question, and the staff can point to the new page in their reply.

## Out of scope

Paying from the portal, a due day for what an owner owes, and any forecast of the next assessment, which the books do not hold; Files and pictures; a day to decide by that the product works out, or shows to the owner; a limit stored for each association; logins or votes for a committee or board; more than one section for a decision; checking the finished work, or opening a violation for work done without approval; fees and deposits; email of any kind; loading the world's 500 made-up requests; a history an owner's buyer can read; and agent 7's drafts.

## Rollback

Reverting the code leaves the three tables unread and everything else as it was. On a hosted copy the migration is not taken back, as inbox rule 10 has it for the inbox's: taking it back would drop every request, day and decision.

## Related

`docs/plans/2026-11-23-agent-first-hoa-platform.md`, `docs/specs/m3-6-a-vendor-sends-an-invoice.md`, `docs/specs/m4-3-homeowner-assistant.md`, `docs/specs/m4-7-1-inspections.md`, `docs/specs/m2-1-governing-documents.md`, `docs/specs/w1-when-it-is-due.md`.
