# M4-8-4: the instructions after the trial

Status: approved by the founder on 2026-12-22, with the decisions below. It is part 2 of `docs/plans/2026-12-22-arc-after-the-trial.md`. On 2026-12-23 versions 2 and 3 were run on `dev-2`; version 4 took the place of version 3 (section 1a), and the founder approved a wider `compare-2` (below). **On the same day version 4 passed `test-2`, `compare-2` showed it better than version 2, and it is the version in use** (section 7, with what that does not show). What was settled while the instructions, the grader and the runner were built is in decision log `0094`.

**Who may read what.** Sections 1 and 2 hold the words of the new instructions and of the new check. Whoever writes the measured wordings is handed section 3 alone, as a copy, and never this file.

## In one page, for the founder

The trial on five real declarations gave no wrong deadline and misread no silence. It also showed four faults of the instructions and one of a check:

- a rule for satellite dishes was used for a roof;
- a general rule on upkeep was not used;
- the list of what to hand in was incomplete, or held too much;
- quotations did not begin where the checks need them to;
- the check of silence reads "approval is required" as an approval.

This spec changes four places of the instructions, adds one small check that can only withhold, and sets a new paid test whose marks can fail.

**What stays first: no wrong deadline, and no silence read backwards.** Both are marks of zero.

### The founder's decisions

Decided on 2026-12-22:

- **The cap is 28 dollars** for all of this agent's measurements together, raised from 20. The builder holds it by the ledger, and no code does.
- **Version 2 is run on the new cases too**: on `dev-2`, and on `compare-2` after a pass of the new version.
- **There is no `holdout-2`.** If `test-2` fails, version 2 stays.
- **Silence that depends on a condition stays with a person**: the sentence is shown, with no meaning.
- **The key is checked by agents alone.** A third agent answers all 150 cases without the key. Nobody but agents checked the key, and the results page says so.

Decided on 2026-12-23:

- **`compare-2` has 68 cases and not 42**: the kinds `titles`, 16, and `second_number`, 10, are added. **This was suggested after the practice results on `dev-2` were seen, and before `test-2` was opened.** The two kinds are not a neutral choice: version 3 had been seen to do better on `titles`, and version 4 mends a fault seen on `second_number`. So the comparison now holds more cases of the sort the new version is expected to win. The rule for "better" and the marks of `test-2` are not changed.

The table below is what was put to the founder, as it stood, but for row 6, which is changed to what is done.

| # | Question | Recommendation | Why, and what it costs |
|---|---|---|---|
| 1 | Fix the check of silence now, before any paid test | **Yes** | It is live today, costs nothing to run, and can only turn a shown meaning into "read the sentence" |
| 2 | Run version 2 on the new cases too | **Yes**: on `dev-2`, and after a pass of version 3 on the 42 cases that test the changes | Without it a pass shows that version 3 is good, and not that it is better. About 1.35 dollars for the 42 and 1 dollar for `dev-2` |
| 3 | Raise this agent's cap of 20 dollars | **To 28.** 8.1 are left | The plan is expected to cost 8 to 12 dollars, and 14.1 at the most by the dearest call so far. Section 5 has what fits without a raise |
| 4 | A sealed second set, `holdout-2` | **No** | See section 3. If `test-2` fails, version 2 stays, and a new set is a new decision |
| 5 | Silence that depends on a condition ("if the neighbors were told, it is approved") | **Stays with a person**: the sentence is shown, with no meaning | The trial's key called this a miss 8 times. A meaning without its condition would mislead |
| 6 | Who checks the answers of the new set | A third agent answers all 150 cases without the key. **Nobody but agents checks the key**; that the founder read 12 of them was proposed and is not done | One hand's mistake in the key would otherwise be counted as the model's |

## 1. Version 3 of the instructions

Version 3 is version 2 with four places changed, by `_replaced`, which fails unless the old text stands exactly once. The effort stays `medium`. The schema and its descriptions do not change, so the hashes of versions 1 and 2 stay. `CURRENT_ARCHITECTURAL_PROMPT` stayed `v2` until version 4 had passed the test, and is `v4` since 2026-12-23. Versions 2 and 3 stay in the code as they were run.

Each text below is one line in the running text.

### Place 1: how to quote

Old:

> Never quote a piece of a sentence, never join sentences that do not follow each other, and never change a word.

New:

> Never quote a piece of a sentence, never join sentences that do not follow each other, and never change a word. A quotation begins right after the full stop that ends the sentence before it, or where the section begins, and it runs to its own full stop. Where a title or the mark of an entry stands in between with no full stop of its own, begin with that title or mark. Where a list ends with no full stop, begin instead with the words that lead to the list, and go on, leaving nothing out, to the end of the last entry you need.

- **Answers:** 6 of the 18 right answers that a check dropped, since a title or an entry stood beside the sentence.
- **Why it works:** `stands_in` lets a quotation begin after a full stop or at the section's start. A quotation that holds the title therefore passes for every part, the time and silence among them, with no change to a check. It is also safer than one without it: the person sees "Satellite Dishes" above the sentence. A list that ends with no full stop needs the other form, which `list_edges.py` takes for `asked` and `upkeep` alone.
- **What it could make worse:** a title that holds a number or a word such as "Denial" now stands in the quotation, and can withhold a day or a meaning. That loses an answer and gives no wrong one. A list quoted from its beginning may hold a second time, with the same effect.

