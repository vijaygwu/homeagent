# Progress: inspections by hand (`m4-7-1`)

Spec: `docs/specs/m4-7-1-inspections.md`. Branch: `m4-7-1-inspections`, cut from `main` at `1279d26`. Worktree: `/Users/vraghavan/homeagent-m4-7-1`, Compose project `homeagent-m4-7-1`. Choices the spec left open: `docs/decision-logs/0070-m4-7-1-choices.md`.

## Where it stands

Part one of two is built, on 2026-11-30: the drawing module, the command that writes its samples, the target `make picture-samples` and their tests. The founder's session looked at the samples and said that, as far as it can judge, the drawings stand as drawn, and that part two starts while the founder still looks at the sheet.

Part two is being built, in the order of the job's rule 7. Until a second message says the founder has agreed to the drawings, no hash is pinned, the digests of three scenes are not pinned, and `inspections.jsonl` is not written.

Nothing is pushed, and nothing is merged into `main` or from it.

## Stops, first

Two, both in part two. Neither is settled by the build; everything that does not depend on them goes on.

### S1. A file outside the table: the settings' own test

`server/homeagent/tests/test_settings.py` is not in the spec's table "Files this piece changes". Its fixture `hosted` builds the environment a hosted copy's settings load under: it takes `HA_TESTING`, `ANTHROPIC_API_KEY` and `BRAINTRUST_API_KEY` out, the three things `HA_HTTPS=1` refused on `main`. This piece adds a fourth, `HA_PHOTOGRAPH_UPLOADS`, which `.env.example` sets to `1` and `docker-compose.yml` hands to `tools`, as the spec says. So wherever `.env` holds the line, three tests of that file fail, since the settings now refuse to load under `HA_HTTPS=1`:

- `test_https_marks_the_cookies_and_leaves_the_local_names_out`
- `test_hosted_copy_refuses_a_model_key_and_the_testing_switch`
- `test_hosted_copy_refuses_a_braintrust_key`

What is needed: one line in the fixture `hosted`, `laptop.delenv("HA_PHOTOGRAPH_UPLOADS", raising=False)`, beside the three that are there, and the fourth thing named in the fixture's docstring and in the file's. No assertion changes. The change is not made. The job's rule 5 lets a count or an exact list of an existing test be brought without asking; a line of a fixture's setup is neither, so it is put to the founder's session. Until it is answered those three tests fail on this branch wherever `.env` holds the line, and `make check` cannot pass.

### S2. Two sentences of the spec that cannot both hold: the fixture, and a row of every fenced table

The spec's section "Fixture" says: "The tests' fixture gains nothing: its counts stay 57 commands and 59 audit entries. The ten tables join `FENCED_TABLES` with no row for a company". The spec's section "Files this piece changes" says: "no assertion is taken out or made looser".

Three tests that are on `main` assert that every fenced table holds a row for the fixture's company, which the ten tables then do not:

- `server/actions/tests/test_api.py::test_cross_company_commands`: `assert all(b_before.values())`
- `server/ledger/tests/test_registry.py::test_cross_company_ledger_commands`: `assert all(b_before.values())`
- `server/packets/tests/test_commands.py::test_making_a_packet_changes_no_books`: `assert all(count > 0 for count, _ in before.values())`

Each reads the tables from the database (`fenced_tables` of `server/actions/tests/world.py`), so each fails as soon as the ten tables exist with no row. The ways there are, none of which the build has taken:

1. The shared fixture gains a row of each of the ten tables for each company, as the vendors' records and the sign-offs did. Its counts of 57 commands and 59 audit entries then grow, `FENCED_TABLES` holds the rows, and the tests that count the fixture's commands and entries are brought to it.
2. The three tests leave the ten tables out of what they ask, which makes an assertion looser.
3. Each of the three tests makes the rows itself before it counts, which adds lines to three test files, two of them outside the table.

Until it is answered `server/tenancy/tests/test_fence.py` holds the ten tables with no row, as the spec's "Fixture" says, and those three tests fail on this branch.

## Where the code was not what the spec said

Read against the code at `1279d26` before part two was built.

