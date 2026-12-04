# 0080: the builder's choices in S3, a violation followed from its notice to its closing

Date: 2026-12-03
Decided by: the builder of `docs/specs/s3-a-violation-followed.md`, for every choice the spec left open. Each is the builder's and can be changed by the founder's session. None changes what is proposed and when, what Temporal is handed, what a worker starts and ends, or a file outside the spec's list: where a choice would have, it is a stop in the progress file and not an item here.

The list is kept as the build goes. Items are added at the end and never renumbered.

## The look and the proposing

1. **The text of an id is an id as the database writes one.** `id_of` of `server/agents/follow.py` takes a text of thirty-two small hexadecimal digits in five groups, which is what `str()` of an id gives, and nothing else: a value that is no text, an id in capitals, without its hyphens, in braces or after `urn:uuid:` is `not_found` for the look and `?` in the worker's output. Python's own reading of an id takes all of those; the strictest form is the one the follower hands a course, and it keeps anything else a person types into Temporal's UI out of the worker's lines.
2. **A look and a proposing each return a small value and not a bare text**: `Look(code, cure_by)`, whose day is there with `before_day` alone, and `Proposing(code, line)`. The spec says "one code … and with `before_day` the day to put right by" and "a code and one line for the worker to print".
3. **The line of `stopped` is `notice not proposed: <code>`**, with the code of `why_no_notice`, and for an outcome of `execute` that is neither `proposed` nor `executed` the outcome and, where it says more, its error's code in brackets, as the Inspection agent's runner writes how a call ended: `notice not proposed: rejected_invalid (key_reuse_mismatch)`. The spec says that the line names the code and gives no words.
4. **The greatest id among a violation's findings is asked of the database**, by its own order of ids, and not worked out in Python.
5. **The proposing reads the violation's home first and by itself**, one column of one row, then takes the home's lock, and reads the violation only then. The spec says "reads the violation's home … takes the home's lock … before anything else of the violation is read".
6. **A call that ends `executed` raises `NoticeCarriedOut`**, an exception of the module's own, and not the runners' `RunStopped`: nothing here is a run, and the activity turns whatever is raised into `lost`.
7. **`seconds_to_wait` holds `look_every` to the range as well**, 1 to `LONGEST_WAIT`, though the command hands it a number from 1 to 86,400: the function's own sentence is "a whole number of seconds from 1 to `LONGEST_WAIT`", whoever calls it. And where the notice's day is seven days off or more, it gives `LONGEST_WAIT` without working the look moment out, so that a day at the calendar's end cannot overflow.
8. **`follow.py` names every code of the piece**, the activities' `lost` and `not_now` among them, so that the workflow's file and the module that speaks to Temporal each hold their codes to one place.

## The workflow

9. **The look's result is read by one function, `looked`, and the two numbers by `timeout_of` and `lost_wait_of`**, as S2's pass reads its timeout by `timeout_of`. A whole number is an `int` that is no truth value: `1.0` is no whole number here, and `True` is none.
10. **A look that is lost has one second beside it, which nothing waits**, in the activity's result and in `looked`: the workflow waits the wait after a lost look whatever stands there.
11. **The proposing is one method of the workflow, `_proposes`, whose result is thrown away where it is called.** ruff refuses a `try` whose handler is `pass`, and no check is silenced; a method that returns the code, or `lost` for an `ActivityError`, says what the spec says, "the result decides nothing", in the one line that calls it.

## The activities and the follower

12. **Both activities close the old connections before they reach the database**, the proposing as the look. The spec says so of the look and says of the proposing that it "takes `work.utc_now()` the same way".
13. **What a look or a proposing printed is printed inside the block that keeps what was raised.** A worker's output that fails then ends the activity `lost`, with nothing raised into the history.
14. **The activities hold what their function returned to its type as well as to its code**: a look that is no `Look`, a code that is none of the ten, seconds that are no whole number in range, a proposing that is no `Proposing`, a code that is none of the proposing's, or a line that is no text is `lost`, and nothing of it is printed.
15. **`work: violations: following <n>` is said once a round has started its courses**, and not when the violations were read: the line then says that so many courses run, and a round that fails at Temporal says its failure and not a number.
16. **Where the courses' SDK worker ends by itself, the rounds of starting end with it.** A course started then would wait on a queue no worker of this process asks; the next worker of the company starts what is missing at its first round.
17. **A failed round is said through a block that keeps an `Exception` alone**, `Kept` of `server/agents/follow_temporal.py`, so that the cancel that ends the rounds passes. `Carrier` uses the same block around the follower's beginning. With `whatever` it keeps everything, for the activities, as S2's `_Lost` does.
18. **The follower's beginning is refused a second time** (`RuntimeError`), and its end is nothing where it never began or has ended.
19. **`end` is called directly after the passes' SDK worker has been shut down**, at both places, before the schedule is read: no look is then made after the sign either, as no step is.