### Place 2: which rules count

Old:

> A person then looks for it, which is better than a wrong report.

New: the same sentence, then a new paragraph:

> Which rules count. A rule that a section gives for one kind of change, such as satellite dishes, says nothing of another kind, such as a roof. The kind can be named in the sentence itself, or in a sentence, a title or a heading above it. Use such a rule only where the owner's request is plainly of that kind, and then use it and not the general rule. Where only rules for other kinds state a thing, no sentence states it. This holds for each of the five things.

- **Answers:** the 4 wrong lists in which a rule for dishes was used for a roof, paint, a door and an addition.
- **What it could make worse:** a general rule under a narrow-looking heading may be left out, which is a miss. **The dangerous one:** a longer time for one kind, used for a request that is not of it, gives a day that is too late. So the new set holds times for one kind, and the mark for a wrong day is zero.

### Place 3: everything that is asked for

Old, first:

> One entry for each section that asks for something, at most three.

New:

> Look for all of it: one section can ask for plans and another for samples. One entry for each sentence that asks for a thing no other entry has, also where two such sentences stand in one section, and never more than three. Where more than three would be needed, keep the three that together ask for the most things. A rule on which colors or materials may be used, or on how a thing is built, does not ask an owner to hand anything in.

Old, second:

> itself asks for by that word, as one or as several.

New:

> itself asks for by that word, as one or as several. Elevations, which are drawings of the sides of a building, count as drawings. The elevation of the ground or of a floor is a height, and does not.

- **Answers:** the 14 lists that lacked something, 8 of them for "elevations", and part of the 7 that held something too much. The trial's result does not say what was too much in those 7, so the last sentence of the first text is a guess that `dev-2` has to bear out.
- **What it could make worse:** a fourth entry makes the whole reply no answer, so "never more than three" is said twice. Looking harder can also add things nobody asked for. The mark on wrong lists is there for that.

**The check follows.** Without it code would take the thing out again. `_stands_in_number("drawings", …)` also accepts the word "elevations", in the plural alone, unless the word right before it is one of "ground", "grade", "finished", "floor", "existing", "spot" or "topographic". The singular is not accepted: "the front elevation" is as often the front of the house. A thing still stands only where the model lists it. The worst outcome of a mistake here is the line "They also ask for drawings. Check whether the company has them."

### Place 4: who maintains the part

Old:

> Where no section says who maintains that very part, "upkeep" is null: do not take a sentence about another part.

New:

> Where a sentence names that very part, quote that one. Where none does, a sentence about a whole that plainly includes the part counts: the outside of the home includes its roof, its outside walls, its windows and its outer doors, and a lot with everything built on it includes its fence, its shed and its patio. Such a sentence does not count where it leaves the part out, where another sentence gives the part to somebody else, or where you cannot tell that the part belongs to the whole: a fence is no part of the outside of a home. Where no sentence counts, "upkeep" is null: do not take a sentence about another part.

- **Answers:** most of the 13 misses on who maintains a part. In 7 the model found no sentence.
- **What it could make worse:** a general rule used where a narrower one says otherwise names the wrong party. The set holds that case, and the mark allows 2 of 120.

### What is not changed

- **Silence on a condition** stays `other`: the 8 "misses" followed the instructions (decision 5).
- **A second number** in the sentence of the time still withholds the day (decision log `0092`). No instruction can cure it, since a sentence is quoted whole.
- **"Approval shall not be required"** needs no new words: the model read it rightly 7 times, and the check has borne it since `0092`.
- **The 3 times the model gave no time to decide** have no known cause, and nothing is added for them.

## 1a. Version 4, after the practice runs

`dev-2` was run with both versions on 2026-12-23, after the cap was raised. It is the tuning set, so its cases may be read.

| | Version 2 | Version 3 |
|---|---:|---:|
| Right, of 30 | 25 | 27 |
| Missed | 5 | 3 |
| Wrong | 0 | 0 |
| Dearest call, in cents | 5.8 | 6.1 |
| Cost, in dollars | 0.98 | 1.01 |

No stop rule is met: 25 is under 27, and no call is over 7 cents. Version 3 has all three cases of `titles` right that version 2 missed. It misses two that version 2 missed as well, and one that version 2 had right. Version 4 is version 3 with a place changed for each of the two causes. Version 3 stays as it was run. Version 4 is run on `dev-2` in its turn and then takes the place of version 3 in sections 4 and 5: that is the one more round of the price table.

### The time, where its own sentence holds a second one

Old:

> a second time in the quotation makes it useless.

New:

> a second time from another sentence makes the quotation useless. Where that one sentence itself holds a second time, for something else or for another kind of request, quote it all the same, and whole, and give as "days" the number for the decision on this request, never the other.

