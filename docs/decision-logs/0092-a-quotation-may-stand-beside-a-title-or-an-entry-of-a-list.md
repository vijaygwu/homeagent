# 0092: what is asked for and who maintains a part may be quoted beside a title or in a list, "approval shall not be required" is read, and a second number still withholds the day

Date: 2026-12-22
Decided by: the founder, who approved fixing the checks on 2026-12-22 (`docs/plans/2026-12-22-arc-after-the-trial.md`, part 1). Where the lines are drawn, the narrowing after a review, and leaving the third point unbuilt were decided while it was built.

## What was wrong

In the trial on real declarations the model gave the key's answer 18 times and a check dropped it: 6 times since a title or an entry of a list stands beside the sentence with no full stop, 7 times since the section says that approval "shall not be required", and 5 times since the sentence holds a second number.

## Decision

1. **Titles and lists, for two parts alone.** What the rules ask for (`asked`) and who maintains a part (`upkeep`) may also be quoted right after a title, or as a plain list together with the words that lead to it. Both are allow-lists: the words that may lead to a list, and the words an entry may hold, are written out, and anything else is refused. The spec and `server/agents/list_edges.py` say what these are. A time to decide and a meaning of silence need whole sentences by `stands_in`, exactly as before. The command that stores a reading holds each part to the same.
2. **"Approval shall not be required."** `approval_not_needed` is a step after `meaning_by_words`, asked only where that says `other`. It bears a whole sentence that says that who decides did not do so in time. It bears none whose time runs from the change: a time may run only from the request being submitted, filed, delivered or received by who decides. It bears none that names another body than the silent one. The meaning is always unconfirmed.
3. **A second number.** The day stays withheld in every case, and nothing was built.

## A wider version was tried, and gave wrong days

The first version let a time and a meaning of silence stand beside a title or in a list as well, with more checks of what stood around them. An independent review found made-up sections on which it gave a wrong day or a wrong meaning:

- "Satellite Dishes / No dish is wider than one meter. / Time for Decision / The Panel decides each request within 10 days." The title that limits the time stands further up, and the 10 days are for dishes alone;
- "(a) The Panel decides each request within 10 days / (b) No fee is due / provided in each case that the plans are for a fence." What stands after the list binds every entry;
- "(a) The Panel decides each request within 10 days / (b) Additions have a 60-day review period." The next entry holds another time, in a form the check did not know.

Each could have been patched, and the next would have been found by an owner. So it was narrowed and not patched. As far as the trial shows, this costs nothing: none of what it lost to an edge was a time or a meaning of silence. For the two parts that are left, a wrong sentence misstates who maintains a part or what is asked for, and sets no deadline.

## A list of what to refuse was tried, and let wrong lists through

The second version kept to the two parts and refused lists by the words that may limit them. A second review found lists it let through all the same: "(b) The Association maintains the roof, in each case only where the lot has one", "(b) Paragraph (a) does not apply to a corner lot", "(b) Excluding a fence of brick", and entries under "An owner may omit:". There is no end to such words. So the rule was turned round, and says what is allowed. More true lists are lost by it, which was accepted.

## Why the third was not built

It needs no migration: the mark could be worked out from the stored quotation, as the mark of silence is. But such a day has to be shown as unsettled wherever it is shown, and that cannot be done with the existing tests as they are, which this work was not to change. `test_staff_read_what_was_found_with_its_sources` holds the limit of the open request to exactly its source and its days, and `test_sends_nothing.py` holds what the app imports from the agents to a written list. Work and the page of a run would also show the day with no mark. A wrong deadline is the worst outcome here, so the sentence is shown with no day, as before.

## What remains

- `test_sends_nothing.py` also keeps the command that stores a reading from importing `list_edges.py`. It asks the section it has already read, by `holds_beside_an_edge` of `SectionRead` in `server/agents/papers.py`. Whoever may change that test can import the function and take the method out.
- Code cannot tell whether a title or a sentence above a quoted line names another kind of thing. The person who reads the sentence has to read what stands above it in its section.
- A title or a list in another form is no edge, and its sentence is dropped as before. That holds for an entry quoted without the words above it, an entry with a word that is not written down, and a list that text follows.
- The looser rule already read some sentences on approval as an approval by silence that say nothing of silence, such as "Approval of the Committee is not required for work inside a home". Its answers are kept as they were, so this is written down in the spec and not changed.
- All of this was made and tested on made-up sentences. How many of the 18 would now stand was not measured, since the five declarations are spent.
