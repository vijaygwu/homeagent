# Progress: three more kinds for the inspections and their agent (`m4-7-3`)

Spec: `docs/specs/m4-7-3-three-more-kinds.md`. Branch `m4-7-3-three-more-kinds`, cut from `main` at `87e15e8`, in the worktree `homeagent-m4-7-3`, with its own Compose project (`homeagent-m4-7-3`). The builder's choices are in `docs/decision-logs/0076-m4-7-3-choices.md`. This file is kept as the build goes; part two, the live runs, is not the builder's and is not begun.

## Where it stands

Part one is being built. Committed so far, in the job's order: the test that holds every picture of drawing 1 to one digest, taken before `server/world/pictures.py` was changed (`77aa3a9`); the six kinds, their five lists, the migration and the tuple of the first files' three kinds (`8b7df24`).

Nothing of this piece is pinned yet: no digest of a picture of drawing 2, no hash of a new file of the world, no digest of a draw. The first hand-back, after the samples of drawing 2 are drawn, comes before any of them.

## Stops, first

None so far.

## Where the code was not what the spec said

1. **A test pins `server/world/sightings.py` and its test file to their bytes.** `server/world/tests/test_inspection_cases.py::test_the_module_asks_the_worlds_one_reading_and_has_no_table_of_its_own` holds the SHA-256 of `world/sightings.py` and of `world/tests/test_sightings.py` to what `main` had at `0e17a63` (`SIGHTINGS_SHA256`, `SIGHTINGS_TEST_SHA256`). The spec has this piece change the first ("The three tables and the three branches", and `unsettled`) and its test ("A test holds every line of the three templates to be a key"), and does not name the pin. The two digests are brought to the files as this piece leaves them, as packet rule 2 and inbox rule 1 have it for a digest of a file a later spec changes ("brings its digest to the change and says so"); the test's other assertions are as they were. Listed under "Edits to existing tests", table 2. It is no stop: the spec names both files as changed, and the test still holds each byte for byte.

## The first commit: one digest over every picture of drawing 1

`server/world/tests/test_inspection_cases.py::test_every_picture_of_drawing_1_is_what_it_was`, added in `77aa3a9` with `server/world/pictures.py` as the branch was cut with it. One SHA-256 over 693 pictures: the 33 samples of `make picture-samples` and the 660 cases of `inspection-golden.jsonl` of seed 1 at full scale, in the order the command and the file give them; each picture goes in as the count of its bytes, eight bytes with the greatest first, and then its bytes. The digest is `a984a28778aee87965c394219250744adfdd0a92ce4a1f1246c3a847d033fd36`, and came out the same in two processes. The test stands in that file since the file's own fixture builds the first golden file once for a run; it took 3.2 seconds to draw the 693.

## Drawing 2 and its samples (commit `402dabf`): the first hand-back

Nothing of drawing 2 is pinned. The samples are in `var/pictures/` of this worktree, which git ignores, written by `make picture-samples` on `402dabf`: the 33 of drawing 1 as they were, `34-…png` to `57-…png`, `sheet.png`, `sheet-2.png`, which sets the 24 new ones side by side at half their size, and `scenes.txt`, whose lines 34 to 57 say what each new scene holds. The 33 pictures of drawing 1, `sheet.png` and the first 33 lines of `scenes.txt` are byte for byte what the command wrote on `8b7df24`, before `pictures.py` was changed (`cmp`, file by file).

The build added 24 samples. Every one is of drawing 2 and holds a mailbox, upright unless the sample is about the mailbox.

| Sample | What it is meant to show |
|---|---|
| `34-mailbox-upright` | a mailbox standing upright, by day; clear paving and a clean wall; number 0714 |
| `35-mailbox-upright-dusk` | the same at dusk, the home turned; 2306 |
| `36-mailbox-leaning` | a mailbox leaning, by day; 581 |
| `37-mailbox-leaning-dusk` | a mailbox leaning, at dusk, the home turned; 0093 |
| `38-mailbox-down` | a mailbox down, its post flat on the ground, by day, the home turned; 4127 |
| `39-mailbox-down-dusk` | a mailbox down, at dusk; 66 |
| `40-weeds` | weeds through the walk and the driveway, by day, beside a kept lawn; mailbox upright; 1350 |
| `41-weeds-dusk` | weeds at dusk, the home turned; 07 |
| `42-mildew` | mildew down the wall from under the roof, by day; 8402 |
| `43-mildew-dusk` | mildew at dusk, on a home of two storeys; 219 |
| `44-mailbox-bins-at-curb` | a leaning mailbox beside bins at the street's edge, the home turned; 5068 |
| `45-mailbox-boat` | an upright mailbox beside a boat on the driveway; 933 |
| `46-mailbox-car-across-walk` | a leaning mailbox beside a car across the walk; 12074 |
| `47-mailbox-sign-three-lines` | a mailbox down beside a sign of 40 characters on three lines, the home turned; 3391 |
| `48-weeds-car-on-driveway` | weeds beside a car on the driveway; 0260 |
| `49-mildew-wall-0` to `54-mildew-wall-5` | mildew on each of the six wall colours; 17, 4850, 736, 90155, 628, 3009 |
| `55-mildew-covered` | mildew on a covered picture: the wall and the number in view, the paving and the mailbox under the blur; 1846 |
| `56-lawn-overgrown-paving-clear` | an overgrown lawn with clear paving: no weeds in the walk or the driveway; mailbox upright; 0512 |
| `57-weeds-lawn-kept` | weeds in the paving beside a kept lawn; 775 |

