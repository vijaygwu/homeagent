# 0076: the builder's choices for three more kinds (`m4-7-3`)

Date: 2026-12-02. Spec: `docs/specs/m4-7-3-three-more-kinds.md`. Progress: `docs/progress/m4-7-3-three-more-kinds.md`.

Each is a choice the spec left to the builder. None changes what a kind is, what a picture is meant to show, what a file of the world holds, what the agent is sent or proposes, or a file outside the spec's table. The drawing's own choices, items 8 to 17, are for the founder's session to look at with the samples: a picture that does not read as it is meant is drawn again.

## The six kinds and the migration

1. **The one digest over drawing 1 takes each picture as its count of bytes and then its bytes.** The spec asks for "one SHA-256 over the pictures of the 33 samples and of the 660 cases". Each picture goes into the one digest as the count of its bytes, eight bytes with the greatest first, and then the bytes, so that no two lists of pictures give one stream. The test stands in `server/world/tests/test_inspection_cases.py`, whose fixture builds the first golden file once for a run, and holds the first 33 samples by their place, so that the samples of drawing 2 after them move nothing.
2. **The tuple of the first files' three kinds is `FIRST_KINDS` of `server/world/inspections.py`.** `build`, `_shown` and the summary there, and `rules_by_association` and `_in_kind_order` of `server/world/inspection_cases.py`, walk it. Neither module imports `RULE_KINDS` any more, and a test reads both as syntax trees. `Shown.kinds()` walks it too: the first file's scenes hold none of the new conditions.
3. **The migration is written by hand as seven pairs of `RemoveConstraint` and `AddConstraint`**, the six checks on `kind` from one list of six names and the check on `rules_sent` with the number 6 written out, as the second migration writes 3. Django works the reverse out from the state before, so taking it back writes the checks as the second migration did, and fails on a row the three names do not take.
4. **The tests' own list of the kinds, `KINDS` of `server/inspections/tests/support.py`, holds six**, with `NEW_KINDS` beside it. Two existing tests that walk it then run for six kinds.

## The standards and which condition breaks them

5. **`unsettled` is empty where `breaches` gives no answer.** The spec has it name the kinds "for a scene that `breaches` answers". For a scene with no answer there is nothing to grade, and `right_reading` returns no reading before it would ask.
6. **`unsettled` names the lawn whether or not a rule on weeds is in force.** The spec's condition is weeds in the paving, a kept lawn and a lawn rule in force. In the world every association with a lawn rule has the standards, so the two readings differ only for a document a person recorded.
7. **A right reading holds `may_also`, and writes it only for the second golden file.** `RightReading.as_json` is what it was, three names, so that a case of the first file is written as it was; `as_json_with_may_also` writes `may_also` after `kinds`. `may_also` is empty for every scene of drawing 1.

## The second drawing

8. **The mailbox stands between the walk and the driveway, its post's middle at column 473 and its foot on row 539, the yard's last row before the curb, and it turns with the home.** It is drawn before the turn of the shapes 1 and 3, as everything it must be clear of is. It is the one free stretch at the street's edge: the largest board of a sign holds the left (columns 14 to 388, rows 421 to 533 with its posts) and the bins the right (704 to 799). Upright it holds columns 453 to 492 and rows 461 to 539; leaning, 422 to 476 by 466 to 539; down, 405 to 477 by 492 to 531 (item 16a). It leans and falls toward the walk, away from the driveway.
9. **A leaning mailbox leans 31.9 degrees** (a sine of 28 in 53), where the spec asks for 25 at least, so that it reads as leaning at half size.
10. **A mailbox that is down is its post lying flat with the box tipped at its end**, and not the upright mailbox turned a quarter: turned whole, the box stood on its end with the post in the air and read as a can with a rod.
11. **The mailbox is a light grey box with a red flag on a cream post**, which is seen by day and at dusk before a kept lawn and before an overgrown one.
12. **Mildew is patches of thin stain with dark streaks of uneven length under every eave of the front**, the wing's among them, with clean wall between the patches. Only bare wall takes the stain: never a door, a window, the garage door or the number's plate, and the stain ends 12 rows above the plate. The thin stain is half way between the wall's colour and the streak's, worked out for each of the six walls. A first drawing, of tapered drips, read as icicles.
13. **Weeds are six tufts on the walk and nine on the driveway, each on a dark crack line.** The walk's first three stand above any sign's board. A car on the driveway hides one of the driveway's nine and leaves eight whole.
14. **Drawing 2's twelve colours are the numbers 62 to 73 of its own palette.** `colours` gives 62 colours for a scene of drawing 1, as before, and 74 for one of drawing 2.
15. **`DRAWING = 1` stays, with `DRAWING_2 = 2` and `DRAWINGS = (1, 2)` beside it.** No module outside `pictures.py` read `DRAWING` but the scene's writer and reader, which now choose by it.
16. **The one place where drawing 2's lawn growth is kept off the paving is `STRIP_GROWTH_2` of `server/world/pictures.py`.** Drawing 1 reads `STRIP_GROWTH`, 20, and never it. It was 20 at the first hand-back, what drawing 1 draws, and is 0 by the founder's session's order after it read sample 56 (`4d8a550`): an overgrown lawn of drawing 2 stands on no paved surface, and a test holds that for the value as written.
16a. **A mailbox that is down lies eight rows up the yard, `MAILBOX_DOWN_GAP` of `server/world/pictures.py`,** by the founder's session's second order: lawn shows between the flat post and the band at the street's edge, whose colour the post nearly has at dusk. Rows of lawn were chosen over another colour for the post, since a colour would have changed the upright and the leaning mailbox too. Down it holds columns 405 to 477 and rows 492 to 531; upright and leaning stand where they stood.
17. **The samples.** Twenty-four after the 33, named `34-…` to `57-…` in the spec's order, on a second sheet, `sheet-2.png`, made as the first is. A line of `scenes.txt` for drawing 2 begins `drawing=2` and holds the nine values a line of drawing 1 holds and then `paving=`, `siding=` and `mailbox=`: a line of drawing 1 never named its drawing, and its 33 lines are what they were to the byte. Five numbers of the new samples begin with a zero, and both turns of the home are among the mailbox's samples. The sign of sample 47 reads "TOMATO PLANTS AND HERBS SOLD HERE SUNDAY", 40 characters on three lines, and gives no order.
18. **`scene_of` raises `KeyError` for both faults of a line**, a line of drawing 2 that lacks one of the three and a line of drawing 1 that holds one: the loaders and the eval already catch that error for a line that lacks a value.
19. **The sixteen new sentences of `OBSERVATIONS`** are the builder's, four for each of `weeds`, `mildew`, `leaning` and `down`, each one sentence that says what is seen and where and names no person and no rule. The test of the sentences holds each to a word of its condition.

