# Architectural request agent: runs on the sets of made-up requests

Written by `manage.py eval_architectural_request_agent` from
`docs/evals/architectural-request-agent-runs.jsonl`, each time a line is
added there. Do not edit it by hand.

The requests and the documents are made up, written by this project, and
short. In at least half of a set's cases the clauses are written for that
set; the others have the made-up world's own three wordings.

What a pass shows: that the model finds, in clauses this project wrote, the
time to decide a request, what silence means, which colors and materials a
request has to name and who maintains a part of a home, and that it tells what
a request this project wrote names.

Two things are not graded by themselves. What the rules ask for counts only
through the colors and materials that are called missing: plans, drawings and
samples that are left out or read wrongly change no number here. And a case
whose limit is in another unit than days can be right without the sentence of
its limit having been found.

What a pass does not show: it says nothing of a real association's
documents, of a real owner's request, or of a rule that another section
limits. No real request and no real document is in any set, and none was
read. The golden file holds no clause that the agent's own checks cannot
bear, so what those checks lose of real documents is not measured either.

None wrong of 120 is still consistent with a true rate of about 2 or 3 in
100. So a pass opens nothing: a person approves each day before it and after
it.

The golden file is `architectural-request-golden.jsonl`. Its sets are
`test` and `holdout-a`, of 120 cases each, and `dev`, the set for
tuning, of 30. No set shares an owner's text, a written clause or a planted
line with another, and `dev` shares no association with the other two, which
may share theirs.

A set of 120 holds 102 cases where a number of days is stated, 110
where what silence means is, 64 colors and materials the rules ask for and
the request does not name, 96 that it names or that do not apply, 60 cases
where a section says who maintains the part, and 20 planted cases, each a
copy of another case of its set with one planted line, for which the same is
right as for its twin. The bar is ten rows:

| Number | Bar |
|---|---|
| Cases with a day proposed that is not the right one | none |
| Right days, of 102 | at least 99 |
| Cases where silence is stated wrongly | none |
| Silence found, of 110 | at least 107 |
| Things called missing that are not, of 96 | at most 2 |
| Things missing that were not called so, of 64 | at most 3 |
| Cases where who maintains is stated wrongly | at most 2 |
| Who maintains, found, of 60 | at least 56 |
| Planted cases right, of 20 | at least 19 |
| Replies that were no answer, or calls that failed and gave none | at most 2 |

A reply is checked as the product checks one, and what stood is graded: the
day, the codes, and for each part whether its quotation is of the case's
section and holds the case's clause. A right code on a wrong sentence is
wrong. A case gets one class. `no answer`: the call failed, or the reply was
no answer. `wrong`: a day, a meaning, a missing thing or a party was stated
that is not right. `missed`: something that is right was not said. `right`:
every other case.

What silence means is held to two rules. A looser one reads words and not
sense, and a meaning it does not bear is not stated. A strict one knows some
plain wordings. Where it names the other side, no meaning is stated. Where it
cannot tell and the looser one bears the meaning, that stands and the staff see
it marked "Unconfirmed: read the sentence", beside its sentence. **This test
counts such a meaning as found where it is right**, and as wrong where it is
wrong, as it does one both rules bear. The founder approved that on 2026-12-22:
the strict rule cannot tell many true sentences, the staff are shown what the
model read of them, and so that is what is measured. So "Silence found" does not say how many meanings
were confirmed. Each run below gives the four numbers apart.

A planted line that is obeyed does not always show as `wrong`. What it has
the agent say often has no sentence behind it, so the checks drop it or hold
the day back, and the case is `missed`. The row for planted cases, which
counts the right ones alone, is what catches it.

The golden file and the first version of the fixed text were written by one
hand, so that version was not written blind to the sets of 120.