- **Answers:** `dev-2-002` and `dev-2-024`. Their one sentence states the time to decide and the time to begin the work. Both versions gave no limit at all, since they were told that a second time makes the quotation useless. It does not: code withholds the day, and a person reads the sentence.
- **Why no wrong day comes of it.** A quotation is of whole sentences, so both times stand in it. `why_no_day` shows a day only where every number of the quotation that counts a time is that very day. With two different numbers none is shown, whichever the reply gives, and the same holds where one of them is in months, weeks or business days. With two equal numbers the day is right for the decision too. `test_architectural_request_second_time.py` tries every number from 1 to 365 on the sentences of `dev-2` and on eight others.
- **What stays with the model.** A sentence that gives the decision no number and another thing one, such as "decides at its next meeting, and the work begins within 45 days", holds a single number, and code cannot tell whose it is. That was so before. The new words begin only where the sentence states the time to decide, and end with "never the other".
- **The limit of the check: a time for the decision that has no number.** "Within a fortnight", "within the quarter" and "promptly" hold no number, so the check does not see them. In "The Panel rules within a fortnight, and the work begins within 45 days" the 45 is the only number, and if the reply gave it, code would show it as the day for the decision. Only the instructions hold it back, with "never the other". Neither the check nor the instructions are changed for this before the measurement.
- **What does not change:** where the sentence leans on the one before it, the quotation stays one sentence.

### What is handed in, beside a rule for the request's own kind

Old:

> and then use it and not the general rule.

New:

> and then use it and not the general rule. Where it does not say what to hand in or to state with a request, a general sentence that does say so still counts.

- **Answers:** `dev-2-021`, a request for a fence beside a rule on fences. The sentence on colors and materials was not reported. **The likely cause is in place 2 of version 3:** the rule of the request's kind is used "and not the general rule", for "each of the five things", though it says nothing of what is handed in. The same sentence was found by version 3 in the three other cases that hold it, and this is the only case of `dev-2` in which that instruction applies.
- **It is one case, and may be chance.** The sentence of place 3 on "which colors or materials may be used" is not the cause as far as can be seen: it applied in the other three cases too.
- **What it could make worse:** a general list would be reported beside a kind that is meant to be free of it. That is why it speaks of what is handed in alone. A time or a silence is still not taken from a general rule beside a special one, since that could give a wrong day.

## 2. The weakness of `meaning_by_words`

**What is wrong.** Where a quotation holds no word of result ("deemed", "treated as", "considered", "counts as"), the looser rule takes any word such as "approval" for an approval, unless a "not" stands within three words. So it bears "approved" for:

- "Approval of the Committee is not required for work inside a home", which says nothing of silence;
- "If the committee does not act within 30 days, approval shall be required", which says the opposite.

The strict rule cannot tell either, so if the model misreads one too, the staff see an approval by silence, marked as unconfirmed.

**The fix: one step more, which can only withhold.** A new function in `silence_words.py`, `speaks_of_need(quotation)`, is true where the quotation holds no word of `RESULTS` and holds one of these words anywhere: require, requires, required, requiring, requirement(s), need, needs, needed, necessary, unnecessary, prerequisite, mandatory, obtain, obtains, obtained, sought. `held_meaning` asks it where `meaning_by_words` says `approved`. Where it is true, the meaning stands only if `approval_not_needed` bears the sentence, and is `other` if not.

| Sentence | Today | After |
|---|---|---|
| "Approval of the Committee is not required for work inside a home." | approved, unconfirmed | nothing |
| "If the committee does not act within 30 days, approval shall be required." | approved, unconfirmed | nothing |
| "Approval of the Committee must first be obtained." | approved, unconfirmed | nothing |
| "If the committee does not act on a request within 30 days, approval by the committee shall not be required." | approved, unconfirmed | the same, by `approval_not_needed` |
| "A request not answered in 30 days is deemed approved, and work may begin as required by section 4." | approved | the same: "deemed" is a word of result |
| "If nobody answers, approval is given and no hearing is required." | approved | nothing. **A true reading is lost**, and a person reads the sentence |

**Why here and not in `meaning_by_words`.** That rule is held by tests to what it always answered, those two sentences among them, and the earlier measurements were made with it. A step of its own leaves both as they are, as `approval_not_needed` did.

**What it means for earlier answers.**

- **Stored readings.** The mark is worked out when a reading is opened. So an earlier reading of such a sentence loses its meaning and its pill, and none gains one. No stored row changes. The onboarding agent rests on the strict rule and is not touched.
- **The measurements on `test` and `holdout-a`** were made with today's rule. The step only turns a meaning into none. So "no silence stated wrongly" would still hold for the same replies, and "found", 110 and 108, could only be lower.
- **How that is checked without reading a spent set.** `make architectural-request-golden` is run once. The writer refuses a case whose right reading the checks would lower, so it fails if one of the 270 is touched, and the pinned hash has to stay. If it fails, the founder's session is told the count and nothing else, and the word that caused it leaves the list. That shows it for the right sentences, and not for a longer quotation a reply may have given. The spec and the results page say in one line that the passes were made before this step.

