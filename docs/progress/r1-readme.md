# R1: a README with architecture diagrams, progress

Plan: `docs/plans/2026-12-21-readme-with-architecture-diagrams.md` (branch `readme-plan`). Branch: `readme`, in its own worktree, `homeagent-readme`, with its own Compose project, `homeagent-readme`. The builder's choices are in `docs/decision-logs/0084-r1-readme-choices.md`. Nothing in `server/`, `web/`, `db/` or `scripts/` was changed, and nothing called a model: the worktree's `.env` holds no model key.

## What was made

- `README.md`, 19 sections, about 5,700 words as a reader reads it (pictures, code blocks, link targets, tags and table rules left out), 7,100 by `wc -w`.
- Twelve diagrams, each a source in `docs/images/src/` and a light and a dark file built from it by `docs/images/build.py`, to the style of `docs/images/STYLE.md`.
- `docs/check_readme.sh`, which reads only: every link and image resolves, every heading link names a heading, every diagram is built from its source as it stands, and the counts the README states are the tree's.

## Scoring and repairs

The draft was scored on 2026-12-21 against the plan's reader, goals and checks: 89 of 100. Four things were asked for, and done:

1. **Length.** Cut from 6,379 reading words to 5,697, by taking out what another section already said (decision log 0084, item 14).
2. **Diagram 04.** Its subtitle said nine steps where the table has eleven, and its step 9 showed only `failed`. It now shows steps 1 to 10 and both endings of the handler (item 15). Looked at in both themes.
3. **This file.**
4. **The plan's two checks that were still open**, below.

A second scoring, before the commands were run, gave 95.

## The fact check

A fresh agent, given the README and no conclusion, held each factual sentence to the file it came from: about 230 claims. Four were wrong and were put right:

| Claim | What is so | Where |
|---|---|---|
| `same_company_fk()` adds a key "instead" of the plain one | It adds a second key beside the plain one | `server/tenancy/rls.py:55` |
| The Inspection agent proposes "a finding for each photograph" | A finding for each condition a photograph shows; one it cannot read goes to a person | `server/agents/inspection.py` |
| A violation's course ends when the violation is closed | It ends on closed, not found or no notice | `server/agents/violation_course.py:81` |
| A look happens once a day | And an hour after a look that was lost | `server/agents/violation_course.py:73` |

The third was in diagram 10 too, whose note was changed and looked at in both themes. The sentences rewritten while cutting were then read again against the originals, and the three that said something new were held to the code: what the lender, inspection and owner-reply agents propose is propose-only, there are six `eval_*` commands, and decision log 0078 records the founder's choice of the Owner reply agent for LangGraph.

## The commands of "Getting started", as written

Run on the laptop stack of this worktree on 2026-12-21, with the images already built. Logs were kept outside the tree.

| Command | Exit | Time | Result |
|---|---|---|---|
| `make up` | 0 | 8 s | db, server and web healthy |
| `make world SEED=1 SCALE=full` | 0 | 6 s | 50 associations, 4,878 homes, 122 vendors |
| `make load-world SEED=1 SCALE=full` | **2** | 5 s | Refused: the database already held the world, and `make world` had deleted `id-map.json` |
| `make reset`, `make up`, `make load-world` | 0 | 4 s, 18 s, 42 s | 22,294 commands executed |
| The addresses | | | Screens 200; the API 404 at `/` and `/api/`, its endpoints under `/api/`; Postgres open; Temporal's UI 200 while `make work` ran |
| Sign-in as `admin@example.com` | | | 200, role `admin`, on :8000 and through :5173 |
| `make test` | 0 | 23 min | 5,331 server tests collected and passed, 1,580 screen tests in 106 files |
| `make work` | 0 | 7 s | A pass every 15 seconds, the Owner reply agent skipped, every agent with nothing to do |
| `make work-stop` | 0 | 2 s | Both containers removed |
| `make types` | 0 | 6 s | No tracked file changed |
| `make check` | 0 | 39 min | Every stage passed; no tracked file changed |
| `make check-prod` | 0 | 4 min | Passed in its own project, which it removed |

Not run: `make check-years`, which is long, and every `make eval-*` and `tune-*` target, which spend money.

What the README gained from the run: the refusal of a second load and how to start again, where the API's endpoints are, what `make work` shows, that `make test` leaves the development database alone, and the measured times.

The stack was left as it was found: db, server and web up, with a fresh load of seed 1 at full scale, and no worker or Temporal server running.

Merged into `main` on 2026-12-21 at the founder's request (`3dcefa5`), directly and without a pull request.

## Still open

- The README is rendered through GitHub's markdown API and looked at in both themes, as the plan asks, once it is pushed.

## Split in three on 2026-12-22

The README had grown into a manual. It is now a short page for a reader who knows the industry, with three pictures of the screens. The engineering half is `docs/architecture.md`, and how the agents were tested is `docs/evals/README.md`. `docs/check_readme.sh` reads the README and the architecture page. The page of the tests is held by no check: whoever adds a measurement changes it by hand, from the agent's own record.