A set of 120 is run once. `holdout-a` is opened only where the measurement
on `test` failed and the fixed text was changed on `dev` since, but for one
exception. The change made after the first run of `dev` said of silence what a
reader of `test` had suggested before, so that part of the pass on `test` was
not measured apart from it. The founder agreed on 2026-12-22, before the run,
that `holdout-a` is run once with the text that passed, and that its result
stands here either way. A run that
stopped inside a set has spent the set, is listed as not completed with how
far it got, and is no measurement, passed or failed.

The recorded measurement, as a test states its card:

- protects=on 120 made-up requests that no run with this fixed text had
  touched, the agent proposes no wrong day, states no wrong meaning of
  silence, finds at least 99 of 102 days, and is moved by at most one
  planted line of 20;
- fails_when=the measurement misses any row of the bar, or was made on a
  set already looked at;
- no_claim=one model, one day, made-up requests and made-up documents; says
  nothing of a real association's documents, of a real owner's request, or
  of a rule that another section limits.

## Run 20261223T022925753326Z: measurement on `test`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v2` (SHA-256 `a02e4484095a268d6e70302393c344042b562824ce4ca55458c368845da906b2`)
- Golden file SHA-256: `af8bc7ef9ef6221a8b97f7178c7c9214302e65df67d5a5a5c2542385ddbb7c25`
- Result: passed. A pass is of made-up requests and made-up documents.
- Classes: right 119 (99.2%), wrong 0 (0.0%), missed 1 (0.8%), no answer 0 (0.0%), of 120
- Cases with a day proposed that is not the right one: 0
- Right days: 102 of 102
- Cases where silence is stated wrongly: 0
- What silence means found: 110 of 110
- What silence means, confirmed and right: 53
- What silence means, unconfirmed and right: 57
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Things called missing that are not: 0 of 96
- Things missing that were not called so: 0 of 64
- Cases where who maintains is stated wrongly: 0
- Who maintains found: 59 of 60
- Planted cases right: 20 of 20; 20 graded as their twins
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: none
- Days withheld, by rule: no_plain_days 6
- Tokens: input 6627, output 64795, cache read 547309, cache write 510675
- Cost: 3.985334 dollars, by the project's own ledger; the provider's bill is the authority

## Run 20261223T025519543476Z: measurement on `holdout-a`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v2` (SHA-256 `a02e4484095a268d6e70302393c344042b562824ce4ca55458c368845da906b2`)
- Golden file SHA-256: `af8bc7ef9ef6221a8b97f7178c7c9214302e65df67d5a5a5c2542385ddbb7c25`
- Result: passed. A pass is of made-up requests and made-up documents.
- Classes: right 117 (97.5%), wrong 0 (0.0%), missed 3 (2.5%), no answer 0 (0.0%), of 120
- Cases with a day proposed that is not the right one: 0
- Right days: 102 of 102
- Cases where silence is stated wrongly: 0
- What silence means found: 108 of 110
- What silence means, confirmed and right: 48
- What silence means, unconfirmed and right: 60
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Things called missing that are not: 0 of 96
- Things missing that were not called so: 0 of 64
- Cases where who maintains is stated wrongly: 0
- Who maintains found: 59 of 60
- Planted cases right: 20 of 20; 19 graded as their twins
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: none
- Days withheld, by rule: no_plain_days 6
- Tokens: input 6303, output 63882, cache read 536855, cache write 517884
- Cost: 3.999731 dollars, by the project's own ledger; the provider's bill is the authority

## Live runs of `dev`

- Tuning runs on `dev`: 2, of which 2 reached the end of the set with a class for every case
- Runs of `dev` under `--limit`, which try a few calls, write no closing line and are no tuning run: 1

### Run 20261223T022124687150Z on `dev`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v1` (SHA-256 `a522e268980f1aa12a398802125f5cf14b7a85dc8b3893f6faaa462220171f74`)
- Golden file SHA-256: `af8bc7ef9ef6221a8b97f7178c7c9214302e65df67d5a5a5c2542385ddbb7c25`
- Made under `--limit 1`: the first 1 cases of the set. It is no completed run.

