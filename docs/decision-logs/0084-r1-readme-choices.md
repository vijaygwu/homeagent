# 0084: the builder's choices in the README and its diagrams

Date: 2026-12-21
Decided by: the builder of `docs/plans/2026-12-21-readme-with-architecture-diagrams.md`, for every choice the plan left open. Each is the builder's and can be changed by the founder's session. None changes the server, the screens, a table, a command or a founder-owned folder.

The list is kept as the build goes. Items are added at the end and never renumbered.

1. **The diagrams are hand-written SVG, with no drawing tool and no new dependency.** Each source in `docs/images/src/` names its colours as `{{tokens}}`, and `docs/images/build.py` writes a light and a dark file from it. The script needs only the host's `python3` and its standard library. It is the one thing in the tree that runs on the host and not in a container; it is a documentation tool and no part of `make check`.
2. **The built files are committed**, since GitHub shows a README's images from the tree. `build.py --check` fails if a built file is not what its source gives.
3. **Light and dark are both shown**, by `<picture>` with `prefers-color-scheme`. The founder approved the light look on 2026-12-21 and said nothing of the dark one, which follows the plan's default.
4. **The look is written down in `docs/images/STYLE.md`**: one canvas, one palette, one shape for each kind of thing (a person, code, an agent, stored data). Every pair of text and ground was measured at 4.5 to 1 or better in both themes.
5. **No diagram holds a script, a `foreignObject` or an outside font**, so that GitHub shows it as it is drawn.
6. **The README says "home" where the code says `Unit`**, and its glossary gives the code's name beside each word.
7. **Detail is folded into `<details>` blocks**, so that the page reads in a few minutes with the blocks shut. With them open it is about 7,600 words, more than the plan's 5,000 to 6,000. Nothing was cut to reach the number.
8. **Known limitations are in the README**, the plan's default. They are the open findings of the review of 2026-12-21, each said in one line with no way to use it.
9. **Counts the README states are held by `docs/check_readme.sh`**, which reads only. It counts `def test_` at the start of a line, so the four that stand inside strings of test files are not counted.
10. **No real association, person or product is named**, and decision log 0010 is not cited for that reason.
11. **No screenshots**, the plan's default.
12. **`CLAUDE.md` is not changed.** Upkeep is by `docs/check_readme.sh` and the README's line "Last checked against commit".
13. **Diagram 07 does not draw the match step and diagram 09 does not draw the halt**; the text under each says them. The alt texts say what is drawn.
14. **The README was cut to the plan's length after a scoring, on the founder's word**, which takes the place of item 7's "nothing was cut". Counted as a reader reads it, with the pictures, code blocks, link targets, tags and table rules left out, it went from 6,379 words to 5,697; by `wc -w` from 7,767 to 7,073. What went is what another section already said: the list "What works today" (the repository map holds it), the portals' detail (the sessions table holds it), the table of the spend ledger's lines (folded into its rules), the paragraph on where LangGraph is installed (the stack table and the hosted section hold it), and shorter wording in the blocks on idempotency, the audit log, autonomy, identity and memory, Temporal and evals. No diagram, no stated count and no link to a file was taken out.
15. **Diagram 04 shows steps 1 to 10 and both endings of the handler.** Its subtitle said "nine steps" where the README's table has eleven, and its step 9 showed only `failed`. Now the handler's refusal, `rejected_invalid`, stands beside `failed`, and the audit entry carries the number 10. Step 11, keeping or freeing the key, is left to the table: it ends no call. The handler's rarer `denied_permission` is in the table and not drawn.
