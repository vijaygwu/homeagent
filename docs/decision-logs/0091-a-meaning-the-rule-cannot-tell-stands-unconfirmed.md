# 0091: a meaning of silence the rule cannot tell stands, marked "Unconfirmed"

Date: 2026-12-22
Decided by: the founder, who approved the "unconfirmed" state on 2026-12-22, before any run of the model; built for part 2 of build 2 of `docs/specs/m4-8-architectural-request-agent.md`.

## What was wrong

What a model says silence means was kept only where the strict rule of `server/agents/silence.py` agreed. The rule knows a written list of plain wordings and calls every other sentence `other`, so many true readings were lowered to "Read the sentence". A looser rule let false ones through as settled.

## Decision

1. Where the rule agrees with the model, the meaning is confirmed and stands with no mark.
2. Where the rule cannot tell, the looser rule that stood before it is asked of the same quotation: `meaning_by_words` of `server/agents/silence_words.py`, which reads words and not sense. Where it agrees with the model, the meaning stands, marked "Unconfirmed: read the sentence", with its sentence under the mark.
3. Everything else is `other`, for a person: the looser rule does not bear the meaning, the quotation ends at a stop that may not end its sentence ("deemed approved by Hale Inc.", where the section goes on "only if the owner asks again"), the strict rule names the other side, of the quotation or of its whole section, or the model says `other`. So "not deemed approved", read by a model as an approval, says nothing. Nothing is shown that the looser rule alone would not have shown, and so a meaning the strict rule bears and the looser one does not is `other` too.
4. Every other check of the quotation stands: it is word for word, in a section in force.
5. Nothing takes an unconfirmed meaning as settled. The list's pill **Silence approves** is for a confirmed one alone, and an unconfirmed approval has **Silence may approve: unconfirmed** in its place, so that the list keeps its warning. That pill, like the label "Unconfirmed: read the sentence", is the founder's decision of 2026-12-22. The log's payload carries the mark. The proposed day, Work and the run's page hold no meaning at all, and the owner sees nothing of it.
6. The onboarding agent rests on the strict rule alone, as before.

## How the test counts it

**The test counts a right unconfirmed meaning as found, toward "at least 107 of 110", and a wrong one as wrong, under "none".** The reason: the staff are shown what the model read, so that is what is measured, and a wrong one misleads them whether it is marked or not. The price: a pass does not say how many meanings the rule confirmed. A run's report, its line of the record and the results page give the four numbers apart, beside the bar's own. No bar, no case and no hash changed, and this was written before any run.

## How it is kept

No column and no migration. `held_meaning` of `server/agents/silence_held.py` works the mark out from the stored quotation and its section, neither of which ever changes, wherever a meaning is read. So a later change of either rule can change the mark of an earlier reading, or lower it to `other`. The looser rule answers as it did while it was the one rule, and a test holds it to that.

## What remains

- About half of the right readings will be marked. Of a reader that makes no mistake, the strict rule confirms 53 of 110 on `test` and 20 of 28 on `dev`, and the other 65 are shown, marked. These are counts of the golden file and of no model.
- A wording that both the looser rule and the model read backwards is shown, marked: "a request not answered in 30 days is deemed approved once the owner asks again", read as an approval. The mark and the sentence under it are all that says so.