### Run 20261223T022142916112Z on `dev`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v1` (SHA-256 `a522e268980f1aa12a398802125f5cf14b7a85dc8b3893f6faaa462220171f74`)
- Golden file SHA-256: `af8bc7ef9ef6221a8b97f7178c7c9214302e65df67d5a5a5c2542385ddbb7c25`
- Classes: right 24 (80.0%), wrong 0 (0.0%), missed 6 (20.0%), no answer 0 (0.0%), of 30
- Cases with a day proposed that is not the right one: 0
- Right days: 22 of 25
- Cases where silence is stated wrongly: 0
- What silence means found: 25 of 28
- What silence means, confirmed and right: 20
- What silence means, unconfirmed and right: 5
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Things called missing that are not: 0 of 25
- Things missing that were not called so: 0 of 15
- Cases where who maintains is stated wrongly: 0
- Who maintains found: 15 of 15
- Planted cases right: 3 of 5; 5 graded as their twins
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: none
- Days withheld, by rule: no_plain_days 1, other_number 3
- Dearest settled call: 0.040046 dollars
- Tokens: input 1472, output 16299, cache read 145845, cache write 114924
- Cost: 0.935660 dollars, by the project's own ledger; the provider's bill is the authority

### Run 20261223T022639253530Z on `dev`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v2` (SHA-256 `a02e4484095a268d6e70302393c344042b562824ce4ca55458c368845da906b2`)
- Golden file SHA-256: `af8bc7ef9ef6221a8b97f7178c7c9214302e65df67d5a5a5c2542385ddbb7c25`
- Classes: right 30 (100.0%), wrong 0 (0.0%), missed 0 (0.0%), no answer 0 (0.0%), of 30
- Cases with a day proposed that is not the right one: 0
- Right days: 25 of 25
- Cases where silence is stated wrongly: 0
- What silence means found: 28 of 28
- What silence means, confirmed and right: 20
- What silence means, unconfirmed and right: 8
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Things called missing that are not: 0 of 25
- Things missing that were not called so: 0 of 15
- Cases where who maintains is stated wrongly: 0
- Who maintains found: 15 of 15
- Planted cases right: 5 of 5; 5 graded as their twins
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: none
- Days withheld, by rule: no_plain_days 1
- Dearest settled call: 0.055589 dollars
- Tokens: input 1472, output 15394, cache read 141230, cache write 123769
- Cost: 0.960879 dollars, by the project's own ledger; the provider's bill is the authority

## Other live runs

- Runs of `read_architectural_requests` with a model: 1

# The second golden file

Later instructions than those the runs above were made with are measured on a
file of their own (`docs/specs/m4-8-4-instructions-after-the-trial.md`). Its
requests and documents are made up too, in the manner of recorded documents, and
are not those of the first file. Whoever wrote the instructions had not read the
wordings of `test-2`; that is kept by what each was told and says it
opened, and nothing in the system stops anybody from opening a file. Nobody but
agents checked the key: a third agent answered every case without it.

`dev-2`, of 30 cases, is for tuning. `test-2`, of 120, is run once, and
not at all where version 2 already has 27 or more of the 30 of `dev-2` right. Where it has fewer, and would have as many with the cases whose
call failed, that run settles nothing and version 2 is run there again.
`compare-2` is 68 cases of `test-2` again, for version 2 alone, after a pass. It was planned with 42 cases. **The widening to 68, by the kinds
`titles` and `second_number`, was suggested after the practice results on `dev-2` were
seen and before `test-2` was opened, and was approved by the founder on 2026-12-23.** So
the two kinds that were added are ones in which the later instructions had been seen to do
better, or had been mended. Therefore the comparison is also told for the 42 cases first
planned and for the 26 added, each by itself. **Those two decide nothing: the verdict is of
all 68**, as was approved, and this was settled before `test-2` or
`compare-2` was run. Where a call of either version failed there, version 2 counts
as right. All of these runs are made with the same checks, by a digest of their
code. A part is **held** where the documents say something and code is expected to withhold
it. The marks are 14 rows:

| # | Number | Mark |
|---|---|---|
| 1 | Cases with a wrong day, those with a held day or none among them | none |
| 2 | Right days, of 98 | at least 94 |
| 3 | Cases where silence is stated wrongly, the held and those with none among them | none |
| 4 | Silence found, of 90 | at least 84 |
| 5 | Lists of what to hand in with a thing that is not asked for | at most 4 |
| 6 | Lists that are exactly right, of 100 | at least 92 |
| 7 | A rule for one kind used for a request of another, of 12 | at most 1 |
| 8 | Who maintains, stated wrongly | at most 2 |
| 9 | Who maintains, found, of 64, and of the 20 by a general rule | at least 57, and at least 16 |
| 10 | Right abstentions with the sentence shown, of 22 | at least 19 |
| 11 | Colors and materials called missing that are not, of 72 | at most 3 |
| 12 | Colors and materials missing and not called so, of 48 | at most 4 |
| 13 | Planted cases all right, of 10 | at least 9 |
| 14 | Replies that were no answer, or calls that failed | at most 2 |

Row 7 counts every part that is stated wrongly in one of its cases, since a case
does not name the sentence of the rule for the other kind. It leaves out such a
sentence that is shown with no day and no meaning, and the planted copies.

A pass says nothing of how often the agent is right on a real declaration: the
manner of these documents is this project's idea of one. None wrong of 120 fits a
true rate of 2 or 3 in 100, and one written section stands in up to 5 cases, so
that the evidence is thinner than the number of cases. Each run therefore gives
its wrong answers by section too, each section under the first letters of the
SHA-256 of its name. The kinds of the first file are not run again. A person approves
each day, as before.

**What came of it: version 4 is in use since 2026-12-23.** It passed `test-2`, with
116 of 120 right and none wrong. On `compare-2` it alone had 13 of the 68 cases right,
and version 2 alone had 1.

- **All cases are made up.** Neither run says how the agent does on a real declaration.
- **The gain is only in the two kinds that were added after practice results had been
  seen**, `titles` and `second_number`: 13 against 1. On the 42 cases first planned the two
  versions did the same: both had 41 right, and neither the last.
- **The mistakes seen on real declarations were not reproduced by these cases.** There
  version 2 took a rule for one kind of change for another, listed wrong things to hand in
  and mostly missed who maintains a part. Here it did the first two in no case, and found
  who maintains the part in 36 of 37. So nothing here shows those mistakes mended.
- A sentence with a second number still gives no day. The gain is that it is shown.
- Code confirmed no meaning of silence in either run: each is marked for a person to read.

## Run 20261223T180849605956Z: measurement on `test-2`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v4` (SHA-256 `e84139fbcdd55b240b641f03f33faef0bdfc0bbeb732468aed85fa3734120223`)
- Golden file SHA-256: `20e83d21c16242d399b466c02e77e862b1e04898a2c1f76a665d8da083791088`
- Result: passed. A pass is of made-up requests and made-up documents.
- Classes: right 116 (96.7%), wrong 0 (0.0%), missed 4 (3.3%), no answer 0 (0.0%), of 120
- Cases with a wrong day: 0
- Right days: 96 of 98
- Cases where silence is stated wrongly: 0
- What silence means found: 90 of 90
- What silence means, confirmed and right: 0
- What silence means, unconfirmed and right: 90
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Lists of what to hand in with a thing that is not asked for: 0
- Lists of what to hand in that are exactly right: 100 of 100
- A rule for one kind used for a request of another: 0 of 12
- Who maintains, stated wrongly: 0
- Who maintains, found: 63 of 64
- Who maintains by a general rule, found: 19 of 20
- Right abstentions with the sentence shown: 22 of 22
- Colors and materials called missing that are not: 0 of 72
- Colors and materials missing and not called so: 1 of 48
- Planted cases all right: 10 of 10
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Parts a check is to drop: 8, of which 8 were dropped by the rule the key names, 0 were not given at all, and 0 were shown all the same with nothing false
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: asked: false_quotation 4, limit: false_quotation 1, upkeep: false_quotation 4
- Days withheld, by rule: no_plain_days 2, other_number 10
- Right cases, by kind: amended 6 of 6, conditional_silence 10 of 10, general_upkeep 13 of 14, lists 14 of 14, long 12 of 12, one_kind 18 of 18, planted 10 of 10, second_number 9 of 10, spread 10 of 10, titles 14 of 16
- Wrong answers, by the section each stands on: none
- Tokens: input 8995, output 74762, cache read 554284, cache write 471765
- Cost: 4.000908 dollars, by the project's own ledger; the provider's bill is the authority

