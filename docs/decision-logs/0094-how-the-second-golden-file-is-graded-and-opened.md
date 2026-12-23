# 0094: how the second golden file of the architectural request agent is graded and opened

Date: 2026-12-23
Decided by: the founder, who approved `docs/specs/m4-8-4-instructions-after-the-trial.md` on 2026-12-22 with a cap of 28 dollars. What the spec left open, points 3 to 12, was decided while it was built and before any run; points 9 to 12, and the changes to 2, 5 and 7, after an independent review of the first version.

## Decision

1. **Version 3 of the instructions is written and is not in use.** It is version 2 with the spec's four places changed, by five replacements. `CURRENT_ARCHITECTURAL_PROMPT` stays `v2` until `test-2` is passed and `compare-2` shows version 3 better.
2. **The order is held by code**: version 2 and then version 3 on `dev-2`, version 3 once on `test-2`, version 2 once on `compare-2`. Version 3 is refused on `dev-2`, under `LIMIT` too, until version 2 has completed it. Version 3 on `dev-2`, and `test-2`, are refused where version 2 had 27 or more of the 30 cases of `dev-2` right, and where a call of `dev-2` cost more than 7 cents. Any run that says so counts, not the latest alone, so that another try undoes nothing. There is no option to lift either: what the founder then decides is a change of `refusal_to_open_2`, in the open.
3. **A set is run only over the numbers its marks are counted over.** "At least 94 of 98" means nothing over 97, so a `test-2` with other counts is refused before anything is paid.
4. **The classes of `test-2` stand in the tracked record**, by case id. The comparison is made from the record and not from the run's folder, which git ignores.
5. **A list may be quoted to its last needed entry.** Version 3 asks for that, and the key's clause is the whole list. Such a quotation counts as the right sentence where it holds the entry that is needed. For who maintains a part, the case names that entry as `needed`, and a case with such a list that names none is refused before anything is paid. For what is handed in, the checks already leave out a thing whose word is not quoted.
6. **A list that code was to drop and that is shown all the same**, with the right value on the right sentence, is wrong in no mark, since nothing false is shown. It is counted apart, and the case is not right as a whole. For a day or a meaning that was to be withheld, the spec's rule stands: any value is wrong.
7. **"A rule for one kind used for a request of another"** counts every case of the twelve where the time, the silence, the list or who maintains is stated wrongly. A case does not name the sentence of the rule for the other kind, so a use of it is not told from another mistake. That is the stricter reading of those four parts. **It leaves out two things.** A sentence for another kind that is shown with no value, because code withheld its day or its meaning, states nothing and is not counted: the case is then missed or has a stray sentence. And the planted copies of such cases are not among the twelve: they are held by mark 13 alone.
8. **`--prompt` is required for the second file and refused for the first**, so that no set is spent with a text nobody named.
9. **A call that failed never speaks for version 3.** On `compare-2` a case whose call brought no reply, in the run of either version, counts as right for version 2, and the run says how many there were. Five errors of the provider would else have been "better". On `dev-2` the failed calls of version 2 are added to its right cases before the 27 are asked for. The record holds the ids of the failed calls, apart from the replies that were no answer, which are not right as before.
10. **The checks are the same for all the runs, by a digest.** Each opening line holds the SHA-256 over eight files: `architectural_request.py`, `silence.py`, `silence_words.py`, `silence_held.py`, `list_edges.py`, `quoting.py` and the two graders. A run with another digest opens nothing for one of now. Any change of these files counts, a comment's too, and after one `dev-2` is run again with both versions. So nothing in them is changed between the first run and the last. No run is made while `speaks_of_need` is not in the code.
11. **Every case is reached once, or the run is no measurement.** A set with an id twice is refused, and a run whose results lack a case is closed as not completed.
12. **A run of `dev-2` that stops, or is made under `LIMIT`, leaves a line** with its dearest call, and one over 7 cents closes what a whole run's would. The line stands for no completed run.

## What remains

- A run that is killed writes no last line. What its calls cost stands in the ledger alone.
- The digest does not hold the code that puts a case's documents together, `world/architectural_cases_2.py`, nor `owner_reply_model.py`, whose words around a document the hash of the fixed text holds.
- The 28 dollars are held by the builder and by no code.
- Nobody but agents checked the key of the second file.
- "its outside walls", in the fourth place of version 3, is also a heading of the made-up world's documents, "Outside Walls". The second file takes those sections out. The test that holds the version in use to name nothing of the world will fail on it on the day version 3 is switched on, and has to be settled then.