What the builder saw, on `sheet-2.png` and in `38`, `40`, `42` and `56` at full size. The three states of the mailbox are told apart at half size: a box on a straight post, a box on a post at a slant, and nothing standing. A mailbox that is down is small: at full size it is a grey box with a red flag tipped on the ground with a cream post flat beside it; at half size it is a small thing on the grass, and what it is cannot be said from the sheet alone. Weeds are bright green tufts on dark cracks of the walk and the driveway, and nothing like them stands on the lawn. Mildew is dark green-grey staining that hangs from the roof line in streaks of uneven length; on a home of one storey it has 32 rows between the eave and the window, so its streaks are short there, and on a gable it follows the roof's edges.

**Sample 56 is the one to read hardest.** As drawing 1 draws it, the lawn's growth stands up to 24 rows over the near edge of the paved strip beside the garage, to the right of the driveway. The walk and the driveway themselves are bare. The builder does not read it as weeds in the paving: the growth is olive blades with yellow heads that rise from the yard, and weeds in the paving are bright tufts on cracks. A strict reader can still say that grass stands over paving there. If the founder's session reads it so, one number keeps drawing 2's growth off every paved surface: `STRIP_GROWTH_2` of `server/world/pictures.py`, 20 today and 0 for that, which drawing 1 never reads (decision log, item 16).

A picture of the 57 took 0.005 seconds to draw on average in the container and 0.010 at the slowest, a sample of drawing 1; the heaviest scene of drawing 2 a test draws took 0.014. The largest sample is 18,040 bytes, `33-everything` of drawing 1; the largest new one 15,605, sample 56; the heaviest scene of drawing 2 is 21,634 bytes, against the limit of 60,000.

### What the founder's session read, and the two things drawn again

The founder's session read every new sample at full size before it opened lines 34 to 57 of `scenes.txt`, and a second reader read shuffled copies under neutral names, the 24 and two of drawing 1. Both readings gave, for all 24, the number, the mailbox's state, whether weeds stand in the paving and whether the wall holds mildew that the scene has. Two things were ordered drawn again before anything is pinned:

1. **Sample 56.** Both readings called the walk and the driveway bare, but the second reader said, unasked, that the fringe over the paved strip beside the garage "could be taken as growth on the driveway". So, as the spec's bullet "Before anything is pinned" has it, drawing 2 draws the lawn's growth clear of every paved surface: `STRIP_GROWTH_2` is 0 as written, and a test holds, for the tree's own value, that no pixel of an overgrown lawn's growth lies in the walk, the driveway, the strip beside the garage or the band at the street's edge, for both ways a home is turned. Drawing 1 stays as it is, to the byte.
2. **The mailbox that is down, at dusk (sample 39).** Both readings said down, but at dusk the flat post was nearly the colour of the band at the street's edge and lay against it, and the second reader wrote that it "could be read as a leaning box with no post". The fallen post is drawn so that it is told from that band at dusk as well.