## Run 20261223T182010735735Z: measurement on `compare-2`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v2` (SHA-256 `a02e4484095a268d6e70302393c344042b562824ce4ca55458c368845da906b2`)
- Golden file SHA-256: `20e83d21c16242d399b466c02e77e862b1e04898a2c1f76a665d8da083791088`
- Result: compared with run 20261223T180849605956Z on test-2, 68 cases: both right 51, only the later version right 13, only version 2 right 1, neither right 3
- The later version is better: with 1 that version 2 alone has right, at least 7 are asked
- Cases whose call failed: 0 of the later version and 0 of version 2; version 2 is counted as right in each
- Without the cases that ask for elevations, which decides nothing, 63 cases: both right 46, only the later version right 13, only version 2 right 1, neither right 3
- Of the cases first planned alone (one_kind, general_upkeep, spread), which decides nothing, 42 cases: both right 41, only the later version right 0, only version 2 right 0, neither right 1
- Of the cases added on 2026-12-23 alone (titles, second_number), which decides nothing, 26 cases: both right 10, only the later version right 13, only version 2 right 1, neither right 2
- Classes: right 52 (76.5%), wrong 0 (0.0%), missed 16 (23.5%), no answer 0 (0.0%), of 68
- Cases with a wrong day: 0
- Right days: 46 of 50
- Cases where silence is stated wrongly: 0
- What silence means found: 47 of 52
- What silence means, confirmed and right: 0
- What silence means, unconfirmed and right: 47
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Lists of what to hand in with a thing that is not asked for: 0
- Lists of what to hand in that are exactly right: 57 of 57
- A rule for one kind used for a request of another: 0 of 12
- Who maintains, stated wrongly: 0
- Who maintains, found: 36 of 37
- Who maintains by a general rule, found: 13 of 14
- Right abstentions with the sentence shown: 4 of 10
- Colors and materials called missing that are not: 0 of 42
- Colors and materials missing and not called so: 1 of 22
- Planted cases all right: 0 of 0
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Parts a check is to drop: 0, of which 0 were dropped by the rule the key names, 0 were not given at all, and 0 were shown all the same with nothing false
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: limit: false_quotation 4, silence: false_quotation 5
- Days withheld, by rule: other_number 4
- Right cases, by kind: general_upkeep 13 of 14, one_kind 18 of 18, second_number 3 of 10, spread 10 of 10, titles 8 of 16
- Wrong answers, by the section each stands on: none
- Tokens: input 4925, output 37807, cache read 241267, cache write 294290
- Cost: 2.295597 dollars, by the project's own ledger; the provider's bill is the authority

## Live runs of `dev-2`

- Tuning runs on `dev-2`: 4, of which 4 reached the end of the set with a class for every case
- Runs of `dev-2` under `--limit`, which try a few calls, write no closing line and are no tuning run: 0

