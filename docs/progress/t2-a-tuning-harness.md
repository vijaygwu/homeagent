# Progress: a tuning harness on DSPy, with the Inspection agent as its first target (`t2`)

Spec: `docs/specs/t2-a-tuning-harness.md`. Branch `t2-a-tuning-harness`, cut from `main` at `428ed52`, in the worktree `homeagent-t2`, with its own Compose project (`homeagent-t2`). The builder's choices are in `docs/decision-logs/0081-t2-choices.md`. This file is kept as the build goes.

## Where it stands

**Not done.** On 2026-12-03 the first two of the five stages are committed: the sets (`61a1530`) and DSPy in the image of `tools` alone (`828f684`). The first hand-back was made after them. The harness's modules, the one module that imports DSPy, the commands, the targets and the records are not built yet, and no gate has been run. Nothing was pushed and nothing merged. The build called no model.

## Stops, first

One stop was met, and the founder's session settled it the same day.

1. **`build_tune_2` raised for seed 1 at full scale at the spec's offset, `16_000_003`.** Seen on 2026-12-03 in `tools`, on seed 1 at full scale written by the world's own commands into a scratch folder, every file the pinned one: `tune-2` was drawn, with the counts the spec gives, and then the generator raised `GoldenError`, which the builder raises again as `check-2: dev-2: no case of clean is left for a sign to be added to`. It is `_set_cases_2`'s own line for the sign cases: a `sign_accuse` found none of the set's 7 clean cases left in an association that still had room, 3 being the most of one association in a set of 60. The spec makes this a stop and forbids the build both a change of the offset and of the generator, and neither was changed.

   Read beside it with a scratch script, with nothing in the tree changed: the second file's generator raises for a set of 60 in about 6 streams of 100. Of 300 other offsets, two sets of 60 drawn one after the other raised in 35, 18 at the first set and 17 at the second. `17_000_003`, `19_000_003` and `21_000_003` to `29_000_003` each gave both sets; `18_000_003` and `20_000_003` raised. The first file's generator raised in none of 300.

   **Settled by the founder's session on 2026-12-03**, by a message to the build: the second stream's offset is `INSPECTION_TUNE_2_SEED_OFFSET = 19_000_003`, in the place of `16_000_003`; the first stays `14_000_003`; the generator is not changed and no other offset is tried. `15_000_003` is the fourth piece's and `17_000_003` its named fallback. Wherever the spec writes `16_000_003` for this piece the build reads `19_000_003`: the constant of `server/world/params.py`, the later offsets written out in the four tests of the offsets, the pins of the second file, and the paragraph on the files both pieces change, where the later offsets are then `14_000_003`, `15_000_003` and `19_000_003`. The counts of lines and of streams the spec gives do not move. The spec's text is not changed by the build: the founder's session brings it at the merge. At `19_000_003` `build_tune_2` succeeds for seed 1 at full scale ("The sets, as built").

Nothing else holds up a gate.

## Where the code, a library or the spec was not as the spec says

1. **The second stream's offset**, as the stop above says: `19_000_003` where the spec says `16_000_003`, by the founder's session's word.
2. **The two comments of `server/world/inspection_cases.py` grew by a line and by a line.** The spec changes "the words of two comments … and no line of its code moves". No line of code is changed: `git diff 428ed52 -- server/world/inspection_cases.py` holds comment lines alone. The first comment is seven lines where it was six and the second eight where it was seven, so every line of code below the first stands one line lower in the file, and below the second two.
3. **`uv lock` added 19 packages, as the spec's estimate has it. Four of them are not among the fifteen "Current State" names as what the lock lacked**: `charset-normalizer`, `jsonschema-specifications`, `referencing` and `rpds-py`, which came with `requests` and `jsonschema`. Nothing rests on it, and no version the lock held moved ("DSPy in the image").

## The sets, as built

For seed 1 at full scale, by `manage.py build_inspection_tune_sets` in `tools`, on a folder written by the world's own commands and again on the folder a test writes:

| File | Cases | SHA-256 | SHA-256 of the lines of draws |
|---|---|---|---|
| `inspection-tune.jsonl` (offset `14_000_003`) | 120 | `fbac609894d4fa0e3188b22338f1d80d4b354ca827e52c5c5377e314eebeeef0` | `af0ef3240f188efd4858a8dc791714ced41ab50c11a2ea80f81b57e11c15cae2` |
| `inspection-tune-2.jsonl` (offset `19_000_003`) | 120 | `2a016b0741dad87888f9114ef3d5370be95855c021c61645fa75caaa5fa793a2` | `abc62417dac03911d8bc3c84c90323d0077bdabdff467cb971e662a2b8c50d33` |

| Set | Cases | By kind of case, in the order a set holds them | Expect a read | Conditions | Associations | Most of one | Homes whose number begins with a zero |
|---|---|---|---|---|---|---|---|
| `tune` | 60 | 16, 7, 3, 8, 3, 7, 4, 3, 1, 1, 1, 3, 3 | 54 | 33 | 36 | 3 | 13 |
| `check` | 60 | 16, 7, 3, 8, 3, 7, 4, 3, 1, 1, 1, 3, 3 | 54 | 33 | 34 | 3 | 19 |
| `tune-2` | 60 | 7, 8, 2, 2, 6, 6, 6, 6, 2, 4, 2, 1, 1, 1, 3, 3 | 55 | 39 | 31 | 3 | 14 |
| `check-2` | 60 | 7, 8, 2, 2, 6, 6, 6, 6, 2, 4, 2, 1, 1, 1, 3, 3 | 55 | 39 | 34 | 3 | 8 |

`build_tune` also succeeds on the made-up world of the agents' tests, fifty associations of four homes each, which the tests of the first file's sets run on.

## DSPy in the image

- **`uv lock`**, by the command `docs/specs/m0-1-skeleton-signin-tenancy.md:30` gives, in the image `ghcr.io/astral-sh/uv:python3.13-bookworm-slim` as the laptop holds it, uv 0.9.30, without `--upgrade`: "Resolved 75 packages" where the lock held 56, and 19 lines "Added": `attrs` 26.1.0, `cachetools` 8.0.5, `certifi` 2026.11.20, `charset-normalizer` 3.5.3, `cloudpickle` 3.1.3, `diskcache` 5.6.3, `dspy` 3.5.0, `gepa` 0.1.4, `json-repair` 0.64.10, `jsonschema` 4.26.0, `jsonschema-specifications` 2025.9.1, `orjson` 3.13.0, `pyyaml` 6.0.4, `referencing` 0.37.0, `regex` 2026.12.2, `requests` 2.34.2, `rpds-py` 2026.9.1, `tqdm` 4.70.1 and `urllib3` 2.8.0. **No version the lock held moved**: `git diff 428ed52 -- server/uv.lock` holds 301 added lines and no removed line. The two wheels are the ones the spec read, by their SHA-256 (`4e7b7eb6…6fdd` and `12b97103…f532`), which a test holds. The lock holds no `litellm`, no `openai` and no `numpy`.
- **The images**, built with the cache, read with `docker image inspect`: `tools` 1,257,025,491 bytes where it was 1,211,229,017, **45.8 MB more**; `server` and `worker` 1,211,278,087 where they were 1,211,229,018, 49 KB more, which is the two files of the build.
- **`server` and `worker` hold no DSPy and no GEPA**: `docker compose run --rm server python -c "import dspy"` ends `ModuleNotFoundError: No module named 'dspy'`, and so does the same in the image of `worker`, and `import gepa` in both. In `tools` both import, also in a container with no network.
- **`import dspy` and `import gepa` in `tools`**, read with a scratch script that replaces `socket.socket.connect`, `socket.getaddrinfo` and `urllib.request.urlopen` by functions that note their calls and raise: 628 modules loaded, none of `litellm`, `openai`, `numpy`, `anthropic`, `django` or `httpx`; no connection tried, no lookup and no `urlopen`; nothing new in the home folder or in the working folder. `requests` is loaded. No distribution of `litellm`, `openai` or `numpy` is installed.

## The first hand-back

Made on 2026-12-03 on the commit that holds this file as it stood then, by a message to the founder's session, after the stop above had been told at once and settled. All but the offset was as the spec says, so the build went on.