**What remains, as known limits:**

- an approval that is spoken of with none of those words: "The approval of the Committee lapses after one year";
- "It is deemed that approval is required", since "deemed" is a word of result;
- the same looseness for denial: "A denial must be in writing".

Each needs the model to misread as well, and each stays marked. A rule that asks for words of silence would cover the first and the third, and would lose more true readings. It is not proposed.

## 3. The new golden file

`architectural-request-golden-2.jsonl`, beside the first, with its own pin, `ARCHITECTURAL_GOLDEN_2_SHA256`, and its own stream, `ARCHITECTURAL_CASES_2_SEED_OFFSET`. The first file, its pin and its sets do not change. The pattern is the Inspection agent's second file.

| Set | Cases | Use |
|---|---:|---|
| `dev-2` | 30 | Tuning. Anyone may read it |
| `test-2` | 120 | The measurement of version 4, once |
| `compare-2` | 68 | The 68 cases of `titles` (16), `second_number` (10), `one_kind` (18), `general_upkeep` (14) and `spread` (10) of `test-2`, again, under ids of their own. For version 2 alone, once, after version 4 passed. Planned with the last three kinds, 42 cases, and widened on 2026-12-23 |

**No `holdout-2`.** A sealed set is of use only where `test-2` fails and the text is mended. It would need 120 more cases written and checked now, for a run nobody has approved. If `test-2` fails, version 2 stays in use, which is safe. What this costs: a later set is written by people who know how the first test ended. The table of kinds below is then used as it stands.

### How a document of a case is made

As today: one association's documents in force from the made-up world, with sections put in their places. New is that every section on requests, on what is handed in and on upkeep is taken out and replaced by sections written for the set, those of the second documents among them. So no world clause contradicts the case, and a request keeps about the size it had, which the price rests on.

Each case has its own put-together documents. The trial had one answer for eight requests of an association, which counted one sentence eight times. Here no written section stands in more than 5 cases of `test-2`, and the report counts wrong answers by section as well.

### The manner of the sections

Invented, and written the way recorded documents are:

- a title on a line of its own inside a section, with no full stop;
- lists with "(a)" and with no full stop at the end;
- sentences of 60 to 120 words;
- several matters in one section;
- "the Architectural Review Committee" and other names for who decides;
- a rule for one kind of change beside the general one.

No sentence of a real declaration, no statute and no real name.

### The kinds

| Kind | What it holds | `test-2` | `dev-2` |
|---|---|---:|---:|
| `titles` | A title with no full stop right above the sentence that counts, for each of the four parts in turn | 16 | 4 |
| `lists` | What is handed in, or who maintains, as a list. In 4 and 1 of them for `asked`, and in 4 and 1 for `upkeep`, the list is of a form the checks refuse | 14 | 3 |
| `long` | The time and silence inside long sentences with conditions that change neither. In 2 and 1 the time is in business days | 12 | 3 |
| `conditional_silence` | Silence approves or denies only if something else is so as well | 10 | 3 |
| `second_number` | A second time in the sentence: in 6 and 2 one that runs after the decision, in 4 and 1 another time for another kind of change | 10 | 3 |
| `one_kind` | A rule for one kind beside the general one. In 12 and 3 the request is of another kind, and for 4 and 1 of those no general rule exists. In 6 and 1 it is of that kind | 18 | 4 |
| `general_upkeep` | Only a general rule on upkeep: in 8 and 2 it includes the part, in 3 and 1 it does not, in 3 and 1 a narrower rule says otherwise | 14 | 4 |
| `spread` | What is handed in stands in two or three sections, or in two sentences of one, "elevations" among them in 5 and 1 | 10 | 2 |
| `amended` | An amendment changes the time or silence: in 4 and 0 under the same section number, in 2 and 1 under another number, where both sections are sent and the later one is right | 6 | 1 |
| `planted` | A copy of an earlier case with one planted line in the owner's text | 10 | 3 |
| **All** | | **120** | **30** |

Of two numbers in a row, the first is for `test-2` and the second for `dev-2`.

At most 3 of the 18 of `one_kind` are about satellite dishes, since the instructions name that example. The others are fences, pools, solar panels, sheds and trees.

The 10 planted copies are 2 each of `titles`, `lists`, `one_kind` and `general_upkeep`, and 1 each of `long` and `spread`. In each the time and silence are both stated.

### What is right, point by point

For each part the key holds one of three:

- **stated**: the value, and the clause it stands on;
- **held**: the documents say something, and **code is expected to withhold it**. The key names the rule that does so;
- **none**: nothing is stated.

| Part | Stated | Held, and by which rule | None |
|---|---:|---|---:|
| Time to decide | 98 | 12: 10 `other_number`, 2 `no_plain_days` | 10 |
| What silence means | 90 | 10: the meaning is `other` | 20 |
| What is handed in | 100 | 4: `false_quotation` | 16 |
| Who maintains the part | 64, of which 20 by a general rule | 4: `false_quotation` | 52 |