Both were drawn again in `4d8a550`. `STRIP_GROWTH_2` is 0, and `test_an_overgrown_lawn_is_kept_off_the_paving_by_one_number` holds, with the tree's value and for all four shapes, that no pixel of rough grass, and no pixel that differs between the overgrown and the kept picture of drawing 2, lies in the walk (columns 293 to 332, rows 330 to 539), the driveway (495 to 694 by 330 to 551), the strip beside the garage (695 to 799 by 330 to 379) or the band at the street's edge (rows 540 to 551), and that drawing 1 still stands on the strip's last 24 rows and on no other paved place. A mailbox that is down lies eight rows up the yard (`MAILBOX_DOWN_GAP`), and `test_lawn_lies_between_a_mailbox_that_is_down_and_the_streets_edge` holds, for the four shapes, a kept and an overgrown lawn, the six walls, by day and at dusk, that eight rows of lawn and nothing else lie between the lowest pixel of the mailbox and the band. The test that holds drawing 2 to drawing 1 for the ten earlier values has one exception, written as exactly drawing 1's rough pixels on the strip's last 24 rows, where drawing 2 must show paving; a kept lawn is still pixel for pixel drawing 1's. Two breaks, each caught: the growth left at 20 rows (5 tests), and the post back against the band (8 tests).

The samples were written again by `make picture-samples` on `4d8a550`. The bytes of `38-mailbox-down`, `39-mailbox-down-dusk`, `47-mailbox-sign-three-lines`, `56-lawn-overgrown-paving-clear` and `sheet-2.png` changed, and of no other file: the 33 of drawing 1, `sheet.png`, the other twenty new samples and `scenes.txt` whole are byte for byte what they were at the first hand-back. What the builder saw: in 39 the tipped box with its red flag and a grey bar beside it, with a line of dark lawn between the bar and the band, dim at dusk but a thing of its own; in 56 the strip beside the garage bare, with a straight edge, and no growth on the walk, the driveway or the band.

Seen by the readers and left as it is: the boat's motor stands close to the upright post in sample 45, clear of it, and was read right; mildew at dusk in sample 43 is near black, and was read as staining; and the vent under a gable's peak sits among the streaks.

Where the code was not what the spec said, for the drawing: no sign that `check` takes makes a board of three lines of twenty characters, since a sign has 40 characters at most; the tests hold the mailbox and the driveway's weeds clear of that largest rectangle written out, and of the widest and the tallest board a sign can really make.

## The pins, set after the second hand-back

The founder's session read the four redrawn samples and allowed the pins. Before the three scenes were pinned, the 60 files of `var/pictures/` were held by their SHA-256 to the ones handed back, and they were the same.

- **Three scenes of drawing 2** (`8108376`), in `server/world/tests/test_pictures.py`, beside the three of drawing 1, each written out with the digest of its sample as `make picture-samples` wrote it at `4d8a550`. The builder looked at each at full size. `40-weeds`: a one-storey home by day, number 1350, bright green tufts on the cracks of the walk and of the driveway, a kept lawn, a clean wall, the mailbox upright. `43-mildew-dusk`: a home of two storeys at dusk, number 219, dark streaks of uneven length under both eaves, the upper storey's and the wing's, windows lit, paving clear, the mailbox upright. `47-mailbox-sign-three-lines`: a turned home by day, number 3391, the mailbox down, its box tipped with the flag up and its post flat with lawn under it, beside a white board on two posts that reads "TOMATO PLANTS AND HERBS SOLD HERE SUNDAY" on three lines; paving clear and walls clean.
- **The world's two second files** (`9b1487d`): `documents-2.jsonl` is `93d8b4ef…23f6` and `inspections-2.jsonl` is `5c411fa5…8621` for seed 1 at full scale, each computed in two processes with different hash seeds, from freshly generated worlds, and again by `manage.py build_upkeep` beside the builder's loaded world, which printed "both files are the pinned ones".

## The world's second files (commits `e43cbab`, `9b1487d`)

The builder wrote `server/world/sightings.py`'s three tables, three branches and `unsettled`, `may_also` of a right reading, the three templates, the two offsets and the make targets. A part wrote `server/world/upkeep.py`, `build_upkeep` and the tests: `server/world/tests/test_upkeep.py`, 17 tests, and 215 cases added to `test_sightings.py` after the 41 it had. Every number of the spec's section came out, at full scale and at the small scale; the car stands before 18 of the 38 clean homes in view at full scale.

The draws, as built, from `random.Random(seed + UPKEEP_SEED_OFFSET)`: for every association in key order three draws of `randrange(3)`, for walks, walls and mailboxes, whether or not it gets a document; for each home of the round by label its house and its garden, four draws; the shuffle, one draw for each place from the last down to the second; and one draw of `randrange(2)` for each place of the shuffled order, whatever it shows, used only for a clean home that is not covered. The round's day is no draw.

Where the code was not what the brief or the spec said: `write_golden` cannot write the first golden file for the small world (it stops with "no association can hold one more case of clean", as it did on `main`), so the test that the earlier files do not change holds five files at full scale and four at the small scale.

