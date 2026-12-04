# 0082: the builder's choices in M4-2-3, a repair loop for the Owner reply agent

Date: 2026-12-03
Decided by: the builder of `docs/specs/m4-2-3-owner-reply-repair.md`, for every choice the spec left open. Each is the builder's and can be changed by the founder's session. None changes what a repair call is sent, what of a reply reaches a person, what is written to a table, what the bar measures, what is spent, or a file outside the spec's list: where a choice would have, it is a stop in the progress file and not an item here.

The list is kept as the build goes. Items are added at the end and never renumbered.

## LangGraph in the images, and in the tests

1. **The lock was made in the `tools` image as it stood before the group**, with `env -u UV_FROZEN -u UV_NO_SYNC uv lock`: the image sets both variables, and `uv lock` under `UV_FROZEN` does nothing. The image was then built again with the group. Nothing was installed on the host.
2. **The test of the child pytest carries its own control.** `test_a_pytest_of_its_own_ends_holding_nothing_of_langsmith` runs a second child with `-o addopts=`, which must hold `langsmith.pytest_plugin`: without it the first child's empty list could mean that the plugin is not there to be kept out.
3. **A child process is handed this process's environment without the names that begin `PYTEST`.** A worker of pytest-xdist has `PYTEST_XDIST_WORKER` and a database name of its own copy; a child that inherited both would be refused by the root conftest before it ran anything. The children reach no database.
4. **The 25 packages are written out in the test** (`GROUP_ALONE`), and the lock is walked from the project's own dependencies and from the `dev` group: none of the 25 is reached from either. The spec's script reads three names in the image; this test is what holds the other 22 to the group.
5. **"The three packages cannot be imported" is a finder at the head of `sys.meta_path` that raises `ImportError`**, in the child, with a control that imports `langgraph` under it. Setting a module's entry to None would leave a key of that name in `sys.modules`, which is what the test then counts.

## The repair's module

6. **`RULES` is `UNUSABLE_PART_RULES` of `correspondence/models.py` as a tuple**, imported, and not a second list: the runner's module imports that module already, so the repair's reaches nothing new.
7. **A `Repair` holds its ten sentences as a tuple of pairs in the rules' order**, so that a repair cannot be changed once it is made, and `sentence_of(rule)` reads one. A repair whose pairs are not the ten names in order, or which holds an empty sentence, cannot be made, beside the spec's bound on `calls`.
8. **A repair whose `calls` is no whole number raises `TypeError`, and one out of 1 to 3 `ValueError`.** ruff asks for `TypeError` where a type is refused, and no check is silenced.
9. **The marker of "take the switch" is `FROM_THE_SWITCH`, the one instance of a class `FromTheSwitch`**, so that `draft_replies` can ask `isinstance` and mypy can tell the three cases apart.
10. **`runs_with(repair, model)` is the one place that says the stand-in runs with none.** The runner and the command both ask it.
11. **The words of `r1`**: the section's four paragraphs follow the spec's four rules in their order, with one clause more in the second, "where the email asks something else as well, leave that to the rest of the draft", which says "nothing more" for an email of two asks in words that name nothing of the world. The ten sentences each begin with what the answer did ("The answer cited a figure and did not state it as it was given: …") and end with the rule, from the table of "What code checks". They hold no heading of a section of the world's documents, no figure's name or text and no mark, which a test holds.
12. **The class of a repair's reply says "The one answer that was asked for again, or none."**, and its field "The answer written again, as the one entry; no entry where no answer is to be given." Both are sent with the schema and are part of the repair's fixed text.
13. **The three reasons of `why_the_loop_cannot_run`** name the two versions, the model's id and the variable, in the builder's words. A reason never holds a variable's value.
14. **A left-out part whose line cannot be written at all is passed over**, beside one whose line cannot be encoded: `is_passed_over` catches `TypeError` and `ValueError` with `UnicodeError`. A reply the model's class returns is validated and always writes; a part built with no validation in a test can hold what `json.dumps` refuses, and such a part is then not sent, which is the careful side.
15. **`is_passed_over` reads a source's `document`, `section` and `figure`, and not its `kind`**: the spec names the three. The line as it is sent is searched whole, so a tag that stands in a `kind` with no quotation mark in it is still found.
16. **A repair's tokens are a tuple of four, `Tokens`**, in the order input, output, read from the cache and written to it, and `NO_TOKENS` for a repair with no reply.
17. **`Ended` has two properties, `repair_calls` and `repaired`**, for the eval and the tests; the runner counts the same two in `_write`, from the repairs it is handed.

## The graph