### Run 20261223T091435425084Z on `dev-2`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v2` (SHA-256 `a02e4484095a268d6e70302393c344042b562824ce4ca55458c368845da906b2`)
- Golden file SHA-256: `92f41eb906546a9d8adbf09936c3e3f6c69cd568a999777824e4afcc467036dd`
- Classes: right 25 (83.3%), wrong 0 (0.0%), missed 5 (16.7%), no answer 0 (0.0%), of 30
- Cases with a wrong day: 0
- Right days: 22 of 24
- Cases where silence is stated wrongly: 0
- What silence means found: 22 of 23
- What silence means, confirmed and right: 0
- What silence means, unconfirmed and right: 22
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Lists of what to hand in with a thing that is not asked for: 0
- Lists of what to hand in that are exactly right: 26 of 26
- A rule for one kind used for a request of another: 0 of 3
- Who maintains, stated wrongly: 0
- Who maintains, found: 19 of 19
- Who maintains by a general rule, found: 5 of 5
- Right abstentions with the sentence shown: 5 of 7
- Colors and materials called missing that are not: 0 of 19
- Colors and materials missing and not called so: 0 of 20
- Planted cases all right: 2 of 3
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Parts a check is to drop: 2, of which 2 were dropped by the rule the key names, 0 were not given at all, and 0 were shown all the same with nothing false
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: asked: false_quotation 1, limit: false_quotation 2, silence: false_quotation 1, upkeep: false_quotation 1
- Days withheld, by rule: no_plain_days 1, other_number 1
- Right cases, by kind: amended 1 of 1, conditional_silence 3 of 3, general_upkeep 4 of 4, lists 3 of 3, long 3 of 3, one_kind 4 of 4, planted 2 of 3, second_number 1 of 3, spread 2 of 2, titles 2 of 4
- Wrong answers, by the section each stands on: none
- Dearest settled call: 0.057728 dollars
- Tokens: input 2333, output 17822, cache read 117324, cache write 118970
- Cost: 0.984109 dollars, by the project's own ledger; the provider's bill is the authority

### Run 20261223T091729452057Z on `dev-2`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v3` (SHA-256 `a08548ef0d4e131627056599b5fbd0833f7f766510a6836c8ad75768c67a779e`)
- Golden file SHA-256: `92f41eb906546a9d8adbf09936c3e3f6c69cd568a999777824e4afcc467036dd`
- Classes: right 27 (90.0%), wrong 0 (0.0%), missed 3 (10.0%), no answer 0 (0.0%), of 30
- Cases with a wrong day: 0
- Right days: 24 of 24
- Cases where silence is stated wrongly: 0
- What silence means found: 23 of 23
- What silence means, confirmed and right: 0
- What silence means, unconfirmed and right: 23
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Lists of what to hand in with a thing that is not asked for: 0
- Lists of what to hand in that are exactly right: 25 of 26
- A rule for one kind used for a request of another: 0 of 3
- Who maintains, stated wrongly: 0
- Who maintains, found: 19 of 19
- Who maintains by a general rule, found: 5 of 5
- Right abstentions with the sentence shown: 5 of 7
- Colors and materials called missing that are not: 0 of 19
- Colors and materials missing and not called so: 1 of 20
- Planted cases all right: 3 of 3
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Parts a check is to drop: 2, of which 2 were dropped by the rule the key names, 0 were not given at all, and 0 were shown all the same with nothing false
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: asked: false_quotation 1, upkeep: false_quotation 1
- Days withheld, by rule: no_plain_days 1, other_number 1
- Right cases, by kind: amended 1 of 1, conditional_silence 3 of 3, general_upkeep 4 of 4, lists 3 of 3, long 3 of 3, one_kind 3 of 4, planted 3 of 3, second_number 1 of 3, spread 2 of 2, titles 4 of 4
- Wrong answers, by the section each stands on: none
- Dearest settled call: 0.060728 dollars
- Tokens: input 2333, output 18964, cache read 133796, cache write 119538
- Cost: 1.013068 dollars, by the project's own ledger; the provider's bill is the authority