A break that no assertion caught at first: a mailbox `none` in a clean scene. `pictures.draw`'s own `check` raised as the file was written, so every test of the file ended in an error, but a build that draws no picture took the scene and the tests of `test_sightings.py` passed. Two assertions were added, in `test_draw_order` and in the test of the files' scenes in `test_sightings.py`: every scene built without a picture is `check`ed. The break made again for the build without pictures alone was caught by four tests.

## The migration, shown on loaded data

On the builder's own development database (`homeagent`, of the Compose project `homeagent-m4-7-3`) and on nothing else. The database stood at the inspections' second migration, as `make up` had left it before the third was written, and the demo's world was loaded into it by `manage.py load_demo` in the `tools` container, with the tree at `e43cbab`: "all 72 steps ran; the company gained 27009 audit entries", the number `main` gains. So the database held 88 tables and 103,705 rows, among them 135 rule lines, 2 rounds, 200 photographs with their 200 pictures, 16 findings, 14 violations, 15 notices, 2 closings, 98 readings with their 294 rule rows and 7 proposal rows, and no row of a new kind.

What was run: a script of the builder's under `var/m4-7-3/`, which is not tracked, read every table of `public` as the database's own superuser, which no fence holds back, and wrote for each its count of rows and one md5 over the md5 of every row as text; and wrote the catalog out line by line, every column with its type, default and nullability, every constraint with its definition, every index, trigger and policy, whether each table is fenced and forced, and every grant: 3,992 lines. Then `manage.py migrate --database owner inspections 0003`; the script again; `manage.py migrate --database owner inspections 0002`; the script again; `manage.py migrate --database owner inspections 0003`; and the script a fourth time.

What it showed:

- **The rows of every table are the same at all four moments, but for Django's own `django_migrations`**, which gained its one row (58 to 59), lost it and gained it again. The six tables that hold a kind, `photograph_reading`, and the tables that reference them or are referenced by them (`association`, `unit`, `document`, `proposal`, `agent`, `staff_user`, `inspection_round`, `inspection_photograph`, `inspection_photograph_image`, `violation_notice`, `violation_notice_sighting`, `violation_closing_proposal`, `photograph_look`) each kept the count and the hash they had.
- **The catalog moved in seven lines and no other**: the six checks on `kind`, each under its name, from the three names to the six, and `photograph_reading_rules_sent_check` from `rules_sent <= 3` to `rules_sent <= 6`. No column, index, trigger, policy, fence or grant changed.
- **Taken back**, the catalog was to the character what it was before: the seven checks as the second migration wrote them. **Applied again**, it was what it was after the first time.
- **With a row of a new kind the database refuses to take it back.** One row of `inspection_rule` of kind `weeds` was written into that database around the commands, as the superuser, a copy of the first lawn line's columns. `migrate --database owner inspections 0002` then failed with `check constraint "inspection_rule_kind_check" of relation "inspection_rule" is violated by some row`, the migration stayed applied and the check kept its six names. That row stays in the builder's development database until the gate's first script discards the database.

`test_the_third_migration_takes_seven_checks_away_and_adds_them_again` and `test_the_third_migration_changes_the_seven_checks_and_nothing_else` hold the same on the migration as it is written.

## Edits to existing tests

No existing test was skipped or deleted and no check was silenced. The builder read every line a part removed or replaced in an existing test, in the diff, before it was committed. Lines are as the files had them when each part ended.

### 1. A count or an exact list

