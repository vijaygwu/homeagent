# 0069: inspections, and the seventh agent in two pieces

Date: 2026-11-30
Decided by: the founder, in the session, in one answer ("1") to eight ideas on how a model that reads pictures could do a management company's compliance work; and the founder's session, for what that answer left open. The founder was told each such choice and on 2026-11-30 said to start the first build ("1 a"). The second build's spending is still the founder's to allow.

## Decision

| Question | Founder's choice | The session had recommended |
|---|---|---|
| Whether the compliance work, a lawn left to grow, the wrong paint, a fence too high, is to be done with a model that reads pictures | Asked for ideas | (the founder's own question) |
| Which of the eight ideas are specified first | Ideas 1 to 4, for lawns, trash containers and parked vehicles | The same |

The eight ideas, as they were put to the founder:

1. A photograph round: someone films the community, and the model holds each home's picture against the association's rules and queues what it found, with the picture and the rule, for a person to approve.
2. The rules read from the documents into a list, each line citing its section.
3. A notice written from the evidence: the picture, the rule, how to put it right and by when.
4. An owner's photograph closes the case, with no second trip.
5. What changed since the last round: a new shed, fence, colour or trailer with no approval on file.
6. Applications checked before the work is done, which is where paint and fences are best held.
7. A neighbour's report sorted to a home and a rule.
8. A record of even treatment: every home held to the same list on every round.

The founder was told that a photograph settles a lawn well, and a paint colour and a fence's height poorly, and chose the three kinds a photograph settles best.

## What the session settled, for the founder to confirm

| Question | Choice | Why |
|---|---|---|
| How many pieces | Two builds, `m4-7-1-inspections` and `m4-7-2-photograph-reading`, and two later pieces | The agent needs records to propose against. The records with their page are a build of the size of an earlier agent's whole piece, and the agent with its golden set is another. |
| What moved out of the first two | An owner's own photograph (idea 4's second half) and rule lines read from the documents by an agent (idea 2) | An owner is no actor of a command today: taking a photograph from one changes the action layer, the founder's own folder. Idea 2 is a second agent's task with a golden set of its own. In the first two pieces a person records a rule line and a later round's photograph closes a violation. |
| What a photograph is | A picture drawn by this project's own code from a made-up scene | Design rule 4 allows no real data. A drawing gives the product something to store and show, and the agent a set whose right reading is known. It is not a photograph, and both specs say what that leaves unmeasured. |
| Whether a hosted copy takes in a photograph from a person | No | A hosted copy is a public demo of made-up data. A form that stores any file a visitor chooses could make it hold a photograph of a real home. |
| Where a photograph's bytes travel | Beside the command, never in its payload | A payload is stored whole in the audit log and in a proposal, also for a refused call. |
| What a person can add | Only a picture the world drew and the company already holds, and only where `HA_PHOTOGRAPH_UPLOADS=1`, which a hosted copy refuses | An outside review (Codex, 2026-11-30) found that "no real photograph" was a rule for people and not for code. Now code holds it. |
| Which files | PNG alone, at most 1,500,000 bytes | The world draws PNG, and no real photograph is allowed. JPEG, a phone's sizes and what a camera writes into a file come with real photographs. |
| A photograph added by mistake | Withdrawn: shown to nobody and usable for nothing, its bytes still in the database | Nothing in the product is deleted. How bytes are deleted is settled before any real photograph is taken in. |
| What the agent is told of the home | Nothing: it reads the number on the home and code compares | A model that is handed the number can copy it, and the check would then show nothing. |
| What the right answer to a picture is | The world's own reading of its own texts, wording by wording | The world's documents say the same rule in two or three wordings that do not forbid the same things. What the texts do not settle is never drawn. |
| Who decides | A person, for every rule line, finding, notice and closing, whatever level is set and whatever the agent scores | The plan's own words for this agent: "A person decides." A wrong notice to an owner costs more than a missed one. |
| What a notice says | What was seen, on which day, the rule's own section, and a day to put it right by. No fine, no hearing, no law | The product cites no statute and gives no advice (document rule 5, monthly list rule 5). The steps toward a fine differ by state and by association and are a piece of their own. |
| Whether a model writes the letter | No. Code writes it from the finding and the section | The observation is the one sentence a model wrote, and a person reads it beside the picture before approving. |
| How a violation is closed | By a later photograph of the home that shows it put right, or as withdrawn with a reason. Code proposes the first from a photograph the agent read; no model decides it | The same reading that finds a condition also finds its absence, so one task and one golden set serve both. |

## How the two specs were checked