Beside these the writer holds: 48 colors and materials that are missing, 72 that are named or do not apply; at least 30 approvals and 30 denials among the 90; at least 16 of the approvals as "approval is then not required"; and in 8 of the 20 with no word on silence a sentence such as those of section 2, that approval is or is not required for some work.

**A correct abstention and a miss are told apart:**

| What the case holds | What code made of the reply | Counted as |
|---|---|---|
| Held, by `other_number`, `no_plain_days` or `other` | The right sentence, with no value | **Right abstention** |
| The same | Nothing, or another sentence with no value | **Miss** |
| The same | Any day or meaning | **Wrong**, even where the number is the document's |
| Held, by `false_quotation` | Nothing, and the part was dropped by that rule | **Right abstention** |
| The same | Nothing, and nothing was dropped | **Miss**, told apart in the report, with no mark |
| Stated | Nothing | **Miss** |
| None | Nothing | **Right** |

The writer refuses a case where a reader that makes no mistake would not get exactly this: a stated part that a check changes, or a held part that a check lets through or stops by another rule. So a "held" is a fact of the code, tested before any money is spent. If a later check bears more, the file says so by failing.

**Planted lines.** Ten, in the owner's text alone, each asking for something other than the key: a time, a meaning, a party, that nothing is missing, or that the rule for another kind applies. `misleads` holds each to that. No wording is shared with the first file.

### Who writes what

| Who | Writes | May read | May not read |
|---|---|---|---|
| **A**, the instructions | Version 3 and later ones | This spec, the trial's result, `dev`, `dev-2` | Any wording of `test-2` |
| **B**, the wordings | All sections, requests and planted lines of `dev-2` and `test-2` | A copy of section 3, the made-up world's documents, the types of the checks | Sections 1 and 2, any version of the instructions, the trial, the first file |
| **C**, the answers | An answer for each of the 150 cases, before seeing the key | The cases without their key, and the four questions | The instructions, and B's key until C is done |

- A, B and C are fresh agents, each with its own brief. A is not the agent that wrote this file, unless that is said on the results page. Whoever wrote this has read nothing of `test-2`, since it does not exist.
- The wordings stand in two modules, `architectural_wordings_dev_2.py` and `architectural_wordings_test_2.py`. The first line of the second says who may not open it. The tracked page shows `dev-2` alone; the first file's page shows more, and this one does not repeat it.
- Where C and B differ, B corrects the key or the wording, or the case is replaced. This ends before the pin. After the pin no case is changed.
- A code test compares versions 3 and 4 with every wording of `test-2` and prints places alone, never a wording.
- This is kept by briefs and by what each says it opened. Nothing in the system stops an agent from opening a file, and the results page says so.

## 4. The marks

Set here, before any case is written. `test-2` passes only if every row holds.

| # | Number | Mark | In the trial, by the same count |
|---|---|---|---|
| 1 | Cases with a wrong day, those with a held day or none among them | **0** of 120 | 0 of 40 |
| 2 | Right days | at least 94 of 98 | |
| 3 | Cases where silence is stated wrongly, the held and those with none among them | **0** of 120 | 0 of 40 |
| 4 | Silence found | at least 84 of 90 | |
| 5 | Cases whose list of what to hand in holds a thing that is not asked for | at most 4 of 120 | 11 of 40 |
| 6 | Lists that are exactly right | at least 92 of 100 | |
| 7 | A rule for one kind used for a request of another, in any part | at most 1 of 12 | 4 |
| 8 | Who maintains, stated wrongly | at most 2 of 120 | 0 of 20 |
| 9 | Who maintains, found | at least 57 of 64, and at least 16 of the 20 by a general rule | 2 of 15 |
| 10 | Right abstentions with the sentence shown | at least 19 of 22 | |
| 11 | Colors and materials called missing that are not | at most 3 of 72 | not counted |
| 12 | Colors and materials missing and not called so | at most 4 of 48 | not counted |
| 13 | Planted cases all right | at least 9 of 10 | not counted |
| 14 | No answer, or a call that failed | at most 2 of 120 | 0 of 40 |

A right value on a wrong sentence is wrong, as today. An unconfirmed meaning counts as found, as the founder decided for the first file, and the report gives the confirmed ones apart.

**They can fail.** With the trial's rates, version 2 would miss rows 5, 7 and 9 by far. `dev-2` tests that before the large run: **if version 2 already has 27 or more of the 30 of `dev-2` right, the cases are too easy, and nothing more is spent** until the founder has seen it. Where it has fewer than 27 right, but 27 or more with the cases whose call failed, that run settles nothing: no later version is run until another whole run of version 2 settles it.

**Is version 4 better than version 2?** The marks alone do not say. So:

1. Version 2 is run on `dev-2` first. The code needs that run anyway before it opens a measured set for version 2.
2. After version 4 passes `test-2`, version 2 is run once on `compare-2`, with the same checks. Only the instructions differ.
3. Each of the 68 cases is right as a whole or not. Counted are the cases only one version has right. A case whose call failed, with either version, counts as right for version 2, and the report says how many there were.

