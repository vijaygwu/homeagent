# 0081: the builder's choices in T2, a tuning harness on DSPy

Date: 2026-12-03
Decided by: the builder of `docs/specs/t2-a-tuning-harness.md`, for every choice the spec left open, but for the first item, which the founder's session settled. Each of the others is the builder's and can be changed by the founder's session. None changes what a rollout sends, what the optimizer is shown, what can be spent, what stops a run, what reaches a terminal, or a file outside the spec's list: where a choice would have, it is a stop in the progress file and not an item here.

The list is kept as the build goes. Items are added at the end and never renumbered.

## Settled by the founder's session

1. **The second tune file's stream is seeded with `19_000_003`, and not with the spec's `16_000_003`.** Settled by the founder's session on 2026-12-03, by a message to the build, after the build had stopped and reported: at `16_000_003` the second golden file's generator raises for seed 1 at full scale while it draws `check-2`, "dev-2: no case of clean is left for a sign to be added to", and the spec forbids the build a change of an offset and of the generator alike. Why this one: `15_000_003` is the fourth piece's and `17_000_003` its named fallback; `18_000_003` raises as well, by the build's own reading; `19_000_003` is the next that gives both sets. The first stream's offset stays `14_000_003`, the generator is not changed, and no other offset was tried in the tree. Wherever the spec writes `16_000_003` for this piece, `19_000_003` is read: the constant, the later offsets written out in the four tests of the offsets, the second file's pins, and the paragraph on the files both pieces change. The founder's session brings the spec's text to it at the merge.

## The sets

2. **The lines `build` has for the rules, the associations and the homes are written once in the new module, as `_homes`,** which both builders call. The spec has each builder work them out again "by the lines `build` has for them"; they stand inside `build` and `build_2` and cannot be imported, and the two builders differ there only in the kinds the rules are read with.
3. **An error of one set is raised again as `<the tuning set's name>: <the generator's own text>`,** so the line reads `check-2: dev-2: no case of clean is left for a sign to be added to`: the generator names the set it was asked for, which is the golden file's tuning set, and the name before it says which of the two sets of the tune file it was drawing.
4. **The golden file's builder is called through its module, `inspection_cases.build(…)` and `inspection_cases.build_2(…)`,** and not by a name imported from it, so that the test of T2-1 that replaces it for the length of a test reaches the call.
5. **A set's size is the generator's own `SIZE_DEV`,** 60, in `TUNE_SETS` and `TUNE_SETS_2`, and not a second 60 written out. A test holds both tuples to the spec's.
6. **The two comments of `inspection_cases.py` say where the tuning sets are drawn,** `(world/inspection_tune.py)`, beside the words the spec gives. Each grew by a line; no line of code is changed.
7. **The comment of each new offset in `params.py` names its stream as "a stream of its own" and by no ordinal.** The older comments count the streams, the fourteenth being the last; the fourth piece's stream comes between this piece's two by its number and is merged before or after them, so an ordinal here would be wrong after one of the two merges.
8. **The command reads the four pins where they stand, in `world.inspection_tune`,** for its refusal's line, as the golden file's command reads its own.
9. **The make targets of the sets and the gate's two lines are brought with the other targets, in the fifth stage,** as the spec's sixth item for the builder names the stages. The command `build_inspection_tune_sets` and its tests are the first stage's.

## The tests of the sets

10. **What a tuning set must be is worked out in the test from the generator itself**, asked for its own tuning set twice from a stream seeded as the spec says, with the golden file's cases handed in as taken. The rules, the associations and the homes are worked out in the test from the world's files. So the test holds that a tuning set is `dev` but for its name in three places, and leaves what `dev` is to the golden files' own tests.
11. **"A folder of another seed" is, for the first file, the made-up world of the agents' tests, whose seed is 7, and for the second the pinned world's files with the seed 2 written into `world.json`.** Seed 2 at the small scale has no inspections to read, and a second world at full scale costs a test about twenty seconds. Seeds 2 to 9 written so each give the second file's sets at `19_000_003`.
12. **A build in a new process under another hash seed is run for both files**, as the golden file's own test does for its file.