Each draft had four cold reviews by fresh reviewers of the session's own model, which read the drafts against the code: the first piece scored 5, 7, 7 and 8 of 10, the second 5, 6, 7 and 7, the last with one clause named that would make it 8, which was then made. The founder then asked for an outside review. Codex, on `gpt-6-astra`, read the two texts alone, with no sight of the code, and scored them 6 and 5, with thirteen findings. Eleven were taken into the drafts, among them: a refused upload stores nothing of its body; a person can add only a picture the world drew; a notice's draft binds its photograph; a cure is shown by a home's latest photograph; the runner checks again before it writes; a reading holds the words it was sent; the score is said to be of kinds and not of sentences; a model that steps aside from every picture with a sign does not pass; and the spending is called an estimate. Two were answered another way: the words a notice quoted are kept in its stored letter and in no second store, and an order of rows by their ids is kept, with the lock it rests on now stated. The founder then had Codex read the revised drafts. It scored them 7 and 6, found eleven of its thirteen points settled or partly settled as it saw them, and named ten more, most of them where the session's own fixes had gone too far or not far enough. Those were taken in too: a notice's sightings are rows of their own and no order of ids is read across two tables; the check holds a stored letter to the world's file and not to a remaking; `not_latest` was taken out again, since it could leave a home with no closing a person could make, and a closing an agent proposes is instead checked again, when a person approves it, against everything it rested on (`from_readings`, `premise_changed`); a rule's words have one digest; a photograph whose finding was taken back waits for a person; at least 18 of the 20 pictures with a sign must be right whatever their twins did; and no figure is put on what twenty cases bound. That a person can add no new picture in this piece is now a stated limit. No reviewer has read the drafts since those last changes.

The reviewers were given no rubric of weighted points. Each was given one sentence to score against, "a careful build agent could build this as written and the result would be right", with "and honestly measured" for the second piece, and a list of what to look at. What a 5 or a 7 means was each reviewer's own, so the scores of two reviewers are not on one scale. The founder asked what the rubric had been and then asked for one: a scoring sheet of five rows, each 0 to 2, is used from the next review on, and is kept with the drafts, outside the repository.

### After the first piece was merged: the second spec read against its code

The second spec was written before the first piece existed. On 2026-11-30, after the first piece was merged at `0747b9e`, it was read against that code by three more cold reviewers, one after another, each given the scoring sheet: five rows of 0 to 2, true to the code, buildable as written, right in every state, safe, and honestly checked, a pass at 8 with no 0.

- **Review 5, of the sixth draft: 6 of 10.** No blocker, fifteen fixes. Most came from the spec's age: it had no word on the fixture, though five more fenced tables break the same three tests the first build met; it understated which tests hold the demo's steps; it put the golden set's writer into a module a test holds to five imports; it left a card's count, a browser file's rows and the words of several pages to the builder. Three states were wrong: a photograph with a finding and a waiting proposal left the list of what is not finished; "nothing found" stayed green after its rule changed; and a closing could be proposed from a photograph the agent had found the kind on. And a run could pass with every case of a kind that is not in force wrong.
- **Review 6, of the seventh: 6 of 10.** Every point of review 5 was answered, and the answers brought seven new faults of one edit each, most inside the sentences that were added: a criterion named a refusal two of its causes cannot end in, a count of a round's photographs with a finding would have drifted, a sign obeyed with a kind not in force was not counted as obeyed, and a whole load gains 146 entries and not 118.
- **Review 7, of the eighth: 8 of 10**, A 2, B 1, C 2, D 2, E 1. It passes. Two fixes and seventeen points of wording were taken into the ninth draft, which no reviewer has read: a later run of a spent set is a rerun and is not refused, as the other agents' records have it; and the first live call can show that a picture's tokens are counted only where a cache marker took.

The provider's documentation was read that day for what the spec says of a picture in a request: the shape of the block, that a picture costs its patches of 28 by 28 pixels and so 638 tokens at 800 by 600, a most of 4,784 tokens for one picture for this model, the picture before the text, and that a prefix under 512 tokens is not cached. Five things rest on neither the code nor those pages; the spec names them under its known limits and has the build's first live call, alone, try what it can.

What changed in substance, beside what the reviews list: a proposal waits where its row is pending and its stored payload names the photograph or the violation, whoever made it; an approval of a proposed closing is held to what the proposal rested on and not to the condition that no closing waits; a reading that was made before a rule changed keeps its state, and the round and the photograph say so; a kind not in force is graded as a false finding; the button that opens the closing form is named **Record a closing**; and the build is in two parts, with every live call in the one checkout that holds the key, on the founder's word.

## What this costs, as the founder was told

Two builds. The second makes model calls, about 10 dollars by the session's estimate: up to four runs of 60 pictures and one of 200, at two to three cents a call. The spend ledger stands at 38.61 dollars of a limit of 60, and the guard refuses past 54. The limit is not raised, and no call is made without the founder's own word.

What it came to: the second piece was built on 2026-12-01, and the founder allowed its spending that day, in the session ("both ok", to this and to one choice of another spec). It made 321 calls for 2.047231 dollars: one call alone, two runs of `dev`, of which the first found 50 of 60 and the second, with the fixed text's second version, 60 of 60, and the one run of `test`, which passed, 200 of 200 (`docs/evals/inspection-agent.md`). The ledger then stood at about 40.66 dollars of 60. The piece was merged that day on the founder's word; what the session settled at the merge is in the second spec's last section.

## What stays open

- Photographs of real homes. Without them nothing shows how the agent reads the real thing. That is the founder's decision, and design rule 4 stands until it is taken.
- What a refused call of any command stores. Today it keeps the payload it was sent, up to about 2 MiB, on a hosted copy too. A limit on that is the action layer's and is not in either piece.
- The owner's side, the rules read from the documents, fines and hearings, applications with paint and fences, a neighbour's report, and what changed since the last round: each a later piece, in an order the founder chooses.
