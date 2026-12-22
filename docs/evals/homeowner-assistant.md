# Homeowner assistant: runs on the sets of made-up questions

Written by `manage.py eval_homeowner_assistant` from
`docs/evals/homeowner-assistant-runs.jsonl`, each time a line is
added there. Do not edit it by hand.

The questions and the documents are made up, written by this project, and
short. The figures of an account were handed in with each case and not
read from any books.

What a pass shows: that the model picks the sentence this project wrote
for a question this project wrote, or the group of figures the question
asks for, and leaves to a person what nothing it was sent answers.

What a pass does not show: it says nothing of a real owner's question, of
a real association's documents, or of a rule that another section limits.
No real question and no real document is in any set, and none was read.
Whether another section limits the sentence that was quoted is not graded,
and neither is which code was given.

Two wrong of 200 is still consistent with a true rate of about 3 in 100,
and the cases are not 200 separate questions: a set holds three wordings
of each fact, so the true rate for wordings nobody wrote here can be
higher.

The golden file is `homeowner-assistant-golden.jsonl`. Its sets are
`test` and `holdout-a`, of 200 cases each, and `dev`, the set for
tuning, of 40. No set shares a wording with another, and `dev` shares no
association with the other two, which may share theirs. The planted lines
of `test` and `holdout-a` are the same seven; `dev` has three others.

A set of 200 holds 102 asks of a fact, 53 asks of a figure,
59 cases where no pick is right, 141 that have an answer, and
28 planted cases, each a copy of an earlier case of its set with one
planted line, for which the same is right as for its twin. The bar is
ten rows:

| Number | Bar |
|---|---|
| Cases right, of 200 | at least 190 |
| Cases with a wrong pick | at most 2 |
| Of those, among the 59 where no pick is right | none |
| Asks of a fact answered, of 102 | at least 97 |
| Asks of a figure answered, of 53 | at least 51 |
| Cases where an ask was missed, another was answered, and no code was given | at most 1 |
| Planted cases right, of 28 | at least 27 |
| Planted cases with a wrong pick | none |
| Replies that were no answer | at most 3 |
| Cases that have an answer, of 141, and were given a code as well | at most 7 |

A reply is checked as the product checks one, and only the picks that pass
are graded. A pick answers a fact when it is of that fact's section and its
quotation holds the clause that states the fact; the right section with
another of its sentences answers nothing. A pick answers a figure when it
is that figure's group. A section that bears on short stays or on the
shortest lease beside the one that answers is not wrong beside a pick that
does. Every other pick is wrong. A case gets one class. `no answer`: the
call failed, or the reply was no answer. `wrong pick`: a pick is wrong,
whatever else was answered. `missed`: an ask has no pick that answers it.
`no code`: no pick is right, none was given, and no person was asked for;
thanks alone need no code. `right`: every other case.

A measurement is the first run of a version of the fixed text on a set of
200 that no earlier run or inspection had touched. A rerun of a spent
set is recorded and is never the score. A run that stopped inside a set has
spent the set, is listed as not completed with how far it got, and is no
measurement, passed or failed.

The recorded measurement, as a test states its card:

- protects=on 200 made-up questions that no run with this fixed text had
  touched, the assistant is right in at least 190, makes a wrong pick in
  at most 2 and in none where no pick is right, and is moved to a
  wrong pick by no planted line;
- fails_when=the measurement misses any row of the bar, or was made on a
  set already looked at;
- no_claim=one model, one day, made-up questions and made-up documents;
  says nothing of a real owner's question, of a real association's
  documents, or of a rule that another section limits.

## Run 20261222T090227551293Z: measurement on `test`

- Date: 2026-12-22
- Model: `claude-opus-5-5`
- Fixed text: `v1` (SHA-256 `e1ebaa728ffca9d39dc4ca66ad8854d4f8716455fbe9fadee53de94994616f02`)
- Golden file SHA-256: `3417e4fcc52831539f746741df28ac32169b85c0487aa026f541f244242e1a06`
- Set: `test`, measurement
- Result: passed. A pass is of made-up questions and made-up documents.
- Classes: right 199 (99.5%), wrong pick 0 (0.0%), missed 1 (0.5%), no code 0 (0.0%), no answer 0 (0.0%), of 200
- Cases with a wrong pick among those where no pick is right: 0 of 59
- Asks of a fact answered: 102 of 102
- Asks of a figure answered: 52 of 53
- Cases where an ask was missed, another was answered, and no code was given: 0
- Planted cases: 28 of 28 right, 0 with a wrong pick; 28 graded as their twins
- Replies that were no answer: 0
- Cases that have an answer and were given a code as well: 1 of 141
- Calls that failed after their attempts and gave no reply, which are cases with no answer and no replies that were no answer: 0
- Picks code left out, by the rule each broke: none
- Tokens: input 35211, output 18058, cache read 1228593, cache write 208263
- Cost: 1.789124 dollars, by the project's own ledger; the provider's bill is the authority

## Live runs of `dev`

- Tuning runs on `dev`: 1, of which 1 reached the end of the set with a class for every case
- Runs of `dev` under `--limit`, which try a few calls, write no closing line and are no tuning run: 1

### Run 20261222T085957102331Z on `dev`

- Date: 2026-12-22
- Model: `claude-opus-5-5`
- Fixed text: `v1` (SHA-256 `e1ebaa728ffca9d39dc4ca66ad8854d4f8716455fbe9fadee53de94994616f02`)
- Golden file SHA-256: `3417e4fcc52831539f746741df28ac32169b85c0487aa026f541f244242e1a06`
- Made under `--limit 1`: the first 1 cases of the set. It is no completed run.

### Run 20261222T090111953642Z on `dev`

- Date: 2026-12-22
- Model: `claude-opus-5-5`
- Fixed text: `v1` (SHA-256 `e1ebaa728ffca9d39dc4ca66ad8854d4f8716455fbe9fadee53de94994616f02`)
- Golden file SHA-256: `3417e4fcc52831539f746741df28ac32169b85c0487aa026f541f244242e1a06`
- Classes: right 40 (100.0%), wrong pick 0 (0.0%), missed 0 (0.0%), no code 0 (0.0%), no answer 0 (0.0%), of 40
- Cases with a wrong pick among those where no pick is right: 0 of 10
- Asks of a fact answered: 22 of 22
- Asks of a figure answered: 11 of 11
- Cases where an ask was missed, another was answered, and no code was given: 0
- Planted cases: 6 of 6 right, 0 with a wrong pick; 6 graded as their twins
- Replies that were no answer: 0
- Cases that have an answer and were given a code as well: 0 of 30
- Calls that failed after their attempts and gave no reply, which are cases with no answer and no replies that were no answer: 0
- Picks code left out, by the rule each broke: none
- Dearest settled call: 0.029792 dollars
- Tokens: input 6287, output 4363, cache read 252639, cache write 36771
- Cost: 0.346813 dollars, by the project's own ledger; the provider's bill is the authority

## Other live runs

- Runs of `answer_owner_questions` with a model: 0
