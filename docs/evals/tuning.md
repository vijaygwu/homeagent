# Tuning runs: searches for a candidate text

Written by `manage.py tune_inspection_agent` and `manage.py
tune_check_inspection_agent` from `docs/evals/tuning-runs.jsonl`, each
time a line is added there. Do not edit it by hand.

A tuning run is a search on made-up cases for a candidate text. It starts
from a version of an agent's fixed text. An optimizer is shown the cases
of one set, three at a time, with what the agent's own grader found
wrong, and proposes other texts; each text that wins its three cases is
asked every case of a second set. The cases are drawings of made-up homes
with made-up rules, written by this project's own code.

A candidate is a text for a person to read. It changes nothing: no fixed
text, no request and nothing the product runs. It becomes a version only
by a person's change to the code, with the agent's own tests of its fixed
text and a live run of its tuning set.

A count on the set a run scores its texts on, `tune` or `tune-2`, is the
count the text was chosen by. It is no count of how good the text is: a
text chosen on a set is not judged on it. A check asks the starting text
and the candidate on a third set, which no run scores a text on.

Each text is asked once for a case. How far one text differs from itself
between two passes is not known, so a difference of a few cases, in a run
or in a check, may be chance. Nothing on this page was measured on a set
of 200, and no figure here says what an agent scores.

## Run 20261204T200928403098Z

- Date: 2026-12-04
- Agent: `inspection-agent`
- Starting text: `v1` (SHA-256 `c70f0a3d3d392666fa7553d0e71af6c04152bef0eac32289bb139499975fc870`)
- Model: `claude-opus-5-5`; the model that proposes: `claude-opus-5-5`
- Shown `dev`, scored on `tune`, with `check` held back
- Golden file SHA-256: `3c604c2f676e39dbe4323a69cb32852e8060c97bdf14732f2846ff72eabadd32`; tune file SHA-256: `fbac609894d4fa0e3188b22338f1d80d4b354ca827e52c5c5377e314eebeeef0`
- Budget: 400 rollouts; limit: 12 dollars
- DSPy 3.5.0, GEPA 0.1.4
- Ended: full score: a text that is not the starting text has every case of the set it is scored on right
- Rollouts: 132, of which 132 were sent
- Proposals: 2; gave no text: rule_wording 1
- The starting text: 52 right on `tune`; the best text: 60 right on `tune`
- Candidate: put forward (SHA-256 of its fixed text `4d5e00e0bef030b11e8fe00f4c4b25e29cbfdd1d14f769d4a6000f3bdd866cb5`)
- Tokens: input 96447, output 26108, cache read 302298, cache write 23776
- Cost: 1.087341 dollars, by the project's own ledger; the provider's bill is the authority

### Check 20261204T201659952006Z

- Date: 2026-12-04
- Model: `claude-opus-5-5`
- Set: `check` (tune file SHA-256 `fbac609894d4fa0e3188b22338f1d80d4b354ca827e52c5c5377e314eebeeef0`)
- Limit: 3 dollars
- The starting text: right 50, false finding 0, missed 10, passed as clean 0, unusable 0
- The candidate: right 60, false finding 0, missed 0, passed as clean 0, unusable 0
- Rollouts sent: 120
- Each text was asked once for each case. How far one text differs from itself between two passes was not measured, so a difference of a few cases may be chance.
- Tokens: input 80274, output 17997, cache read 289118, cache write 9124
- Cost: 0.784530 dollars, by the project's own ledger; the provider's bill is the authority