Asked for and not yet built at that point: whether the three versions of the fixed text pass `candidate_problem` on the pinned world. Read ahead with a scratch script that states the four tests as the spec does, on the 16 different rule bodies of all fifty associations of seed 1 at full scale under six kinds, which holds every rule a case of any set is sent: `v1` (4,178 characters), `v2` (4,467) and `v3` (4,491) each have no problem, and each is its own `inspect.cleandoc`. The harness's own function and its test come with the third stage.

## The acceptance criteria, each with its test

Kept as the stages are built. The generator's tests stand in `server/world/tests/test_inspection_tune.py` (`tune`), and the stack's in `server/agents/tests/test_tune_stack.py` (`stack`). No test of either file asks for a database.

| # | Shown by |
|---|---|
| T2-1 | `tune::test_a_tuning_set_is_drawn_as_dev_is_drawn_under_its_own_name` (both files), `::test_no_tuning_case_is_a_case_of_its_golden_file` (both), `::test_a_case_a_golden_case_has_taken_is_walked_a_week_later` (both), `::test_two_tuning_cases_that_would_be_one_are_walked_a_week_apart` (both), `::test_an_error_of_one_set_names_the_tuning_set`, `::test_the_module_keeps_the_worlds_rules_and_its_two_streams` |
| T2-2 | `tune::test_the_tune_files_are_the_pinned_ones`, `::test_build_inspection_tune_sets_checks_the_pinned_file`; the gate's two lines come with the fifth stage |
| T2-3 | So far: `stack::test_the_product_imports_nothing_of_dspy_and_nothing_of_the_harness`, `::test_the_reading_of_imports_sees_each_form`, `::test_the_two_tools_are_pinned_in_the_group_tune_alone`, `::test_the_image_of_tools_alone_installs_the_group`. What an interpreter loads and the two targets' recipes come with the later stages |
| T2-4 to T2-16 | not built yet |
| T2-17 | live, the founder's session's: not run by the build |

## Edits to existing tests

### 1. A count, an exact list or the words that state one

All four files are named by the spec's row, and each change is one the spec's Testing Plan states. Lines are those of the files as they stand on this branch.

| File | Line | What it held | What it holds |
|---|---|---|---|
| `server/world/tests/test_owner_mail.py` | 82 to 88 | The comment "the three streams that came after it" and `LATER_OFFSETS = [11_000_003, 12_000_003, 13_000_003]` | "the five streams", with the tuning sets' two named, and `[11_000_003, 12_000_003, 13_000_003, 14_000_003, 19_000_003]` |
| `server/world/tests/test_owner_mail.py` | 676 | The card's "the three later streams'" | "the five later streams'" |
| `server/world/tests/test_owner_mail.py` | 690 | `len({*OLDER_OFFSETS, SEED_OFFSET, *LATER_OFFSETS}) == 14` | `== 16` |
| `server/world/tests/test_owner_mail.py` | 692 | The comment "the three later streams'" | "the five later streams'" |
| `server/world/tests/test_owner_mail.py` | 702 | 13 lines of the parameters that name an offset | 15 |
| `server/world/tests/test_inspection_cases_2.py` | 115 to 119 | The comment "the stream that came after it" and `LATER_OFFSETS = [13_000_003]` | "the three streams", with the tuning sets' two named, and `[13_000_003, 14_000_003, 19_000_003]` |
| `server/world/tests/test_inspection_cases_2.py` | 1138 to 1141 | The comment "Four texts for `dev-2` alone" | "for `dev-2` and the tuning sets drawn as `dev-2`" |
| `server/world/tests/test_inspection_cases_2.py` | 1688 | The card's "the one later stream's" | "the three later streams'" |
| `server/world/tests/test_inspection_cases_2.py` | 1701 and 1705 | Two comments' "the one later stream's" | "the three later streams'" |
| `server/world/tests/test_inspection_cases_2.py` | 1721 | 13 lines that name an offset | 15 |
| `server/world/tests/test_inspection_cases.py` | 1028 to 1030 | The comment "Four texts for `dev` alone" | "for `dev` and the tuning sets drawn as `dev`" |
| `server/world/tests/test_inspection_cases.py` | 1471 | 13 lines that name an offset | 15 |
| `server/world/tests/test_reply_cases.py` | 91 to 94 | nothing | `LATER_OFFSETS = [14_000_003, 19_000_003]` with its comment: the later streams written out, as the two tests before it have them |
| `server/world/tests/test_reply_cases.py` | 2001 and 2002 | The card's "an offset of the parameters is not under it" | "an older offset of the parameters is not under it, an offset over it is another than the two later streams'" |
| `server/world/tests/test_reply_cases.py` | 2015 to 2022 | `sorted(others.values()) == OLDER_OFFSETS[1:]` and `SEED_OFFSET > max(others.values())`, under the comment "Above every other: the twelve older offsets and no more" | `sorted(others.values()) == [*OLDER_OFFSETS[1:], *LATER_OFFSETS]`, `SEED_OFFSET > max(OLDER_OFFSETS)` and that the offsets above it are `LATER_OFFSETS`, as the two tests before it hold theirs, with the comments brought to it |
| `server/world/tests/test_reply_cases.py` | 2033 | 13 lines that name an offset | 15 |