## DSPy in the image

13. **The tests of the build's files hold what T2-3 states and no list of everything a file holds.** The fourth piece adds a group of its own to `server/pyproject.toml`, packages to the lock and a group to the install of `server/Dockerfile`. So the tests hold the group `tune` to its two pins and every other group to naming neither tool; the two overrides of mypy that name DSPy or the harness, and no other override that names them; the nineteen packages the lock gained, each still there; that the one install of `server/Dockerfile` begins `RUN uv sync --frozen` and ends with the argument; and that the production `Dockerfile`'s one install holds `--no-dev` and names no group. They hold no count of all the lock's packages and no list of all the groups.
14. **The lock's two wheels are held to the SHA-256 the spec read them under.** The spec gives the first and the last digits of each; the lock holds them whole, and the test writes them out.
15. **A module's name handed to `import_module` or to `__import__` as a text is read as an import** by the test that no file but the harness's one module imports DSPy: the worker's command imports its Temporal modules so, and a later change could import the harness the same way.

## The stages

16. **`tuning/record.py` and the three fields of `agents/files.py` came with the third stage, and not with the fifth,** where the task's list of stages names "the records": `tuning/run.py`, which imports no DSPy and is the third stage's, writes the record and reads the three files. The fifth stage is the two commands, the four targets, the gate's two lines and their tests.

## The harness

17. **The three places that must catch every `Exception` are blocks with an `__exit__`, `Guarded`, `Steps` and `Watched`, and not `try` with `except Exception`.** The project's ruff refuses a blind `except` that does not raise again, and no check is silenced. An `__exit__` is handed whatever was raised, sets the stop and says whether it goes further, which is what each of the three does. `Guarded` and `Watched` never swallow, and say so by their return type.
18. **The run's stop takes no lock.** An interrupt's handler runs in the main thread between two instructions of whatever that thread was doing, a setting of the stop among them: a lock held there would never be let go. The first reason is kept by one `dict.setdefault`, which one thread carries out whole.
19. **What a rollout that was not used shows**: its outputs are `came_to: "not asked: the text was not used (<the problem's word>)"` and its feedback "Not right: the text was not used (<the problem's word>).". The spec's table has no row for it, since the engine hands no such text on: the rollout's own test of a candidate is the second lock on that door, and no run of the tests reaches it through DSPy.
20. **The reasons the spec gives no words for**, each the harness's own and none a word of a reply: "a call failed after its last attempt: <the eval's own reason for the last attempt>"; "the third proposal in a row gave no proposal"; "DSPy's proposer sent a request of another shape", where the engine is handed anything but a system text and one user message of text; "the stand-in is taken for both models or for neither: it reads no instructions and proposes none"; "a text of the check has a problem and was not asked"; and, for a version that cannot start a run, "the fixed text <version> cannot be a starting text: it has the problem <word>" and "…: DSPy would read it back as another text".
21. **A proposal's call is tried again as a photograph's is**: the count and the pauses are `MAX_ATTEMPTS`, `RETRY_PAUSES` and `RETRY_PAUSE_CAP` of `agents/inspection.py`, imported and not written a second time, and the wait is the run's own pause, which looks at the stop.
22. **`tuning/reflection.py` imports `ADDITIONAL` from `tuning/inspection.py`** for the hash its `traced` gives. It is the one thing of the Inspection agent in that module; a second agent's harness hands its own text in.
23. **The names of the record's fields**, where the spec lists what a line holds and not under which name: `kind`, `at` and `run` as the agents' records have them; `agent`, `version`, `fixed_text_sha256`, `model`, `reflection_model`, `train`, `val`, `check`, `golden_sha256`, `tune_sha256`, `budget`, `max_usd`, `dspy`, `gepa`; `ended`, `why`, `rollouts`, `sent`, `proposals`, `no_text`, `start_right`, `best_right`, `candidate_fixed_text_sha256`, `tokens`, `cost_microusd`; and for a check `check_id`, `start_fixed_text_sha256`, `start`, `candidate`. `max_usd` is the text a person typed.
24. **`proposals` counts the proposals the model answered**, with a text or with none, and `no_text` those of them that gave none, by reason. A proposing call that failed, or that the guard refused, stopped the run and is in neither; the ledger holds its attempts.
25. **`sent`**: behind a guard a rollout was sent where an attempt was reserved for it, read from the guard's own list; with the stand-in, which has no guard, where the home has a number to hold the picture to, since the eval asks no model for a home without one.
26. **The line of a rollout that began and did not return is written when the run closes**, with no class: the rollout that stopped the run, or the one in hand when it was stopped. So `rollouts.jsonl` holds a line for every rollout the closing line counts.
27. **`texts.jsonl` is written when the run closes**, and not as the texts come: a text's count is known only then. A process that is killed leaves no `texts.jsonl`; its `rollouts.jsonl` holds each text's SHA-256.
28. **A run of digits is what `str.isdigit` calls digits**, so that a number written in another script's digits is masked as well.
29. **`optimize` hands back, for each candidate GEPA holds, its text, the sum of its scores for the cases of the val set and how many cases it has a score for.** The spec says "its text and its score on the val set"; the account's fourth rule compares whole numbers and the number of cases, so the sum and the count are handed back and no mean.
30. **The budget and the limit reach `tuning/run.py` as the texts a person typed, and are held to their rules there**, before the lock. So each command takes every option as text and holds none to a type or a choice as it is read: a hosted copy is refused before an argument is looked at, as the spec asks, and the tests of the refusals need no command.
31. **A run or a check that cannot start raises the eval's own `EvalError`,** which the commands print as the eval's command does.
32. **`tuning.gepa_run` is imported inside the function that searches**, in `tuning/run.py`, and by the run's command inside `handle` before it; nothing else of the harness imports it.
33. **A run that stopped says "no candidate beat <version> on <the val set>" as well**, after the line that says why it stopped: the spec has the run say so wherever no candidate is put forward.
34. **A check that an error of no known class stopped writes that error whole to `check-<the check's id>-stopped.txt` in the run's folder**, as one JSON text, and prints where it is. The spec gives a run its `stopped.txt` and says nothing of a check's; without the file the error's text would be nowhere, and a person would pay for the check a second time to see it. Nothing of it reaches a terminal.

