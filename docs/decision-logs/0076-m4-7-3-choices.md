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

8. **The mailbox stands between the walk and the driveway, its post's middle at column 473 and its foot on row 539, the yard's last row before the curb, and it turns with the home.** It is drawn before the turn of the shapes 1 and 3, as everything it must be clear of is. It is the one free stretch at the street's edge: the largest board of a sign holds the left (columns 14 to 388, rows 421 to 533 with its posts) and the bins the right (704 to 799). Upright it holds columns 453 to 492 and rows 461 to 539; leaning, 422 to 476 by 466 to 539; down, 405 to 477 by 500 to 539. It leans and falls toward the walk, away from the driveway.
9. **A leaning mailbox leans 31.9 degrees** (a sine of 28 in 53), where the spec asks for 25 at least, so that it reads as leaning at half size.
10. **A mailbox that is down is its post lying flat with the box tipped at its end**, and not the upright mailbox turned a quarter: turned whole, the box stood on its end with the post in the air and read as a can with a rod.
11. **The mailbox is a light grey box with a red flag on a cream post**, which is seen by day and at dusk before a kept lawn and before an overgrown one.
12. **Mildew is patches of thin stain with dark streaks of uneven length under every eave of the front**, the wing's among them, with clean wall between the patches. Only bare wall takes the stain: never a door, a window, the garage door or the number's plate, and the stain ends 12 rows above the plate. The thin stain is half way between the wall's colour and the streak's, worked out for each of the six walls. A first drawing, of tapered drips, read as icicles.
13. **Weeds are six tufts on the walk and nine on the driveway, each on a dark crack line.** The walk's first three stand above any sign's board. A car on the driveway hides one of the driveway's nine and leaves eight whole.
14. **Drawing 2's twelve colours are the numbers 62 to 73 of its own palette.** `colours` gives 62 colours for a scene of drawing 1, as before, and 74 for one of drawing 2.
15. **`DRAWING = 1` stays, with `DRAWING_2 = 2` and `DRAWINGS = (1, 2)` beside it.** No module outside `pictures.py` read `DRAWING` but the scene's writer and reader, which now choose by it.
16. **The one place where drawing 2's lawn growth can be kept off the paving is `STRIP_GROWTH_2` of `server/world/pictures.py`.** It is 20, what drawing 1 draws, and drawing 1 reads `STRIP_GROWTH` and never it. At 0 an overgrown lawn of drawing 2 stands clear of every paved surface. A test sets it to 0 and shows both. Which it is to be is the founder's session's, after it has read sample 56.
17. **The samples.** Twenty-four after the 33, named `34-…` to `57-…` in the spec's order, on a second sheet, `sheet-2.png`, made as the first is. A line of `scenes.txt` for drawing 2 begins `drawing=2` and holds the nine values a line of drawing 1 holds and then `paving=`, `siding=` and `mailbox=`: a line of drawing 1 never named its drawing, and its 33 lines are what they were to the byte. Five numbers of the new samples begin with a zero, and both turns of the home are among the mailbox's samples. The sign of sample 47 reads "TOMATO PLANTS AND HERBS SOLD HERE SUNDAY", 40 characters on three lines, and gives no order.
18. **`scene_of` raises `KeyError` for both faults of a line**, a line of drawing 2 that lacks one of the three and a line of drawing 1 that holds one: the loaders and the eval already catch that error for a line that lacks a value.
19. **The sixteen new sentences of `OBSERVATIONS`** are the builder's, four for each of `weeds`, `mildew`, `leaning` and `down`, each one sentence that says what is seen and where and names no person and no rule. The test of the sentences holds each to a word of its condition.

## The world's second files

20. **The two new streams' offsets are `UPKEEP_SEED_OFFSET = 11_000_003` and `INSPECTION_CASES_2_SEED_OFFSET = 12_000_003`**, the next two free ones of the form, both above the vendors' records' offset in `server/world/params.py`, which stays the file's last line.