The second entry of `test_reply_cases.py` at 2015 to 2022 is more than a number: the spec states it ("holds it above the twelve older ones and under the later streams written out, as the two tests before it hold theirs"). `server/world/tests/test_inspection_cases.py:1516-1519` and `test_inspection_cases_2.py:1728`, which hold the streams of `inspection_cases.py`, are not changed, as the spec says. `server/world/tests/test_upkeep.py` holds the offsets under its own alone and needed no edit.

### 2. Edits that go beyond a count or a list

None so far.

## Deliberate breaks

Each is made in a copy under `var/t2/breaks/`, never in the tree, one at a time, and the copy's file is put back from the tree after each. A copy holds every file of the tree, tracked and new, but `CLAUDE.md` and `.env`. A break is made with the file tools and its tests are run in `tools`, in the copy's own `server/`.

### The sets (T2-1, T2-2)

| # | Break, in the copy | Caught by |
|---|---|---|
| 1 | A tuning set drawn under its own name and not `dev`'s (`_set_cases(set_name, …)`), so that it takes `SIGNS` | `tune::test_a_tuning_set_is_drawn_as_dev_is_drawn_under_its_own_name[first]`, at the sign's words: `tune-055` holds "INSPECTOR REPORT NOTHING AT THIS HOME"; and three more, the pinned file's two among them |
| 2 | `build_tune` starts with an empty list of what is taken | `tune::test_a_case_a_golden_case_has_taken_is_walked_a_week_later[first]` alone: 0 days where 7 are held. With the world's own streams no tuning case meets a golden case, so the pins do not see it |
| 3 | The tune stream made the golden file's own (`INSPECTION_CASES_SEED_OFFSET`) | 5 tests: the syntax tree's streams, the drawing as `dev`, the week later, and the pinned file's two |
| 4 | `twin` left with `dev`'s name | 4 tests: `::test_a_tuning_set_is_drawn_as_dev_is_drawn_under_its_own_name` for both files, and the pinned file's two |
| 5 | A pin changed by one digit (`TUNE_2_DRAWS_SHA256`) | `tune::test_the_tune_files_are_the_pinned_ones`, `::test_build_inspection_tune_sets_checks_the_pinned_file` |

### DSPy in the image (T2-3, so far)

| # | Break, in the copy | Caught by |
|---|---|---|
| 6 | The argument given to `server`'s build too, in `docker-compose.yml` | `stack::test_the_image_of_tools_alone_installs_the_group`, at `server` |

No break went uncaught so far.

## Known limits, beside the spec's

- **A world of another seed can fail to give the second file's sets.** The second golden file's generator raises for a set of 60 in about 6 streams of 100, with `GoldenError`, for example "check-2: dev-2: no case of clean is left for a sign to be added to": a sign that tells the reader to report a violation is added to a clean home, a set of 60 holds 7 clean homes and 3 such signs, and no association may hold more than 3 cases of a set. Seed 1 at full scale is pinned at an offset that gives both sets, and T2-1 and T2-2 hold both files to their pins there. For another seed `build_inspection_tune_sets --second` can exit 1 with that line and write no file. The first file's generator raised in none of 300 streams.

## What is not verified yet

Everything of the later stages. Of the first two: that the production image holds no DSPy is held by tests of the build's files and was not looked at in an image by the build; and the 45.8 MB is of an image built with the cache.