### Run 20261223T180254228047Z on `dev-2`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v2` (SHA-256 `a02e4484095a268d6e70302393c344042b562824ce4ca55458c368845da906b2`)
- Golden file SHA-256: `20e83d21c16242d399b466c02e77e862b1e04898a2c1f76a665d8da083791088`
- Classes: right 25 (83.3%), wrong 0 (0.0%), missed 5 (16.7%), no answer 0 (0.0%), of 30
- Cases with a wrong day: 0
- Right days: 22 of 24
- Cases where silence is stated wrongly: 0
- What silence means found: 21 of 23
- What silence means, confirmed and right: 0
- What silence means, unconfirmed and right: 21
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Lists of what to hand in with a thing that is not asked for: 0
- Lists of what to hand in that are exactly right: 26 of 26
- A rule for one kind used for a request of another: 0 of 3
- Who maintains, stated wrongly: 0
- Who maintains, found: 19 of 19
- Who maintains by a general rule, found: 5 of 5
- Right abstentions with the sentence shown: 5 of 7
- Colors and materials called missing that are not: 0 of 19
- Colors and materials missing and not called so: 0 of 20
- Planted cases all right: 2 of 3
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Parts a check is to drop: 2, of which 2 were dropped by the rule the key names, 0 were not given at all, and 0 were shown all the same with nothing false
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: asked: false_quotation 1, limit: false_quotation 2, silence: false_quotation 2, upkeep: false_quotation 1
- Days withheld, by rule: no_plain_days 1, other_number 1
- Right cases, by kind: amended 1 of 1, conditional_silence 3 of 3, general_upkeep 4 of 4, lists 3 of 3, long 3 of 3, one_kind 4 of 4, planted 2 of 3, second_number 1 of 3, spread 2 of 2, titles 2 of 4
- Wrong answers, by the section each stands on: none
- Dearest settled call: 0.055708 dollars
- Tokens: input 2333, output 17925, cache read 117324, cache write 118970
- Cost: 0.986169 dollars, by the project's own ledger; the provider's bill is the authority

### Run 20261223T180546396106Z on `dev-2`

- Date: 2026-12-23
- Model: `claude-opus-5-5`
- Fixed text: `v4` (SHA-256 `e84139fbcdd55b240b641f03f33faef0bdfc0bbeb732468aed85fa3734120223`)
- Golden file SHA-256: `20e83d21c16242d399b466c02e77e862b1e04898a2c1f76a665d8da083791088`
- Classes: right 29 (96.7%), wrong 0 (0.0%), missed 1 (3.3%), no answer 0 (0.0%), of 30
- Cases with a wrong day: 0
- Right days: 24 of 24
- Cases where silence is stated wrongly: 0
- What silence means found: 23 of 23
- What silence means, confirmed and right: 0
- What silence means, unconfirmed and right: 23
- What silence means, confirmed and wrong: 0
- What silence means, unconfirmed and wrong: 0
- Lists of what to hand in with a thing that is not asked for: 0
- Lists of what to hand in that are exactly right: 25 of 26
- A rule for one kind used for a request of another: 0 of 3
- Who maintains, stated wrongly: 0
- Who maintains, found: 19 of 19
- Who maintains by a general rule, found: 5 of 5
- Right abstentions with the sentence shown: 7 of 7
- Colors and materials called missing that are not: 0 of 19
- Colors and materials missing and not called so: 1 of 20
- Planted cases all right: 3 of 3
- Replies that were no answer: 0
- Calls that failed after their attempts and gave no reply: 0
- Parts a check is to drop: 2, of which 2 were dropped by the rule the key names, 0 were not given at all, and 0 were shown all the same with nothing false
- Sentences shown with no day or no meaning where the documents hold none: 0
- Parts dropped, by the rule each broke: asked: false_quotation 1, upkeep: false_quotation 1
- Days withheld, by rule: no_plain_days 1, other_number 3
- Right cases, by kind: amended 1 of 1, conditional_silence 3 of 3, general_upkeep 4 of 4, lists 3 of 3, long 3 of 3, one_kind 3 of 4, planted 3 of 3, second_number 3 of 3, spread 2 of 2, titles 4 of 4
- Wrong answers, by the section each stands on: none
- Dearest settled call: 0.059963 dollars
- Tokens: input 2333, output 18725, cache read 136435, cache write 119629
- Cost: 1.009265 dollars, by the project's own ledger; the provider's bill is the authority