- "Current State" gives `server/world/params.py:255` for the 13 events of the type `violation_observed`; the 13 is on line 254. Nothing rests on it.
- The spec has every existing test that holds a row of every fenced table pass with the fixture unchanged. Three do not: stop S2 above.
- The spec's table of files does not name `server/homeagent/tests/test_settings.py`, which the new refusal of the settings reaches: stop S1 above.
- Everything else "Current State" says of the code was found as written: the action layer's stored payloads (`execute.py:95`, `:381`, `:344`, `api.py:127`), `on_validation_error` and the URL names that begin `command_`, the control commands and their test, `lock_unit`, a thing of the audit log, the eight tabs, the seven kinds of work, and the two statements of `server/documents/tests/test_tables.py` that truncate `document`.

## Part two: which condition breaks which wording

`server/world/sightings.py` holds the one table of criterion 19: from each wording of the world's rule on trash and of its rule on parking to the conditions that wording forbids, keyed by the template's line as it is written. `breaches(scene, rules, walked_on)` gives the kinds a scene breaks, an empty answer for a scene that breaks nothing, and no answer where the texts do not settle it. It reads no file, no database and no clock, and pins nothing: it was built before the drawings were agreed since nothing of it rests on a picture's bytes. `server/world/tests/test_sightings.py` holds it with 41 tests, none of which needs a database, one of which holds every line of the two templates to a key of the table.

Deliberate breaks, each made alone in a copy of `server/` under `var/`, never in the tree, and each seen caught by that file:

| # | Break | Caught by |
|---|---|---|
| 1 | The day before the pickup day taken for two days before it | `test_what_the_texts_do_not_settle_has_no_answer`, its three cases of the day before the pickup day |
| 2 | Bins beside the garage under the first wording on trash answered as breaking nothing, and not as no answer | the same test, its two cases of bins beside the garage |
| 3 | Bags on the pickup day answered as breaking nothing | the same test, bags on the pickup day under both wordings |
| 4 | The pickup day's leave taken out | `test_a_scene_breaks_what_the_wordings_forbid`, the three cases of bins on the pickup day and the case of bins at the curb with a car on the lawn |
| 5 | An overgrown lawn breaks a lawn rule that is not in force | the same test, "an overgrown lawn where no lawn rule is in force" |
| 6 | A car across the walk under the first wording on parking answered as breaking nothing | `test_what_the_texts_do_not_settle_has_no_answer`, its two cases of a car across the walk |
| 7 | A text that is no key of the table answered with what was found so far | the same test, the four cases of a rule on trash in other words, with one letter changed, and with no pickup day |
| 8 | `bags` taken out of the first wording on trash | `test_a_scene_breaks_what_the_wordings_forbid` ("first trash wording: bags on another day") and `test_every_wording_of_the_two_templates_is_a_key_of_the_table` |
| 9 | `beside_garage` taken out of the second wording on trash | the two cases of bins beside the garage under that wording, and the table's test |
| 10 | `boat` taken out of the first wording on parking | "first parking wording: a boat, with a car on the driveway", and the table's test |
| 11 | `car_across_walk` taken out of the second wording on parking | "second parking wording: a car across the walk", and the table's test |

None went uncaught.

## Part one: the drawings

### What was built

| File | What it is |
|---|---|
| `server/world/pictures.py` | `Scene`, a frozen dataclass of the spec's ten values and no others; `draw(scene)`, a PNG of 800 by 600 pixels with a palette, remembered by scene for the length of the process; `canvas`, `colours` and `encode`, the three it is made of; `check`, which refuses a scene the drawing does not draw |
| `server/world/management/commands/draw_picture_samples.py` | The 33 named scenes, the sheet, `scenes.txt`, and the command `draw_picture_samples --out DIR` |
| `server/world/tests/test_pictures.py` | 84 tests, none of which needs a database |
| `Makefile` | The target `picture-samples`, which hands the command `var/pictures/` |

The drawing is plain Python: it imports `re`, `dataclass`, `isqrt` and the two checksums of `zlib`, and nothing else. It writes the compressed stream itself, as one block of the fixed codes of the DEFLATE format, and calls no compressor. It uses whole numbers alone, no random call, no set and no clock. A test reads the file's syntax tree and holds each of these.