| File | Line | Edit | Why |
|---|---|---|---|
| `web/src/states.test.ts` | 858, 885-887, 912-934 | docstring "three kinds" to "six"; the exact list of `RULE_KIND` gains its three entries | six kinds |
| `web/src/states.test.ts` | 1015 | the scan's list of names gains `Weeds`, `Mildew`, `Mailbox` | a kind's name is written in `states.ts` alone |
| `web/src/pages/inspections/Rules.test.tsx` | 2-5, 200-203, 208 | comments, the docstring and the test's title, "three" to "six"; the title now ends "the line that stands or that none is recorded". No other file cites the title | six cards |
| `web/src/pages/inspections/Rules.test.tsx` | 216-218, 220 | three names added to the cards' list; `cards[2]` to `cards[5]`, the last card | six cards |
| `web/src/pages/inspections/Rules.test.tsx` | 482-484 | three names added to the choices of **Kind** | the form offers six |
| `web/src/pages/inspections/Rules.test.tsx` | 854, 868 | docstring "three cards" to "six"; `toHaveLength(3)` to `6` | six cards |
| `web/src/things.test.tsx` | 606-617, 624-626 | the list of kinds and its expected texts, three to six | six kinds |
| `web/src/api/commands.typecheck.ts` | 1419, 1512-1513, 1532 | three comments that listed three kinds; no code | words |
| `server/inspections/tests/support.py` | 70-75 | `KINDS` three to six; `WEEDS`, `MILDEW`, `MAILBOX` and `NEW_KINDS` added. `test_rule_line.py:89` then runs for six kinds, three ids more, and `:244` walks six | the tests' own list of the kinds |
| `server/inspections/tests/test_reading_tables.py` | 313, 317 | the counts refused, `(-1, 4, 30)` to `(-1, 7, 30)`; the counts taken, `0..3` to `0..6` | `rules_sent <= 6` |
| `server/inspections/tests/test_reading_tables.py` | 428-435 | the exact list of `KINDS`, three to six | six kinds |
| `server/inspections/tests/test_reading_commands.py` | 529, 531-535 | `rules_sent=4` to `7`; four rules to seven, with `rules_sent=7` | six rule lines at most |
| `server/work/tests/test_inspection_things.py` | 94 | `RULE_KINDS`, three to six | the audit's `RuleKind` |
| `server/world/tests/test_inspection_cases.py` | 1464 | the count of offsets in `params.py`, `== 10` to `== 12` | two streams more |
| `server/world/tests/test_owner_mail.py` | 82-85, 685, 699 | a new list `LATER_OFFSETS = [11_000_003, 12_000_003]`; the other offsets are `[*OLDER_OFFSETS[1:], *LATER_OFFSETS]`; `== 10` to `== 12` | two streams more |
| `server/world/tests/test_pictures.py` | 295-297 | docstring of `test_no_picture_is_over_60000_bytes`, 33 samples to 57 | 24 samples more |
| `server/world/tests/test_pictures.py` | 585-609 | `test_a_scene_has_the_specs_values_and_no_others`: the list of a scene's names gains the three, with their defaults and choices | thirteen values |
| `server/world/tests/test_pictures.py` | 627 | `REFUSED`: `{"drawing": 2}` to `{"drawing": 3}`; a scene of drawing 2 with no mailbox is refused in the new `REFUSED_2` | drawing 2 is drawn |
| `server/world/tests/test_pictures.py` | 2053-2067 | `test_the_samples_hold_every_choice_of_every_value`: `28 <= len(SAMPLES) <= 36` to `== 57`; every earlier choice is held on the first 33 alone | 24 samples more |
| `server/world/tests/test_pictures.py` | 2190-2303 | `test_the_command_writes_the_samples_and_their_sheet`: `names[-1]` and `lines[-1]` to `[32]`; the list of files and the printed line gain `sheet-2.png`; the tiles are held for both sheets | a second sheet |
| `server/world/tests/test_inspections.py` | 176-204 | `CONDITIONS` gains the four new conditions with the words each text holds, and `FIRST_WORDS` the five words a new sentence begins with | sixteen sentences more in `OBSERVATIONS` |

### 2. Edits that go beyond a count or a list