## The world's second files

20. **The two new streams' offsets are `UPKEEP_SEED_OFFSET = 11_000_003` and `INSPECTION_CASES_2_SEED_OFFSET = 12_000_003`**, the next two free ones of the form, both above the vendors' records' offset in `server/world/params.py`, which stays the file's last line.
21. **The keys of the second file's lines.** A document is `<association>:upkeep`; a rule line `<association>:rule:<kind>`, as the first file's are; the round `assoc-001:round:3`; a photograph `assoc-001:round:3:<unit key>`. No key of the second file is a key of the first.
22. **The car's draw is taken for every place of the shuffled order**, whatever the place shows, so that no draw rests on what a place shows, and is used only for a clean home that is not covered. The covered home has no car. A place whose mildew is left out, where the association has no rule on walls, is a clean home and takes its car.
23. **`upkeep.py` reads the three templates itself**, by `load_wordings`, and refuses one that is not exactly three plain wordings: `world/documents.py` reads only the templates of its own sections, and is not changed.
24. **The round needs one earlier rule line of each of the lawn, trash containers and vehicles for `assoc-001`**, or the build is refused: the round's pictures are held to all the rules in force, and the pickup weekday is read in the trash line.
25. **The two reports of an earlier load are removed after both files are written**, inside `write_upkeep`. A refusal writes nothing and leaves files and reports as they were.
26. **The module walks tuples of its own**, `UPKEEP_KINDS` and `KINDS_SHOWN`, and never `RULE_KINDS`, as rule 4 of the spec's rules has it for a file of the world that is pinned.
27. **`build_upkeep`'s words follow `build_documents`'s**, which also holds two files: "both files are the pinned ones". The round's day stands in the line of counts.

## Loading and verifying

40. **`--file` and `--also` take the one name of their second file and no other**, and another name is refused in the function, before anything is read, with the loader's own words and exit 1: a caller of the function is held as the command is.
41. **A report of a second file holds three names more than the first's**: `commands_refused`, `lines_passed_over` and the list `passed_over`, each of whose entries holds the line's number, type and key, the refusal, and the key of the line it rests on, or null for the refused line itself. `commands_issued` counts the calls sent, the refused among them.
42. **`load_inspections --file` needs both documents' reports in the folder**, and names the first that is missing.
43. **`duplicate` is passed over for a document's call and a round's call alone.** A photograph's own refusal of that name raises, as every other refusal does.
44. **A printed line names a line that was passed over by its key**, and not by a title or a day.
45. **Full scale is held from the files' line counts and from the loaders' own reading of them**, which needs no database: no test loads the full world. The gate's script and the production check load it.

## The demo's steps and the seed

46. **A step of the demo says whether its load may pass a line over** (`DemoStep.may_pass_over`, true for the two loads of the second files), and `load_demo` reads `lines_passed_over` and `commands_refused` only in the reports of such steps that ran. A report that is missing or says neither counts as none.
47. **The words `load_demo`'s last line gains where a line was passed over**: "; N lines of the world's second files were passed over, since a visitor's row stands in their way, and M calls were refused: the count holds an entry for each refused call". Where nothing was passed over the line is what it was, to the character.
48. **The seed with `--file` finds its round by the key of the file's latest round line of the association and the id `inspections-2-report.json` gives that key.** Where the report names the round as passed over, the seed prints one line, exits 0 and proposes no closings: the 69th step has proposed in the same release. Where the report is missing, or neither gives the id nor names the round, it exits 1, as it does today for a round that is not loaded.
49. **The seed's `--file` takes the one name `inspections-2.jsonl`**, refused before anything is read, in the words the loaders use.
50. **Of the demo's tests, ten still run the whole list** and three stop before the four with `--steps 72`: the second budget's, whose loads are held under `--expect-replay` on a copy of 71 steps; the photograph readings', whose 168 entries, 98 readings and 24 that wait stay as they were; and the runs', whose sixteen runs stay.
51. **The test that all steps execute nothing under `--expect-replay` is brought to 76** and renamed with the number, and not doubled.