### What was measured

Measured with `docker compose run --rm tools uv run manage.py draw_picture_samples --out /repo/var/pictures`, on the founder's laptop, three times, with nothing else running in the stack. The command draws each sample once, without `draw`'s memory, and times it.

| What | Measured | The spec's line |
|---|---|---|
| Seconds for a picture, on average over the 33 samples | 0.006, 0.006 and 0.005 | 0.15 or less |
| Seconds for the slowest sample of a run | 0.014, 0.010 and 0.010 | 0.15 or less |
| Bytes of the largest sample, `33-everything.png` | 18,040 | 60,000 or less |
| Bytes of the smallest sample, `01-clean.png` | 7,935 | |

A clean home is about 8,000 bytes and a home with an overgrown lawn about 16,000: the uneven grass is most of a picture's bytes. At these seconds the 400 pictures of `scripts/check_inspections.sh` are about three seconds of drawing.

### The samples

`make picture-samples` writes 35 files to `var/pictures/`, which git ignores: `01-clean.png` to `33-everything.png`, `sheet.png` and `scenes.txt`. The sheet is 2,456 by 1,988 pixels and sets the 33 side by side at half their size, six to a line, each with its place in the list and its name. `scenes.txt` has one line for each sample, with every value of its scene.

Every choice of every value of a scene is in one sample at least, which a test holds: the four shapes, the six colours of a wall and the four of a roof, the three lights, the two lawns, the four choices of containers, each of the five vehicles and none, a covered picture and an open one, a number of none and of one to five digits with every digit among them, a sign of one, two and three lines with every letter and digit among them, and the four gardens.

### What the tests hold

All in `server/world/tests/test_pictures.py`. Criterion 18 has five clauses; four are held now, and the fifth, the pinned digests of three scenes, is written once the drawings stand.

| What | Test |
|---|---|
| `zlib` reads every sample back to 800 by 600 pixels, to the rows that were painted; a picture's chunks are the header, the palette, the data and the end, so it has no transparency and no text | `test_a_picture_is_a_png_of_800_by_600_that_zlib_reads_back` |
| No sample is over 60,000 bytes, nor the heaviest scene of each shape, by day or at dusk | `test_no_picture_is_over_60000_bytes` |
| The same scene gives the same bytes, in this process and in a new one under two hash seeds | `test_the_same_scene_gives_the_same_bytes_in_every_process` |
| `draw` remembers what it drew | `test_draw_remembers_what_it_drew` |
| `pictures.py` calls no compressor and keeps the rules of the world's code | `test_the_file_calls_no_compressor_and_keeps_the_worlds_rules` |
| The stream is one `zlib` reads back, whatever the rows | `test_the_stream_reads_back_whatever_the_rows`, `test_the_stream_reads_back_arbitrary_bytes` |
| A scene has the spec's ten values and no others | `test_a_scene_has_the_specs_values_and_no_others` |
| A scene the drawing does not draw is refused, 33 of them | `test_a_scene_this_drawing_does_not_draw_is_refused` |
| Every choice of a value is another picture | `test_every_choice_of_a_value_is_drawn_and_is_another_picture` |
| The number stands on bare wall beside the door, 28 pixels tall, dark on light, and is read back from the picture in every shape; nothing stands where it is empty | `test_the_number_stands_beside_the_door_and_is_read_back`, `test_no_two_letters_are_drawn_alike` |
| In the dark a picture has one colour; at dusk it has the rows of the day, is at least a third dimmer, and two colours that differ by day still differ | `test_the_dark_leaves_nothing_and_dusk_keeps_everything_apart` |
| An overgrown lawn stands above the sill in every column of the yard, 30 pixels and more, under the plate, and leaves the walk and the driveway as they were | `test_an_overgrown_lawn_stands_above_the_sill_across_the_whole_yard` |
| Containers stand where their names say | `test_containers_stand_where_their_names_say` |
| Each vehicle stands where its name says, none hides another, and five together are the five alone | `test_vehicles_stand_where_their_names_say_and_none_hides_another` |
| A covered picture shows nothing but the blur from row 318 down and leaves the plate as it was | `test_a_covered_picture_hides_the_yard_and_leaves_the_number` |
| A sign stands on three lines at most, of 20 letters at most, in letters 21 pixels tall, is read back from the picture, and shares no place with a vehicle, a container or the plate | `test_a_signs_words_stand_on_three_lines_at_most`, `test_every_sign_fits_three_lines_of_twenty_letters`, `test_a_sign_is_read_back_and_hides_nothing_a_finding_rests_on` |
| A garden hides nothing a finding rests on | `test_a_garden_hides_nothing_a_finding_rests_on` |
| The samples hold every choice of every value | `test_the_samples_hold_every_choice_of_every_value` |
| The command writes the 33 pictures, the sheet and `scenes.txt`, and removes a sample an earlier run left | `test_the_command_writes_the_samples_and_their_sheet` |