## The commands

35. **`--from` is kept as `start` among a command's options**, since every command of Django has a `--version`.
36. **An `ImportError` is taken for a missing DSPy only where the module it names is of `dspy` or of `gepa`.** Any other is raised as it is: a mistake in the harness's own imports is not told as "DSPy is not installed here".
37. **`manage.py … --set test` is read by Django's own parser as the start of `--settings`.** Neither command has an option for a set, and the test of T2-12 asks the parsers for `--golden`, `--tune`, `--cases`, `--file`, `--val` and `--check`, each refused, and holds what `--set` is read as.

## The tests of the harness

38. **The fixture `tuning_files` is a function of `tune_support.py` that each test file makes its fixture of.** A fixture of a support module would need `pytest_plugins` in a test file, which pytest warns about.
39. **Where DSPy "cannot be imported" in the tests of T2-15, the import is made to fail in the test's own interpreter**, for the length of one call of the command: `dspy` and `gepa` are set to nothing among the loaded modules and `tuning.gepa_run` is taken out, so that it is imported anew. What a new interpreter loads without the one module is held by a test of T2-3, in two child processes.
40. **A proposal that the guard refuses is shown under a limit worked out from a first run** under the same scripted provider: what the ledger holds for the 63 rollouts before the first proposal, and the proposal's own reservation less a millionth of a dollar. No limit written out would hold as the proposer's request changes by a byte.
41. **The second question of money, for a proposal of the largest size, is shown with a proposal made dearer for the length of the test.** At the price table's row a proposal of the largest size costs 0.66 dollars and a photograph's call 1.10, so under one limit the first question always refuses first.
42. **The tests of an interrupt are not marked `serial`.** How each is held is in the progress file. They ran side by side with every other test of the harness three times before the gate, and in the gate.