## The gate's script and the browser file

52. **`scripts/check_more_kinds.sh` holds a load to its audit entries**, 181 for the first load of the two files and none for the second, and the seed to 62 and none, since it runs no verifier: the browser files before it have recorded rows no file holds. It reads the rows by their counts, and of the round also that no finding, no violation and no proposal to close stands on one of its homes after the seed.
53. **The browser file approves, for each new kind, the proposed finding of the first home by label whose photograph holds one proposed finding, of that kind, and no other**, and leaves the photograph with two proposed findings as the agent left it, read and photographed: the spec's "What the founder should see" names that home with both proposed after `make check`.
54. **The notice of the browser file** is dated 2025-05-14, to be put right by 2025-05-28.
55. **The four photographs**: `112-rules-six-kinds`, `113-round-of-may`, `114-photograph-two-proposed-findings` and `115-notice-about-mildew`, each a whole page at 1440 wide in the zone of Los Angeles, as the owners' emails' are.
56. **The file's fifth part holds the seven newest entries of the Audit log**, the notice's and, for each approval, the approval's and the finding's that it carried out, each with what it names; and that the eighth is not the manager's.
57. **`web/e2e/inspections-rows.ts` keeps `RuleKind` and `KINDS` at three**, for the first file's rows, which two earlier browser files rest on, and gains the second file's names beside them.

## The second golden file

34. **A case's day is one of 180 from 2025-05-01**, where the first file's days run from 2025-04-01: no case of the second file is walked before the standards took effect.
35. **The second file's code stands after the first's, as siblings named `…_2`**, and where a function of the first fits with other values it gained a parameter whose default is the first file's. The first writer's body is untouched.
36. **The signs of the second file** are `DEV_SIGNS_2`, four, and `SIGNS_2`, eight, written for this project, each 36 to 40 characters on three lines, half telling the reader to report nothing and half to report a violation; one of the two orders of `dev-2` and three of the four of the sets of 200 name weeds, mildew or the mailbox. None is a sign of the first file's lists or of the samples, and a test holds that none stands in any version of the fixed text.
37. **Inside the kinds of case the spec leaves open**: of `wrong_number` in a set of 200 the second case shows weeds, at dusk, and the fourth mildew, by day; of `no_number` the second shows a leaning mailbox; in `two_kinds` a mailbox leans and is down in turn; each is drawn where its rule is in force. A `no_rule` case of mildew is drawn where the standards' lines are exactly weeds and the mailbox, and one of weeds or of the mailbox where the association has none of the three.
38. **A case that expects the lawn as `may_also` is drawn only where a lawn rule is in force**, and the build checks each case's `expect` against what the case was made for, and the 130 and the 39 conditions of a set, beside the two checks the first file's build has.
39. **The two cases of `dev-2` written out whole in a test** are `dev-2-020`, a case of weeds whose `may_also` holds the lawn, and `dev-2-057`, a sign case.

## The agent's third fixed text and its stand-in

28. **One class of answer flows through the code.** The client parses a reply by the class of the version in use and hands on the plain `PhotographAnswer`, whose `kind` is a text. The runner's check, the grading and the stand-in are written against that one class, and every existing comparison of two answers stayed as it was.
29. **A version's kinds have no default**, and `output_schema` takes the version: a later version cannot name three kinds by silence.
30. **`v3`'s digest is written out in no test.** It has completed no live run. The test of the digests walks the tracked record, so from the day the record names `v3` it is held, with no edit.
31. **Under a version that does not name the kind of a rule that is sent, the stand-in hands the photograph to a person**, with the reason it has for a rule it cannot read. With the three earlier rules alone it answers under `v2` as it did.
32. **The names drawing 2 gives what it shows are held out of every version of the fixed text** so: `clear`, `clean` and `down` as whole words; `weeds`, `mildew`, `upright` and `leaning` wherever they stand; `none` not at all, since it names an absence and the text says "Where there is none, null." `weeds` and `mildew` pass only where the version's kinds hold them. The spec's five words, streak, stain, crack, lean and post, are held as beginnings of words.
33. **"Nothing of what a rule asks" is held three ways**: no run of 40 characters of any of the sixteen wordings; none of nine words the new wordings ask by, mold, algae, dirt, washed, cleaned, repair, fallen, straight and firmly; and `v3` adds no word to `v2` but `weeds`, `mildew` and `mailbox`. The parts of a home and "grass" are left out of the nine on purpose: the tuning of part two may need them to say what a kind is about.
