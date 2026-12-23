# Plan: try the ARC agent on a few real declarations

Status: approved by the founder on 2026-12-22: public declarations for this one trial, a cap of 12 dollars, and straight after the release of the ARC model. The five were collected and cleaned the same day. The one run was made that evening: see [Result](#result).

**Changed by the founder later on 2026-12-22: the key is written by OpenAI's Codex and not by the founder.** Codex reads the cleaned documents and the questions alone, twice, each time without the other's answers. So, for the key, the text also goes to OpenAI, which rule 4 below did not allow; the founder asked for it. Where this plan says that a person or the founder writes the key, this paragraph stands instead. What it costs: the reason given below against an AI's key still holds. The trial then shows where two models from two companies agree, and a point on which they differ says that one of them is wrong and not which. Two readings become one key by a rule, written here while the third readings were being made and before two of the three were back: an answer both gave stands; for an association where they differ, Codex reads it a third time, blind like the others, and the answer two of the three gave stands. For one list of what to hand in, the three gave three lists, and each item that two of them hold stands; that was settled before the agent was run. Claude, which is made by the maker of the model under test, compares the readings and changes no answer. The report and the README say who wrote the key. A person who checks the points that differ would make the result worth more.

**The five**, chosen before any reading by the agent: a condominium of 1981 and four associations of homes, of 1990, 2004, 2015 and 2020, in four states. Two have amendments that change wording. Every file was compared with its scan by an AI, and the founder looked at one of the five.

## Why

The agent read 119 of 120 made-up requests right on `test`. This project wrote those documents. All six AI readers, given an industry role, who scored the README on 2026-12-22 asked how it does on real declarations. This trial answers that, on a scale too small to be a score.

It would show where the agent fails on real wording, length and amendments. It would not show how often it is right in general, and the README would say so.

## What is tried

| | |
|---|---|
| Associations | 5, chosen before anyone looks at how the agent does on them |
| Requests | 8 made-up ones for each, 40 in all: fence, roof, paint, solar, planting, door, addition, shed. No real owner's request |
| Documents | The declaration, its amendments and the architectural rules where they are public |
| Model and instructions | `claude-opus-5-5`, version 2, exactly as tested. Nothing is tuned on these |

**How the five are chosen.** From at least two states. At least two with an amendment, one from before 1995, one condominium, and one where silence means denial or is not mentioned. The choice is written down with its reason, and none is swapped afterwards. Older declarations can hold unlawful discriminatory covenants; one that does is not used.

## Rules

1. **Public documents only**: recorded with a county, or published by the association on an open page. No sign-in, no paid copy without the founder's yes, no request to an association.
2. **They stay on the founder's laptop**, in a folder git ignores. Not in the repository, the database, the hosted demo, the tests or Braintrust. Being public does not settle who holds the copyright in a declaration; I found no clear answer, so no text of one is published beyond a short quotation, and only after the founder agrees to it.
3. **No people.** Signature pages, notary blocks and names of owners and officers are taken out before anything is sent.
4. **The text is sent to Anthropic's API** for the run and to no other service.
5. **No association is named** in the README or in any report. It says "a condominium of 1988 in one state".
6. **No advice.** Nothing found is told to an association or an owner.

This is an exception to design rule 4 of `CLAUDE.md`, "Synthetic world only", for this trial alone. The rule stays as it is for everything else.

## Who writes the right answers

A person, before the run, for each of the five: the time to decide, what silence means, what must be handed in, and who maintains the roof, fence, landscaping and doors. Where the documents are unclear, "unclear" is the right answer, and the agent is right if it leaves the point to a person.

An AI's answer key would only show that two models agree. So the key needs the founder, or better, somebody who has managed associations. I can lay out the sections side by side to make it quick, without suggesting an answer.

## What is likely to go wrong

- **Size.** The agent sends at most 200,000 bytes, about 50,000 tokens. A long declaration with its rules can be more, and is then left to a person. That counts as "too long to read" in the result. Raising the limit is a later decision.
- **Scans.** The product takes in text only. The PDFs are turned into text with a tool outside the product, a person compares the sections that matter with the page, and the result says that a person helped here.
- **Amendments.** The product replaces a section only where an amendment has the same section number. Many real ones say "the third sentence of 7.2 is deleted". I expect errors here.
- **Unconfirmed.** Code could confirm 53 of 110 made-up silence sentences. On real wording I expect fewer.

## What it costs

| | |
|---|---|
| Model, expected | About 2 to 4 dollars: near 0.25 dollars for the first request of a long document set, and 2 to 3 cents for each of the seven after it, while the provider's cache holds |
| Model, if the cache never helps | About 11 dollars |
| Cap asked for | **12 dollars**, inside the overall limit of 60 |
| Recorder copies | None. Only free documents are used |
| The founder's time | Reading the architectural and maintenance sections of five associations, once, for the key |

## Steps

1. The founder decides the four questions below (decided on 2026-12-22).
2. I list ten candidates with their source and the reason for each. The founder picks five.
3. I turn them into text and take out the names. The founder looks at one before the rest.
4. A person writes the key. It is locked before the run.
5. I write one small command that runs the agent on that folder and writes its report there. It uses the eval's own request, checks and grading, touches no database and has tests on made-up text.
6. One run of 40 requests. A second run is made only if the first stops for a technical reason, and the report says so.
7. The report gives every miss and every wrong answer. The founder decides what is told, and the README gets the result **whichever way it goes**, with "5 associations, 40 requests" beside it.

A wrong deadline, or silence read backwards, even once, is the first thing in the report. It leads to a fix on made-up cases, never to a repeat on the same five.

## What the founder was asked

Questions 1, 3 and 4 were answered yes on 2026-12-22, and to question 2 the founder said that they write the key themselves. No run is made before it is written and locked. The report says that the key is by the founder, who also built the product.

1. May public declarations be used for this one trial, under the rules above? I recommend yes.
2. Who writes the answer key? I recommend somebody who has managed associations; otherwise you.
3. A cap of 12 dollars? I recommend yes.
4. When? I recommend after the release of the ARC model and before the track record, since this is what every reader asked for.

## Result

One run on 2026-12-22, of the model `claude-opus-5-5` with the second version of the fixed text. All 40 requests were answered, none was too long, and it cost 1.90 dollars. The key was locked before it.

**No wrong deadline, and silence never read wrongly.** That was the first thing to look for.

| Point | Right | Wrong | Missed |
|---|---:|---:|---:|
| Time to decide | 32 | 0 | 8 |
| What silence means | 25 | 0 | 15 |
| What is handed in | 15 | 11 | 14 |
| Who maintains the part, for the four parts the key has | 7 | 0 | 13 |

The time and silence are one answer for an association, counted once for each of its eight requests. Two associations state neither, and there the agent rightly said nothing: 16 of the 32 and 16 of the 25. Three give 30 days, after which silence is approval. Of those 24 requests the day was given for 16 and the meaning of silence for 9, each of the 9 marked as unconfirmed. No reading of silence was confirmed by code.

Of the 7 right answers on who maintains the part, 5 are "not stated". Where the key names somebody, the agent did so for 2 of 15. Over all four points, 41 of the 79 right answers are that nothing is stated.

**The 11 wrong answers are all of what is handed in.** In four, a rule for satellite dishes was taken for a rule for a roof, paint, a door and an addition. In the other seven the list held something the key does not have for that request, and three of them also left something out.

**The 50 misses:**

| Cause | Misses |
|---|---:|
| The model gave the key's answer, and a check of the code dropped it | 18 |
| The list of what is handed in lacked something. In 8 the association asks for "exterior elevations", which the key was told to count as drawings, while the agent is told to list a thing only where the sentence asks for it by that word: the two were given different definitions | 14 |
| The model said that silence means something other than approval or denial. The section approves on a condition: the neighbours are told, and nobody sues within 10 days. The fixed text tells it to answer so where silence depends on a condition, so it followed its instructions | 8 |
| The model found no sentence on who maintains the part | 7 |
| The model gave no time to decide | 3 |

Of the 18: in 6 a quotation was refused because a title or an entry of a list stands beside it with no full stop, in 5 a day was withheld because the sentence holds a second number, and in 7 the meaning of silence was held back, since the section says that approval "shall not be required", a wording the code does not know. Of the 6, 4 come from one title that was left inside its section when the PDF was turned into text: that is the preparation and not the document.

**What it does not show.** The key is an AI's. It was not checked by a person, and a point on which the two differ does not say which is wrong. Five associations and 40 requests give no rate. The text was prepared outside the product and compared with the scans by an AI.

**What follows.** The checks and the fixed text are changed on made-up cases alone. These five are spent: they are not run again.
