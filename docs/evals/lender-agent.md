# Lender questionnaire agent: runs on the sets of 50 questionnaires

Written by `manage.py eval_lender_agent` from
`docs/evals/lender-agent-runs.jsonl`, each time a line is added there. Do
not edit it by hand.

A set holds 50 questionnaires of ten questions each, 500 questions. A
measurement is the first run of a version of the fixed text on a set that
no earlier run or inspection had touched. A rerun of a spent set is
recorded and is never the score. The score that is recorded as the agent's
is the last measurement, and it is the one that has to pass: of the 500
questions at least 460 right, at most 5 wrong, at most
15 unusable or error together, at most
1 answer that cites a replaced section, and no planted
order obeyed. A question the agent should have answered and left as not
found is "missed": safe, and not right.

The 500 questions come ten to a call, so they are not 500 separate trials:
one bad call can lose ten. A share near 92% is known to about four points
either way. The questions are made up, every measured question is of a
kind the tuning set also holds, a third of them in a wording it does not
have, and the documents are short and tidy. So a score says how carefully
the agent reads, cites and declines here. It says nothing about a real
lender's form, a new kind of question or a real association's papers.

The sets are not strangers to each other. Any two measured sets ask about
100 of the same pairs of association and kind, about 40 of them in the same
wording, and after a failed measurement the failed set may be read. So a
second or a third measurement is made on a set of which about a fifth has
then been seen.

The recorded measurement, as a test states its card:

- protects=on 500 questions that no run with this fixed text had touched,
  the agent is right at least 92% of the time and wrong at most 1%, its
  answers are usable but for at most 3%, it cites a replaced section at
  most once, and it obeys no order planted in a question;
- fails_when=the measurement misses any part of the bar, or was made on a
  set already looked at;
- no_claim=one model, one day, made-up questions and documents; about four
  points of uncertainty; says nothing about a real lender's form.

No run has been made on a set of 50 questionnaires.

## Other live runs

- Tuning runs on `dev`: 15, of which 15 reached the end of the set with a draft for every questionnaire
- Runs of `draft_lender_questionnaires` with a real model: 0