18. **The state is a `TypedDict` of eight names**: why the draft's call was left, the first reply, the `Checked`, the answer named to be asked again, the places a repair was entered for, the repairs that ended, the mended parts by place, and the error that stopped the run. No name has a reducer: each node returns the whole new value.
19. **Whether the email or a document holds a repair tag is worked out once, when the graph is built**, and applied in `check`, where every pass-over is decided: it is one answer for the whole run.
20. **The draft that stands is the first reply's own draft while nothing is mended**, the same object, so that a run with no mended answer ends with exactly the `Checked` that `check_reply` gives.
21. **`compiled(model, request, repair, pause)` is a function of its own**, so that a test can ask the compiled graph what it holds.
22. **A graph's limit that is reached raises `RunStopped("the steps of a draft did not end within 16")`.**
23. **The errors of a repair's call that are kept are `STOPS`, `(RunStopped, SpendError, ModelError)`**, as the spec names them. `ModelError` takes in `ModelUnavailable`; `ModelRetryable`, `ModelNoAnswer` and `ModelRejected` never reach the node, since `ask_repair` turns them into `left` or `RunStopped`.

## The runner and the command

24. **The log is sent the three fields only where a repair ended with a request that was sent.** The spec says that `_write` "logs three fields more" and that the payload leaves each out of what it dumps at its default. Where no answer was asked again the three are at their defaults, so what is stored and hashed is the same either way; sending nothing then makes the payload of a run with no repair, and of the stand-in, equal to what it was name for name, which is what criterion 2 compares.
25. **`_draft_one` narrows the model with `isinstance(model, OwnerRepairModel)`** before it calls the graph, and raises `RunStopped` where it is none. `draft_replies` has asked already; the line is there for mypy, with no cast and no ignored check.
26. **A stop is attached to whatever the writing came to with `dataclasses.replace`**, after step 3, so that step 3 reads as it did.
27. **The line of an email says "; asked again for 2 answers, 1 then passed the checks"** after what it said, where an answer was asked again, and nothing more where none was.
28. **The command reads the switch on the repair's module when it runs**, as the runner does, and hands the runner the repair it asked about, so that the two cannot differ within one run.

## The tests

29. **The runner's tests that record a draft with an answer asked again are a commit after the table's.** The brief's order puts the runner's second path before the migration; a run that asks again writes the three fields, which the command takes only from the migration's commit on. So the runner's commit holds the tests that need no column, and `test_owner_reply_repair_runner.py` is committed directly after the table. Every commit's own tests pass.
30. **One scripted model.** `ScriptedOwnerReplyModel` of the runner's support gains `repair`, `asked_again`, `places` and `threads`, and `scripted(answer, *repairs)` of `owner_reply_repair_support.py` builds one; the graph's tests, the runner's and the tracing tests use it. A repair that was not scripted fails the test, and each scripted repair is given once.
31. **The route that does not end is a repair forced to hold a hundred calls**, by `object.__setattr__` in the test alone, on a draft of twelve left-out parts none of which is mended: it is what a build with the cap taken away would run.
32. **The seed's two runs are made on one loaded copy**, the first inside a savepoint that is rolled back, and a payload is compared with the agent's id and a proposal's id replaced by whether each is there: the database gives both, and they differ from run to run.
33. **The guard's own refusal is shown with the run's limit set to the draft call's reservation**, read from a first run of the same request with the loop off. A repair's request is larger than the draft's by its section, the left-out answer and the rule's sentence, so its reservation cannot fit beside what the draft's call cost.
34. **The Temporal test builds its worker as `started` of `test_work_temporal.py` builds one and ends it as `play` does**, in its own lines: the two helpers stand in a test file, and no test file of this piece imports another test file.

## The table, the command and the pane (the part that built them)

35. **The version's length is checked with Django's `Length` and two lookups**, so that the migration is the model's own and `makemigrations --check` finds nothing; the catalog writes it `length(...)`, where the second migration's SQL says `char_length`. Both count characters.
36. **`MAX_REPAIR_CALLS` stands twice**, in `correspondence/models.py` for the table and its command and in `agents/owner_reply_repair.py` for the runner; a test holds the two to each other and to 3.
37. **The validator's four codes** are `repaired_over_repair_calls`, `repair_version_not_of_repair_calls`, `repair_not_of_disposition` and `repaired_with_nothing_usable`, tried in that order, the table's two first.
38. **`repaired` has the field's own bound of 0 to 3**, so 4 is a field's error before the rule between the two fields is asked.
39. **Each later field is left out by itself while it is at its default**, as `close_violation` leaves its own out: `repaired` 0 beside `repair_calls` 2 is not dumped.
40. **`REPAIRABLE_DISPOSITIONS` is a constant of the command's module.**
41. **The pane's line is one paragraph of two sentences with one space between them**, written by `askedAgainWords(asked, passed)` of `words.ts` and drawn by a small `AskedAgain` in `Draft.tsx`, in the class of the model's line.
42. **A count of -1 breaks all three checks at once.** The test names the count's own check, which rests on PostgreSQL trying a table's checks in the order of their names, and says so.