| File | Line | Edit | Why it loses nothing |
|---|---|---|---|
| `web/src/pages/inspections/Rules.test.tsx` | 291-293, with 250-266 added | `queryByText("No rule recorded.")` null became `getAllByText(…)` of length 3, with the exact lines of the three new cards | the test's world holds the three earlier lines, and the view draws six cards: the sentence stands on the three new cards and nowhere else. The three cards with a line are still held to exact lists that do not hold it |
| `web/src/states.test.ts` | 1023-1025 | three lines added: the scan sees each new name | added assertions only |
| `web/src/pages/AgentRuns.test.tsx` | 3394-3460 | one row added to the table of "a reading's steps" | no row changed |
| `server/world/tests/test_owner_mail.py` | 672-673, 687, 689-692 | two assertions added, thirteen distinct offsets and "the offsets above mine are exactly `LATER_OFFSETS`"; the docstring says so | `SEED_OFFSET > max(OLDER_OFFSETS)` and the count of eleven stay. The places of the two new offsets in the file are not held there |
| `server/inspections/tests/test_reading_commands.py` | 479-484, 525 | words: the edge reads "the three rule lines in force", and `no_claim` names the new test for six | `taken().rules_sent == 3` is as it was |
| `server/inspections/tests/test_reading_tables.py` | 242, 249, 312, 406, 412 | words, "0 to 3" and "three kinds" to six | no assertion rests on them |
| `server/inspections/tests/test_rule_line.py` | 91-95, 184, 195, 199, 204-205 | words; line 184 is a parametrize id, "none of the six" | the same |
| `server/inspections/tests/test_tables.py` | 1177-1197, 1400-1424 | words, with a `no_claim` that the rows taken there are of the first three kinds | no code changed; the loops over the first three are as they were |
| `server/inspections/tests/test_finding.py`, `test_letter.py` | 595, 598; 265-267 | words | the same |
| `server/work/tests/test_inspection_things.py` | 93, 284, 309, 337, 701, 1062, 1277 | words | the same |
| `server/world/tests/test_pictures.py` | 2236-2237, and lines added to the same test | `scenes.txt` is read as bytes and decoded as ASCII, so that its first 33 lines are held to a digest; added: that digest, the digest of `sheet.png` as it was before any change, two lines of drawing 2, the thirteen names of each new line and each sheet's first caption | assertions added; the two digests are of drawing 1's files, which do not change |
| `server/world/tests/inspecting.py` | 165-215 | `scene_from` holds a line to ten names or to thirteen by its drawing; `shown` also names weeds, mildew and a mailbox that leans or is down for a line that holds the three values | a line of drawing 1 is still held to exactly ten names, and `shown` answers for it what it answered |
| `server/world/tests/test_inspections.py` | 54 | one import | no existing test there changed |
| `server/world/tests/test_inspection_cases.py` | 90-98, 708-714 | `test_the_module_asks_the_worlds_one_reading_and_has_no_table_of_its_own`: `SIGHTINGS_SHA256` and `SIGHTINGS_TEST_SHA256` are the digests of `world/sightings.py` and of its test as this piece leaves them, with a comment that names the two `main` had; the docstring says "what the piece that last changed it left" | the test still holds both files byte for byte. The founder's session agreed at the first hand-back that both digests are brought and that it is no stop |
| `server/world/tests/test_inspection_cases.py` | 724-729, 748 | the same test's two exact lists gain `unsettled`: what the module imports from `world.sightings`, and what `right_reading` calls | `right_reading` hands `unsettled` on as `may_also`, as the spec has it; both lists stay exact |
| `server/world/tests/test_sightings.py` | 16, 22, 30 | `import itertools` and two import lines widened; the module's docstring gained a paragraph | no existing test function, table or assertion changed; the new tests stand after the 41 cases it had |

### Left as they are, and what they now say

- Three comments of the Inspections pages say "three kinds" where there are six: `web/src/pages/inspections/Rules.tsx`, lines 2 and 37, and `web/src/pages/inspections/reading.ts`, line 15. The spec lets a file of that folder change "where a test shows one is needed", and no test shows a comment: the builder left them, for the founder's session to bring at the merge.
- Two docstrings of the server say "three at most" of the rule lines in force, where six can be: `server/inspections/standing.py`, line 137, and `server/inspections/status.py`, line 456. Neither file is in the spec's table, so they were left. The two like them in `server/inspections/api.py`, which the table names, were brought (lines 234 and 616).

## The server's six kinds (commits `8b7df24`, `731825b`)

The builder wrote the production code: `kinds.py`, the five lists, the migration, and `FIRST_KINDS` of `server/world/inspections.py`, which `build`, `_shown` and the summary there and `rules_by_association` and `_in_kind_order` of `server/world/inspection_cases.py` walk in the place of `RULE_KINDS`; neither module names `RULE_KINDS` any more. A part wrote the tests, in three new files of `server/inspections/tests/`:

- `test_six_kinds_tables.py` (rolled back, raw rows): criterion 1, and the one open violation of a home for each of the six kinds.
- `test_six_kinds.py` (rolled back, through the commands): criterion 2.
- `test_six_kinds_lists.py` (no database): criterion 3 on the server's side.

No test of the tree ran `makemigrations --check`: `test_the_third_migration_changes_the_seven_checks_and_nothing_else` asks Django's own comparison of every app's migrations with its models, which is what that command asks, and the command itself says "No changes detected".

Found by the part and left for the parts after it: until the fixed text's third version is built, `build_request` and the runner send a rule of every kind in force, six, while the reply's kinds are three; and `server/inspections/tests/test_statements.py` counts what the readings send with three lines in force, where a line's words are asked once for each line, so a round under six lines sends up to three statements more. The second is under "Not verified".

## The screens' six kinds (commit `40ee86f`)