## The command

20. **`asked_for` asks the options for `look_every` by `get`.** S2's tests build the options as they were before the argument, with no such name, and are not changed.
21. **`--look-every` is refused with `--once` whatever it holds**, before it is read as a number, as `--interval` is.

## The tests

22. **A support module beside the tests**, `server/agents/tests/follow_support.py`: the scripted functions, a follower of a test, and what a test reads of a course's history. It imports Temporal, so the tests that need no Temporal do not import it. It takes `play` from `test_work_temporal.py`, so that the followers and the workers of one test are ended by one rule.
23. **The follower alone is begun in most tests with a server**, and a `Carrier` with a follower where the criterion is about the worker: the stop, `--once`, a company with nothing to follow, a beginning that fails and a courses' worker that ends by itself.
24. **The recorded histories were written by a scratch script**, `var/s3/show/record_course.py`, from a run on a test's server with scripted functions; the company's id, the violation's id and the worker's identity in them are made up, as in S2's.
25. **The second recorded history holds a look between the proposing and the closing**: `seen_again`, the proposing, `notice_waits`, `closed`. The spec asks for "a look gives `seen_again`, a notice is proposed, and a later look gives `closed`"; the look that reads that the notice waits is what a course does next, and the replay then holds it too.
26. **A changed copy of the workflow beside the tests**, `server/agents/tests/violation_course_changed.py`, as S2 has `work_pass_changed.py`: the course with the proposing added and no patch asked, which the first history refuses. The same change is also made to the real file, in a copy, as a deliberate break.
27. **A test's reading gives a violation no longer once a scripted look has ended its course.** The product's tables give no violation that is closed, so a round after a course's end starts no second course of it; a scripted reading that went on giving it started one, and a test that then read "the course's history" could read the new run's.
28. **The activities are also tested as the plain functions they are**, with no server: the day and the seconds of a look, the hours of a proposing, and what is printed once. A wait to 15:00 UTC cannot be waited for on a server.

## What a person sees

29. **A waiting proposal whose stored payload holds no two days is left out of `notice_proposals`**, so that the pane still answers. The action layer stores a payload only once the command's own schema has taken it, so no such row can come to be through it; the reading reads a payload as what an agent sent all the same, as the closings' reading does.
30. **The draft's photograph is read by its id**, and not looked for among the sightings the reading read before: a finding recorded between the two readings would be the draft's and not theirs.
31. **`refusal` is typed as a text or null**, as the code of the draft's own endpoint is, and holds a code of `why_no_notice` or `draft_changed`.
32. **The refusal's words and "This proposal can no longer be carried out. Reject it." are plain paragraphs of the block**, with no class of an error and no alert: nothing was pressed and no call was refused. They are the words `refusals.ts` has for the code and `NO_LONGER`.
33. **`Decide` is given a key that changes when the reading comes to hold a refusal, or no longer holds one.** `Decide.tsx` is not changed, and after an approval the command refused it shows `NO_LONGER` itself; once the pane is read again and the reading holds the refusal, the buttons begin anew and the sentence stands once.
34. **The block's two rules of the style sheet stand between the marks of the inspections' own rules**, begin with `.inspections-page`, and name one new class, `inspection-proposed-notice`: one column no wider than the pane, and the rule at the letter's side that the form's draft has. Every other class of the block is the proposed closing's.
35. **The type of a proposed notice has a name in `web/src/pages/inspections/reading.ts`**, `ProposedNotice`, two lines beside `ProposedClosing`, where the page's other types of the generated schema are named. That file is not in the spec's table: it is the first of the deviations in the progress file, and the founder's session let the two lines stand.

## The gate