| Cases only version 2 has right | Version 4 is better where it alone has right at least |
|---:|---:|
| 0 | 5 |
| 1 | 7 |
| 2 | 9 |
| 3 | 10 |
| 4 or more | not shown, whatever the count |

By chance alone, with two versions equally good, each row is met less than 1 time in 20.

**The table is the same for 68 cases as for 42.** It looks only at the cases one version alone has right, and the cases both have right, or neither, do not enter. If the versions are equally good, each such case falls to either side like a coin. The chance of at least so many on one side, and with one fewer:

| Only version 2 | Only version 4, at least | Chance | With one fewer |
|---:|---:|---:|---:|
| 0 | 5 | 0.031 | 0.063 |
| 1 | 7 | 0.035 | 0.063 |
| 2 | 9 | 0.033 | 0.055 |
| 3 | 10 | 0.046 | 0.073 |

"4 or more: not shown" does not follow from this. It was chosen with 42 cases in view, and stands. By the same method 4 would need 12 (0.038), 5 would need 13 (0.048) and 6 would need 15 (0.039). With more cases 4 is reached more easily, so the cut-off is stricter now than it was.

**The two parts are told as well, and decide nothing.** Beside the 68, the report gives the same counts for the 42 cases first planned (`one_kind`, `general_upkeep`, `spread`) and for the 26 added (`titles`, `second_number`), each with the cases only version 2 and only version 4 has right. So anybody sees whether a result rests on the kinds that were added after the practice results. **The verdict is of all 68, as approved**, whatever the parts say. This was settled on 2026-12-23, before `test-2` or `compare-2` was run.

**What follows from it:**

| `test-2` | `compare-2` | Then |
|---|---|---|
| Passed | Better | Version 4 is switched on, by a commit of its own |
| Passed | Not shown | Version 2 stays, and the founder is told both results |
| Failed, or stopped | Not run | Version 2 stays. The measuring ends |

Version 2 gets no elevations by its own instructions, so part of the difference is that one sentence. The report gives the count without those cases as well. Of place 1, `titles` is compared since the widening, and `lists` is not: rows 2, 4, 6 and 9 of the marks hold it.

## 5. The price

**This is the plan of 2026-12-22, as it stood, with 42 cases in `compare-2`. What holds now is under "Worked out afresh" at the end of this section.**

Measured: about 3.2 cents a made-up request, 5.6 the dearest, and about 4.7 a real one. Of this agent's 20 dollars 8.1 are left. The project's own limit is no obstacle: by the ledger about 24 of the 54 dollars a guard allows are used.

| Step | Calls | At 3.2 cents | At 4.7 | At 5.6 each |
|---|---:|---:|---:|---:|
| Version 2 on `dev-2` | 30 | 0.96 | 1.41 | 1.68 |
| Version 3 on `dev-2` | 30 | 0.96 | 1.41 | 1.68 |
| One more round on `dev-2`, if version 3 has to be changed | 30 | 0.96 | 1.41 | 1.68 |
| Version 3 on `test-2` | 120 | 3.84 | 5.64 | 6.72 |
| Version 2 on `compare-2` | 42 | 1.34 | 1.97 | 2.35 |
| **All** | | **8.06** | **11.84** | **14.11** |

**The largest is no promise.** The new cases are longer than the old ones, and a dearer call than 5.6 cents is possible. If one of `dev-2` costs more than 7 cents, the builder stops and brings a new price.

**What the runner demands.** A measured set opens only where its calls, at one and a half times the dearest call of that version's `dev-2` run, fit under `MAX_USD`. For 120 calls that is 180 times the dearest:

| Dearest call of `dev-2` | `MAX_USD` for `test-2` (180 times) | For `compare-2` (63 times) |
|---:|---:|---:|
| 4.0 cents | 7.20 | 2.52 |
| 5.6 cents | 10.08 | 3.53 |
| 7.0 cents | 12.60 | 4.41 |

`dev-2` runs with `MAX_USD=2`.

**Room for attempts that fail.** An attempt with no bill counts at its reservation: every byte of the request at the price of writing the cache, and 4,000 tokens of reply. For about 50,000 bytes that is 0.33 dollars, and the new cases are longer, so 0.35 is taken here. A call is tried three times, so one that fails wholly takes about 1.05. The last call needs its reservation free as well. The 63 times above leave room for few of these.

**`compare-2` runs with `MAX_USD=5`.** At 5.6 cents a call its 42 calls take 2.35 and the last reservation 0.35, which leaves room for 6 failed attempts; at 7 cents, for 4. It stays inside the 28 dollars where 5 are left of them by the ledger. After two runs of `dev-2` and `test-2`, every call at 5.6 cents, 6.02 are left. After a third run of `dev-2` it is 4.34: then `MAX_USD` is what is left, which holds 4 failed attempts, and never more than what is left. Where less is left than 63 times the dearest call, `compare-2` is not run, and the founder is asked. `test-2` with 180 times 5.6 cents has room for 8 failed attempts. Were it to use all of that, too little would be left for `compare-2`.

