# 0093: a sentence that says that approval is needed has no meaning of silence, and "elevations" bears drawings

Date: 2026-12-22
Decided by: "elevations count as drawings, in the check" is part 2, point 3 of `docs/plans/2026-12-22-arc-after-the-trial.md`. The step on needed approval is part of the founder's yes of 2026-12-22 to fixing the agent's document checks. It was named to the founder as being built, at no model cost, before the yes to the paid test of the same spec, M4-8-4, "the instructions after the trial". The words "seek", "obtaining", "compulsory", "mandate" and their forms, and "pre-requisite" with a hyphen, were added after a first look at the build.

## What was wrong

- Where a quotation holds no word of result ("deemed", "treated as", "considered", "counts as"), the looser rule `meaning_by_words` takes any word of approval for an approval, unless a "not" stands within three words. So it bore "approved" for "Approval of the Committee is not required for work inside a home", which says nothing of silence, and for "If the committee does not act within 30 days, approval shall be required", which says the opposite. Where a model misread one too, the staff saw an approval by silence, marked as unconfirmed.
- A rule that asks for "exterior elevations" asks for drawings. Code took the thing out again, since the word "drawings" does not stand in the sentence.

## Decision

1. **One step more, which can only withhold.** `speaks_of_need` of `server/agents/silence_words.py` is true where a quotation holds no word of result and says anywhere that something is required, needed, necessary, a prerequisite, mandatory, mandated or compulsory, or is to be obtained or sought; the words are written out there. `held_meaning` asks it only where `meaning_by_words` says `approved`. The meaning then stands only if `approval_not_needed` (decision log `0092`) bears the sentence, always unconfirmed, and is `other` if not. The step is of the looser rule alone: where the strict rule reads an approval in the quotation and its section, the meaning stays confirmed, as in "If the Committee does not respond within the required time, the request is approved." The first build withheld that too; a review found it.
2. **`meaning_by_words` is not changed.** Tests hold it to what it always answered, and the measurements were made with it.
3. **"Elevations" bears drawings**, in the plural alone, unless the word right before it is "ground", "grade", "finished", "floor", "existing", "spot" or "topographic", which tell a height. A thing still stands only where the model lists it. Version 2 of the fixed text, which is in use, does not tell the model that elevations are drawings, so this only keeps code from taking them out.

## What it costs

- True sentences are lost, for a person to read, where the strict rule cannot read them. The likely one in real documents is a time that runs from papers that are "required": "If the Committee fails to respond within 30 days after receipt of all required documents, the application is approved." It was shown as an unconfirmed approval and now has no meaning. So has "If nobody answers, approval is given and no hearing is required." How often real documents say so was not measured. No sentence of the silence tests that stood before this step lost its meaning.
- The mark is worked out when a reading is opened. So an earlier reading of such a sentence loses its meaning and its pill, and none gains one. No stored row changes. The onboarding agent rests on the strict rule and is not touched.
- The passes on `test` and `holdout-a` were made before this step. The step only takes a meaning away, so "no silence stated wrongly" would still hold for the same replies, and what was found could only be fewer. The golden file was written again with it: the same bytes and the pinned hash, so none of the 270 right readings is touched. That shows it for the right sentences, and not for a longer quotation a reply may have given.

## What remains

- An approval that is spoken of with none of those words still has a meaning where a model misreads it: "The approval of the Committee lapses after one year". So has one with a word that is not on the list, such as "Approval is a must for each fence".
- "It is deemed that approval is required", since "deemed" is a word of result. So is "considered", which can be an ordinary verb: "Once the request is considered, approval of the Board is required" keeps its unconfirmed approval where a model misreads it.
- The same looseness for denial: "A denial must be in writing".
- A height said in other words is taken for drawings where the model lists them: "elevations of the ground", "ground-level elevations". The card then says that they ask for drawings, and a person looks. "The grade, elevations and samples" is refused, since only the word right before is looked at.
- Such a height can also take the place of the true source. A thing is named once, under the first section that asks for it, so where an earlier section speaks of heights and the model lists drawings for it, the card shows that sentence and not the later one that asks for drawings.
- "Existing elevations" is refused, though a rule can truly ask for drawings of the house as it stands. The drawings are then not named, unless the quotation asks for them in another word.

Each of the first three needs the model to misread as well, and each stays marked. A rule that asks for words of silence would cover the first and the third, and would lose more true readings. It was not built.