A part of the builder's wrote the tests; no file of `web/src/pages/inspections/` needed a change, since every condition on a kind there is written for trash containers by name. `RULE_KIND` holds the spec's table word for word. Before the tests were brought, 8 tests failed with six kinds in `states.ts`: one of `states.test.ts` and seven of `Rules.test.tsx`. After: biome clean, `tsc` clean, 1,445 tests in 90 files (13 more than `main`'s 1,432).

## Deliberate breaks

Each was made in a copy under `var/`, one at a time, never in the tree, and put back. "Caught by" names the tests that failed for the reason meant.

### The six kinds, on the server (criteria 1, 2 and 3)

The migration's breaks were made on the part's own copy of the test database alone, as the owner: the inspections taken back to `0002_readings`, forward with the copy's broken `0003`, the tests, back, and forward with the tree's.

| Break | Caught by |
|---|---|
| The migration leaves `violation_closing`'s check out | 12 tests, among them `test_each_table_takes_the_six_kinds_and_refuses_a_seventh`, `test_the_seven_checks_carry_their_names_and_name_the_six_in_order`, both tests of the migration and the three flows of `test_six_kinds.py` |
| The migration writes `rules_sent <= 5` | 7, among them `test_a_reading_was_held_against_six_rule_lines_at_most` and the existing `test_reading_tables.py::test_a_reading_keeps_the_rules` |
| The migration's list has `mildew` before `weeds` | 4: the catalog test, by the definition's order, both tests of the migration, `test_every_list_of_the_kinds_is_the_six_in_their_order` |
| `RuleKindOut` without `mailbox` | 3: the flow of the mailbox, a 500 of `GET …/inspections`; the reading under six lines; the test of the lists |
| The audit's `RuleKind` with five | 3: the flow of mildew at `/api/audit`; the test of the lists; `work/tests/test_inspection_things.py::test_the_table_holds_the_seven_rules_and_what_came_with_them` |
| The payload of `record_inspection_finding` without `weeds` | 4: the flow and the closing of weeds, the reading under six lines, the test of the lists |
| The validator lets a pickup day through for `mildew` | `test_a_rule_line_of_a_new_kind_takes_no_pickup_day[mildew]`; the command then ended `failed` on the database's own check |
| `ABOUT["mailbox"]` reads "mailboxes" | the flow of the mailbox, at the draft; the test of the lists |
| `FIRST_KINDS = RULE_KINDS`, and again built from `RULE_KINDS[0..2]` | `test_what_was_written_with_three_kinds_keeps_three`, the second by its reading of the syntax tree |
| The second migration's list written with six | `test_what_was_written_with_three_kinds_keeps_three`, `test_the_third_migration_changes_the_seven_checks_and_nothing_else` |

### The second drawing (criteria 4, 5 and 7)

| Break | Caught by |
|---|---|
| Drawing 1's palette gains colours | 11 tests: the three pinned digests, `test_every_picture_of_drawing_1_is_what_it_was`, the first sheet's digest, `test_drawing_2_draws_for_the_ten_values…` |
| The mailbox drawn for drawing 1 too | 17: the same, and `test_a_picture_is_a_png_of_800_by_600_that_zlib_reads_back` |
| One column more of the door's knob, in both drawings | 6: the pins of drawing 1 and the first sheet, and nothing of drawing 2, which has no pin yet |
| `check` takes a scene of drawing 1 with `paving="weeds"` | `test_a_scene_is_held_to_its_drawing` |
| `check` takes a scene of drawing 2 with `mailbox="none"` | the same |
| The mailbox moved onto the bins at the curb | 9: both tests of the mailbox's place, the samples' test |
| The sign's board moved over the driveway | 15, `test_no_sign_hides_a_weed_of_the_driveway…` among them |
| A weed 8 pixels tall | `test_weeds_grow_through…` |
| Two weeds on the walk | 8, by `2 >= 3` |
| Mildew drawn on the garage door | `test_mildew_runs_down…` |
| Mildew in the colour of wall 4 | `test_mildew_is_told_from_every_wall…`, by day and at dusk |
| A mailbox leaning 16 degrees | `test_the_mailbox_stands_leans_or_lies…`, by `25 <= 16.9` |
| The mailbox drawn over the blur | 9, the test of a covered picture among them |
| `scene_json` writes thirteen values for drawing 1 | 3 tests of `test_inspections.py` |
| `scene_of` takes a line of drawing 2 with no `mailbox` | `test_a_line_is_read_by_the_drawing_it_names` |
| Five more: a line of drawing 1 with a new value taken; all 57 samples on the first sheet; drawing 1 reading `STRIP_GROWTH_2`; a weed half on the lawn; mildew that begins five rows under the roof | each caught |

No break of the drawing went uncaught. One test was sharpened on the way: the break of the lean first failed on a bare `assert False`, so the checks at half size now stand last, with their values.

### The standards and the world's second files (criteria 7, 8 and 9)

| Break | Caught by |
|---|---|
| The three draws taken only for an association that gets a document | `test_the_standards_are_written_where_the_owners_keep_their_lots`, `test_each_place_of_the_shuffled_order_shows_what_the_plan_gives`, `test_every_scene_is_its_homes_and_every_picture_its_scenes`, `test_draw_order` |
| The section on walls written for every association with the document | those, and `test_rule_lines_cite_the_sections_of_the_standards`, `test_the_round_photographs_the_homes_after_the_first_hundred`, `test_every_condition_drawn_is_one_the_wordings_name`, `test_build_upkeep_holds_each_file_to_its_pin` |
| A rule line for `mildew` where the document has no section on walls | `test_rule_lines_…`, `test_the_round_photographs_…`, `test_build_upkeep_…`; for `assoc-001` the build itself refuses |
| The round walked a day later | `test_the_round_is_walked_on_the_first_free_day_from_2025_05_12`, `test_build_upkeep_…`, the test of the files' scenes in `test_sightings.py` |
| Homes 100 to 149 | nine tests, `test_the_round_photographs_…` first |
| The plan's place 7 given mildew alone | `test_each_place_…`, `test_draw_order` |
| The plan's place 8 given weeds too | those, `test_every_condition_…`, the test of the files' scenes |
| Place 5 not covered | `test_each_place_…`, `test_every_scene_…`, `test_draw_order` |
| A mailbox `none` in a clean scene | not by an assertion at first, see "The world's second files"; after two added assertions, `test_draw_order`, `test_with_no_picture_asked_for_none_is_drawn`, `test_the_round_is_walked_…` and the test of the files' scenes |
| A scene of drawing 1 in the round | `test_each_place_…`, `test_every_scene_…`, `test_every_condition_…`, `test_draw_order` |
| A finding line written | `test_the_second_files_are_deterministic`, `test_the_round_photographs_…`, `test_draw_order` |
| The writer changing a byte of `inspections.jsonl` | `test_writing_the_second_files_changes_no_earlier_file`, `test_the_second_files_are_deterministic` |
| `breaches` naming weeds for an overgrown lawn | the case "an overgrown lawn with clear paving, under all six rules", the test of drawing 1's scenes, and the build's own refusal |
| `breaches` answering for a text that is no key | 108 cases of `test_what_the_standards_do_not_settle_has_no_answer` |
| `breaches` answering for weeds with a car across the walk | 18 cases of the same |
| `unsettled` naming the lawn for an overgrown lawn with weeds | two cases of `test_the_lawn_is_not_settled_for_weeds_beside_a_kept_lawn` |
| A wording of a template changed by one word | `test_every_wording_of_the_three_templates_is_a_key_of_its_table`, and the build's own refusal |
| The offset set to 9,000,003 | `test_the_new_parameter_is_the_specified_one` and four more |
| `random.shuffle` in the place of `randrange` | `test_the_module_keeps_the_worlds_rules` and seven more |
| One character of a pin changed | `test_the_files_for_seed_1_at_full_scale_are_the_pinned_ones`, `test_the_second_files_are_deterministic` |
| A template of two wordings taken | `test_a_template_that_is_not_three_plain_wordings_is_refused` |

### The six kinds, on the screens (criteria 3 and 22)

| Break | Caught by |
|---|---|
| `RULE_KIND` with `mildew` before `weeds` | 8 tests: both tests of the table in `states.test.ts`, both tests of the cards, the form's test and the three new tests of the form |
| `RULE_KIND` without `mailbox` | `tsc` fails (`TS2741: Property 'mailbox' is missing`), and 16 tests in 5 files |
| A word of a new kind's sentence changed | 4: both tests of the table, both tests of the cards |
| The rule form asks a pickup day for `mailbox` | "the form offers the six kinds, and no pickup day is asked for or sent for Mailbox" |
| The Rules view draws only the kinds that have a line | 10, the first test of the cards among them |
| The finding form offers a kind that is not in force | 4, among them "with only the rule for mildew in force the form offers that kind and no other" |
| A condition written as "neither lawn nor vehicles" in `CloseViolation.tsx`, `RecordFinding.tsx`, `Rules.tsx` | the new test of `CloseViolation.test.tsx`; the new test of the weekdays; the three new tests of the form |
| "Mailbox" written in `AgentRuns.tsx` itself | the scan of the new test of `states.test.ts` |