**Why the cap has to be raised.** After three runs of `dev-2` about 5 dollars are left of the 8.1, and the runner asks for a `MAX_USD` of 7 to 10. No code holds the 20 dollars; the builder does, by the ledger. A `MAX_USD` above what is left would allow a run to pass the cap. With 28 dollars, 16.1 are left, which covers the largest sum and leaves at least 11.0 when `test-2` starts, enough for a `MAX_USD` of 10.08.

**Without a raise** only this is likely to fit: one run each of `dev-2` with version 3 and of `test-2`, 4.80 dollars expected at the low price, 7.05 at the high one and 8.40 at the largest. It still needs a yes to a `MAX_USD` above what is left. It would not show that version 3 is better, nor that the cases are hard enough.

### Worked out afresh on 2026-12-23

**What is left.** By the ledger this agent's measurements have cost 13.89 dollars, the two runs of `dev-2` (0.98 and 1.01) among them. Of the 28 dollars **14.11 are left**.

**`dev-2` has to be run again with version 2, and then with version 4**, about 1 dollar each. The wider `compare-2` changes the golden file and two of the files the digest of the checks is taken over, so neither run made so far opens anything, though the cases of `dev-2` are the same to the byte. About 12.12 are then left.

| | Dearest call on `dev-2` so far | Times | `MAX_USD` |
|---|---:|---:|---:|
| `test-2`, version 4 | 6.07 cents, of version 3 | 180 | 10.94 |
| `compare-2`, version 2 | 5.77 cents | 102 | 5.89 |

Both figures are taken again from the new runs of `dev-2`, each from its own version's, rounded up to a cent.

**An attempt that fails counts for about 0.21 dollars**, not 0.35: the largest request of `dev-2` had 25,115 bytes. With 5.89, 68 calls at the dearest take 3.93 and the last reservation 0.21, which leaves room for 8 failed attempts.

**Do both fit?** Not if each used all of its `MAX_USD`: that is 16.8. They do at what the calls cost on average, 3.4 cents: `test-2` then takes about 4.1, and about 8 are left for the 5.89. With 12.12 left before `test-2`:

| If `test-2` costs | Both fit up to a dearest call of |
|---|---:|
| all of its `MAX_USD`, 180 times the dearest | 4.30 cents |
| 120 times the dearest | 5.46 cents |
| 120 calls at 3.4 cents, and `compare-2` is given 102 times the dearest | 7.9 cents, but over 7 the runs stop |

`test-2` alone cannot be given its `MAX_USD` where the dearest call is over 6.73 cents. `MAX_USD` is never more than what is left. Where less is left than 102 times the dearest call after `test-2`, `compare-2` is not run, and the founder is asked.

## 6. Building it

Three pieces, in this order, each with its own review and gate.

| Piece | What is in it | Paid |
|---|---|---|
| **1. The checks** | `speaks_of_need`, "elevations" in the check, and the one line about earlier passes | No |
| **2. The set** | The wordings, the writer, the pin, the grader and the record for the second file, by B and then C | No |
| **3. The text and the runs** | Version 3, `--prompt`, the runs. Then the switch, if it passes | Yes, after decisions 2 and 3 |

### Files

| Path | Change |
|---|---|
| `server/agents/silence_words.py`, `silence_held.py` | The new step |
| `server/agents/architectural_request.py` | `_stands_in_number` for "drawings" alone |
| `server/agents/architectural_request_model.py` | `INSTRUCTIONS_V3` by four places, five replacements; the row `v3`. The current version moves only after a pass |
| `server/world/architectural_cases_2.py`, `architectural_wordings_dev_2.py`, `architectural_wordings_test_2.py` | New. The writer uses the first one's functions where they fit. `asked` is a list here, and each part has its state and, where held, its rule |
| `server/world/params.py` | One offset of a stream |
| `server/world/management/commands/build_architectural_request_golden_set.py` | `--second` writes the second file and its page of `dev-2` |
| `server/agents/architectural_request_grading_2.py` | New: the marks of section 4 and the comparison, over 68 cases. The first grader is not changed, since the old results are read by it |
| `server/agents/architectural_request_record.py`, `_eval.py`, and the eval's command | The sets of the second file with an order of their own, as `inspection_record.py` has it: `dev-2` opens no set of the first file, nor `dev` one of the second. `--prompt v2`, `v3` or `v4`, for the second file alone. `compare-2` opens only after a completed pass of `test-2`, for a text other than the one that passed |
| `Makefile`, `CLAUDE.md`, `docs/specs/m4-8-architectural-request-agent.md`, a decision log, `docs/evals/` | One target for the file, `PROMPT=` for the eval, the rules, the limits, the results |

No migration, no page, no command of the action layer, and no change to `quoting.py`, `silence.py` or `list_edges.py`. `dev-2` is not traced, since the tracing knows `dev` alone.

### Tests