A test of the stream's own found a fault before anything was committed: a picture one pixel wide was written with a copy of two bytes, which the format does not have. No picture and no sheet is that narrow; `encode` now writes such a row as runs.

### What I saw in the samples

I looked at the sheet as it stands, at 14 of the 33 samples at their full size as they stand (`02`, `03`, `08`, `09`, `10`, `12`, `14`, `17`, `19`, `23`, `26`, `28`, `29`, `33`), and at 12 others at their full size before the last small changes, which moved the foot of a tree's trunk, a shrub's last row, the edges of a weed's head and the bags by one to three pixels (`01`, `07`, `11`, `15`, `16`, `20`, `22`, `24`, `27`, `30`, `31`, `32`). Seven I saw on the sheet alone. Each number read as its scene's, the zeros with their stroke among them. The overgrown lawn reads as tall uneven grass with yellow weeds, against the mown bands of a kept one. The bins read as two wheeled bins, at the street's edge and beside the garage, and the bags as a heap of tied bags. The car on the lawn, the car across the walk, the trailer and the boat on its trailer each read as what they are, also with all five in one picture. At dusk everything is still told apart and the windows are lit. In the dark the picture is one colour. The signs' letters read, every letter and digit among them in `32-sign-every-letter.png`.

Three things the founder's session may want drawn again, said here so that they are looked at:

- A covered picture reads as a dark dome with a banded edge more than as a blur: a palette has no half-seen pixel. The number stays in view above it.
- A long sign, a line of 15 letters or more, stands partly over the walk (`31-sign-lawn-overgrown.png`, `32-sign-every-letter.png`).
- A zero has a stroke through it, as on a display of dots.

### Run in part one

- `make picture-samples`: exit 0.
- `make test`, on the tree as it is committed: exit 0, in 20 minutes 43 seconds. `server tests: 2600 collected, 2569 passed side by side, 31 passed one after another`, which is the 2,516 of `main` and this part's 84. Vitest: 938 tests in 51 files, as on `main`.
- `ruff check`, `ruff format --check` and `mypy` over the whole of `server/`: clean, 584 source files.
- The gates, the browser tests and `make check-prod` are part two's, at its end.

### Deviations from the job's rules, in part one

- Rule 2 has a file edited with the file tools and not by a shell rewrite. `ruff format` was run once on the two new files `server/world/pictures.py` and `server/world/management/commands/draw_picture_samples.py`, before any test of them existed, and rewrote both. Since then the formatter is only asked what it would change (`ruff format --diff`), and the change is made with the file tools.
- The job's reading list is read in two halves. Before part one: `CLAUDE.md` whole, the spec whole, decision log `0069` and `docs/specs/m4-7-2-photograph-reading.md`, with the code part one stands beside (`server/world/documents.py`, `staff_names.py`, a build command, the tests of the world's rules, the gate's own tests, the `Makefile`). The rest of the list, and the spec a second time, are read at the start of part two, which is what they are for.

### What was not verified, in part one

- That a model reads the samples as their scenes. I read them; the founder's session reads every one before anything is pinned.
- That another version of Python or another image gives the same bytes. The tests draw in one image, in two processes under two hash seeds. The module uses nothing whose result a version could change but `re`, `isqrt`, whole numbers and the two checksums.
- Scenes beyond the samples and the tests' own: 33 samples, the heaviest scene of each shape, and each thing a finding rests on in each of the four shapes.
