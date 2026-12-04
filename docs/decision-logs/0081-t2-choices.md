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