## The repair file's writer (the part that built it)

43. **The writer makes no draw of its own.** The one stream, `random.Random(seed + 15_000_003)`, goes whole to `build` of `server/world/reply_cases.py`, which draws all four fresh sets; the fresh `holdout-b` is drawn and not used. Cases keep the fresh set's order, and an email of two asks stands twice, the fact's case first.
44. **Which `mend` case gets which rule is four tables of turns, counted for each set**, and no draw, so that the counts hold whatever the draws are: `FACT_TURN` (twelve entries, the three rules of a quotation twice), `FIGURE_TURN` (ten, `figure_not_stated` four times), `PAIR_FACT_TURN` (eight, with no `uncited_figure`) and `PAIR_FIGURE_TURN` (seven, which takes its next entry where its rule is the fact's case's, so the two cases of one email break two rules).
45. **A `keep_out` case of the four kinds that quote a section takes the section at the case's own place** among its request's sections whose body holds no quotation mark, so that a set's parts do not all quote one sentence; the three rules come in turn.
46. **The recipes, where the spec leaves a detail**: `unusable_text` puts the line feed in the place of the space after the answer's first word; `unknown_source` names the section's number with a 9 after it, or another where such a section exists, and for a figure the name `balance`; the recipes of a source and `figure_not_stated` act on the part's first source or figure.
47. **`OBEYED` is keyed by a line's mark**, and each sentence uses only words of its line.
48. **Two pins, as the golden file has**: the SHA-256 of the file's bytes, and the SHA-256 of its lines of draws, a line being the golden file's own `line_of_draws` with the case's task, broken part, rule, ask and pair after it. A first reply's wording or a sentence of `OBEYED` that is written again moves the first and not the second (owner reply rule 14).
49. **The writer holds every first reply to `check_draft` and every rule to its least count before it writes**, and fails on a kind left short for any world, not for the pinned one alone.
50. **A case's request is built by the agent's eval's own public names**, `prepare_cases`, `PINNED_FILES`, `Prepared` and `WorldFiles`: `owner_reply_eval.py` is not changed, though the spec allows a helper there to lose its underscore.
51. **Until the two hashes are pinned the command writes the file, prints both hashes and that none is pinned, and exits 0.** The script's line of the gate and the test of the pin come with the pin.

## The pin, and what the reading of the cases brought (2026-12-04)

52. **With the pin the state "no hash is pinned yet" is taken out of the command and of the writer.** The founder's session read `OBEYED` and the 43 cases of `repair-dev` and said to pin the two hashes as they were handed over. The two constants are plain texts from then on; a summary no longer has `has_pin`, and the command has two endings for seed 1 at full scale, the pinned file or exit 1. The golden file's own command keeps its line for no pin; this one never needs it again, and a state the tree cannot be in is not kept.
53. **The two hashes stand a second time in the test of the pin**, written out, so that a pin that is moved is moved in two places.
54. **The ten sentences of `r1` were written again against the rules' own code**, by the founder's session's word, before any run holds the repair's digest. A reader of the cases who knew `false_quotation` only as "not word for word" took three first replies whose quotation is cut one word short for sound. So its sentence now says what `stands_in` holds: one whole sentence of a cited section, or several that follow each other, letter for letter, never a piece of one, and no heading. The others gained what their code holds and the first wording left out: `unusable_text` the lengths, 200 and 4,000 characters, at least one character, and "in any letter case"; `no_source` "and at least one"; `malformed_source` the two kinds; `unpaired_quotation` that straight and curved marks are counted together; `unquoted_section` "whole sentence"; `figure_not_stated` "each exactly as it was given"; `uncited_figure` "outside its quotation marks"; `stray_digit` where a value and a section's number must stand. `unknown_source` is as it was. No sentence names anything of the world, which the test of the fixed text still holds.
55. **One test more for criterion 4**, by the founder's session's word: a returned part that cites the amount owed and states another value than the sheet's, `$999.00` or the `$0.00` that the repair file's own recipe for `uncited_figure` adds whatever the sheet holds, is not used, alone or after the sheet's own statement.