36. **The gate's script reads the database once before the worker runs and holds everything after to that reading**: the company, the violations to follow, those a look gives `seen_again` on the day of UTC of that call, the open violation of the home `0032` of the kind `vehicles`, found by the home's id in the world's `id-map.json`, and the violations of the proposals of a notice that wait. The spec gives the script's steps and not how each is read.
37. **Nothing in the script rests on the order of a list.** That the violation of `0032` is `seen_again` is asked as whether its id is among those lines; each violation's two lines of the worker's log are looked for by its own id; and the proposals that wait are compared as two sorted lists, those of before with one more for each violation that was seen again. On the world as the gate has left it three violations are `seen_again`, and the script would pass with one or with five.
38. **The script waits for a later line `notice_waits` for each violation it proposed for**, and not for the line of the proposal alone: the next look, five seconds later, then shows that the course goes on and proposes nothing twice, and the count of the lines of a proposed notice is held at one for each.
39. **The worker's last line is taken with any number of passes**, `work: stopped after <n> passes`, where `scripts/check_work.sh` waits for a completed pass. This script waits for the courses and the proposals, which are there within seconds, and a worker stopped before the schedule's first time has carried out no pass.
40. **The gate ends each course by its id, with Temporal's own CLI in the server's container, and with one reason**, `check_violation_follow: the gate's end`, once the worker has been stopped and before the server is. The spec has the gate end with no course running; a worker ends none, so the script does. They are ended one by one and not by a query, so that nothing but a course of a violation this script read is ended.
41. **A check that fails once it has started the two services stops them itself**: it shows the worker's log, ends the courses it knows of where the server still answers, and runs the three lines of `make work-stop`, each tried whatever became of the one before, as `scripts/check_work.sh` does for its own.
42. **The helper names the row from the world's file and fails where it is another than the spec's.** `followedViolation` of `web/e2e/inspections-rows.ts` finds the one violation the file records again in its second round and gives no second notice, and throws unless it is the one of the home `0032` of the kind `vehicles`, open, with one notice whose day had passed when the second round was walked, on a home no earlier browser file changes.
43. **The browser file finds the row of the list by the home's label and the kind together, holds that there is one such row, and reads everything after inside the pane whose heading names that home.** Several violations hold a proposed notice when it runs. `web/src/violationFiles.test.ts` holds those lines as code, and holds that the file's code takes no first, last or nth of what it finds.
44. **The browser file holds the whole letter, paragraph by paragraph**, written out from the world's files as the kinds' browser file writes its notice, and not the two observations alone: the notice's number, the two days in words and both observations are then held in their places.
45. **The proposal's first day is the day of UTC of the browser file's own clock when the sentence is read, or the day before**, as the spec has it; the file takes the one of the two whose sentence the page shows, and holds the letter and the notice after the approval to that day and the day fourteen days after it.

## The build

46. **The commits end with the brief's line**, `Co-Authored-By: Claude <noreply@anthropic.com>`, as every commit of the history does. The harness named a trailer with a model's name while the build ran; the brief's line was kept, as the builds before this one kept it, and no configuration of git was changed.
47. **Three parts were built by agents the builder started**, each under the brief's rules, with its own copy of the test database and no right to commit: the tests of the look and the proposing; the reading, the pane and Work; and the browser file with the tests of the screens. The builder read each part's work, ran its tests again, made a sample of its breaks again, and made every commit.

## The round of repairs of 2026-12-03

The founder's session ordered what is repaired; these are the builder's choices of how.

48. **The lines of a follower that cannot begin.** The worker prints `work: violations: the courses' worker could not be started: <class>: <text>`, then its last line, and ends with `work: violations: the courses' worker could not be started: stopping`. The line it ends with holds no text of an error, as S2's lines hold none: Django prints it as the command's error. Where the courses' SDK worker's `run()` raised, a line of its own, `work: violations: the courses' worker raised: <class>: <text>`, stands directly before the line that no violation is followed, which is unchanged, so that whoever looks for that line finds it as it was.
49. **The old connections are closed again as an activity returns, whatever it did**, also where the hour kept the proposing from being called: one rule for the thread, and a closing where nothing is open is nothing. **A closing that raises then is said and changes nothing**: the look was made and its code is right, so the activity returns it, and the worker prints `work: violation <id>: its session was not closed: <class>: <text>`. The first closing, before the function, is as it was: where it raises, the look is lost.
50. **The test's home is `K711`, and the test holds its needles to their kind.** A label with a letter no time and no id holds cannot stand in one by chance. So that a later needle of digits alone is refused at once and not three runs in a hundred, the test asserts of each word and of each text of the home that it holds such a letter, and of each date its form.
51. **A history is searched as `texts_of` gives it, in the scripted tests as well**: each name, each value, and a payload as what its bytes decode to. The two scripted tests searched the history's own JSON before, in which a payload stands in base64, where letters of every kind are drawn from an id; the reason beside the needles then holds for everything that is searched. `texts_of` also gives every value that is no text, which the file's own function left out.
52. **That a worker makes one look at a time is held by what builds its SDK worker is handed**: one activity at a time, and a pool of one thread, read by the pool's own count of its threads. A test that held two looks apart by waiting would rest on a second of time; the test of a stop already holds a look in hand and counts the looks made meanwhile.
53. **The stand-ins for an SDK worker are the tests' own**, three small classes: one whose `run()` ends when it is shut down and that counts its shutdowns, one whose `run()` raises when the test says, and one that raises at every shutdown, which is the fault of the worker's own code that B6 asks for.
54. **The round's commits are by file**, since its items share three files and no part of a file can be staged alone here.