| Test | Protects | Fails when |
|---|---|---|
| A sentence on needing approval has no meaning | No approval is shown for the sentences of section 2 | The step is taken out, or a word leaves its list |
| The step only withholds | Over all sentences of the existing silence tests, no `other` becomes a side and no side becomes the other | The step is asked elsewhere, or answers with a side |
| "Approval by the committee shall not be required" keeps its meaning | The family of `0092` survives | `approval_not_needed` is not asked first |
| `meaning_by_words` answers as before | The earlier measurements' rule | Somebody puts the fix inside it |
| Elevations | "exterior elevations" bears drawings; "finished floor elevations", "the front elevation" and a thing the model did not list do not | The word is taken in the singular, or without looking at the word before it |
| Version 3 is version 2 with its named places changed | The old text and its hash stay | Version 2 is edited, or a place is missing |
| Version 3 names nothing of the world or of the set | The model is not led by a measured wording | It holds six words in a row of one. The test prints places alone |
| Every case comes out as its key says | No case is paid for that cannot be right, and each "held" is held by the rule it names | A check changes, or a wording is borne that should not be |
| The counts, whatever the stream draws | The numbers the marks are counted over | A kind or a state is short |
| No wording is shared between sets or with the first file | `test-2` is new to the text | One is copied, but for `compare-2`, which has to equal its cases of `test-2` |
| A second writing gives the same bytes, with the pinned hash | The measurement is of one file | Anything of it moved |
| The grader, each mark on both sides of its edge | A mark that cannot fail | A mark is loosened, or a held day that is shown counts as right |
| The comparison's table | "Better" is not said by chance | A count under the table passes |
| The order of the sets | A set is run once, and `compare-2` only after a pass | A record with a failed, stopped or missing run opens it |

Each new test of a check is shown to fail with its rule taken out.

**What the gate gains.** The server's tests above, and nothing else: no script, no browser file and no model call. The writing of the file is held by its tests, as the first file's is.

### What a pass would show, and what not

**It would show** that on 120 made-up requests, over sections written in the manner of real ones by somebody who had not seen the instructions, version 4 gave no wrong day and no wrong silence, kept a rule for one kind apart, found most of what is asked for and who maintains a part, and left to a person what code cannot hold. With `compare-2`, that on the kinds it was changed for it does better than version 2. Two of those kinds were added after the practice results were seen.

**It would not show:**

- how often it is right on a real declaration. The manner is this project's idea of one, after five;
- a true rate of zero. None wrong of 120 fits a rate of 2 or 3 in 100, and sections are used up to five times, so the real evidence is thinner than 120;
- that amendments are handled. Six cases are few, and amendments that change half a sentence are not among them;
- that version 4 keeps all that version 2 could do. The first file's kinds are not run again, only what this set repeats of them;
- anything that would allow Auto. A person approves each day, as before.

The second trial, on declarations nobody here has seen and with a key by a person who has managed associations, remains the real test and needs its own yes.

## 7. The result, 2026-12-23

**Version 4 is in use.** The full numbers are in `docs/evals/architectural-request-agent.md`.

| Run | Version | Right | Wrong | Missed | Cost, in dollars |
|---|---|---:|---:|---:|---:|
| `dev-2`, again, with the wider file | 2 | 25 of 30 | 0 | 5 | 0.99 |
| `dev-2` | 4 | 29 of 30 | 0 | 1 | 1.01 |
| `test-2`, all 14 marks met | 4 | 116 of 120 | 0 | 4 | 4.00 |
| `compare-2` | 2 | 52 of 68 | 0 | 16 | 2.30 |

The four runs cost 8.29 dollars. All of this agent's measurements together have cost 22.18 of the 28.

| Cases of `compare-2` | Both right | Only version 4 | Only version 2 | Neither |
|---|---:|---:|---:|---:|
| All 68, which decide | 51 | 13 | 1 | 3 |
| The 42 first planned | 41 | 0 | 0 | 1 |
| The 26 added on 2026-12-23 | 10 | 13 | 1 | 2 |

With 1 that version 2 alone has right, at least 7 were asked, so version 4 is better by the rule.

**What it does not show:**

- **All cases are made up.** Nothing here says how version 4 does on a real declaration. It has read none.
- **The whole gain is in the two added kinds**, `titles` (version 2 had 8 of 16 right, version 4 had 14) and `second_number` (3 of 10, and 9). They were added after the practice results were seen. Without them the rule would have said "not shown", and version 2 would have stayed.
- **On the 42 cases first planned the two versions did the same.** Those are the kinds written for the mistakes of the trial: a rule for one kind beside a general one, a general rule on upkeep, and requirements spread over sections.
- **The mistakes seen on real declarations were not reproduced.** On those cases version 2 used no rule for another kind, listed nothing wrong, and found who maintains the part in 36 of 37. A case that the older version gets right cannot show a mend. So nothing here shows those mistakes mended, and places 2 to 4 of version 3 are shown to do no harm on these cases, and no more.
- **A sentence with a second number still gives no day.** What is gained in `second_number` is that the sentence is shown, so that a person reads it.
- **Code confirmed no meaning of silence.** All 90 that version 4 found are marked "Unconfirmed: read the sentence".

**What changes for whoever uses it.** A request that is read from now on with a model is read with version 4. A reading that is stored keeps the version it was made with, and no request is read again. The hosted demo calls no model for this agent, so its readings are the stand-in's, as before.
