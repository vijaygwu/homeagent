# Plan: a detailed README with architecture diagrams

Date: 2026-12-21, revised the same day after a scoring of the first draft. This plan lives on the branch `readme-plan`; the work is done on the branch `readme`, in its own worktree. Nothing in `server/`, `web/`, `db/` or `scripts/` changes.

## Goal

The repository has no README; `CLAUDE.md` does that job, and it is written for coding agents. This plan produces a detailed `README.md` that lets an engineer new to the project understand what homeagent is, how it is built and how its agents work, with diagrams of the quality of a good engineering blog post.

## Reader

An engineer or technical reviewer who has not seen the code. They know Django and React in general. They do not know fund accounting, Temporal or this project's vocabulary.

## The repository's own rules that apply

Read from `CLAUDE.md` before this revision:

- **Synthetic world only** (design rule 4). No real name, address or account number in the text or in a diagram. Examples use the generated management company.
- **Clean-room rule.** No competitor's text, screen or name. The diagrams' style is this project's own: no logo, font file or artwork of anyone else.
- **How work is split.** One job per agent, stated in one sentence, with one proof of done. Each agent edits only the folders named in its task. The work runs in a worktree outside `/tmp`. A long task keeps a progress file: `docs/progress/r1-readme.md`. A non-obvious choice gets a decision-log entry in the same change: `docs/decision-logs/0084-r1-readme-choices.md`.
- **Shared folders are the founder's.** None is touched.
- **The look rules** govern the screens (`web/`), which hold no image file. They do not cover `docs/`, where the diagrams go. The diagrams still keep the screens' 4.5 to 1 contrast rule.
- `CLAUDE.md` itself is not edited. Whether it gains a line that points to the README is the founder's choice (see Decisions).

## Sources

Everything in the README comes from these, in this order of trust:

1. The code itself (`server/`, `web/`, the Compose files, the `Makefile`).
2. `CLAUDE.md`, `docs/specs/`, `docs/decision-logs/`.
3. The code review and the three explanations of 2026-12-21 (agents, Temporal, LangGraph), which were checked against the code.

Each factual sentence is traced to a file before it is written. Numbers (files, tests, commands, endpoints) are counted by a command at writing time, never copied from a document.

## README outline

One file of about 5,000 to 6,000 words. The first screen is a summary a reader can stop at. Each later section opens with two or three sentences and its diagram; the detail under it sits in a collapsible block, so the page reads short and opens deep.

1. **Title and summary.** What it is, who it is for, and what "agent-first" means here: agents propose, people approve.
2. **Status.** A private, pre-release project with a laptop stack and a hosted demo. What works today. The line "Last checked against commit …".
3. **The idea in one picture.** Diagram 1.
4. **Tour of the product.** The staff screens, the owner portal, the vendor portal; the main workflows (invoices, month close, board reports, lender questionnaires, inspections and violations, owner email).
5. **The things the product knows about.** Company, association, home, owner, vendor, fund, account, period. Diagram 2.
6. **Architecture.** Diagram 3; the stack table with versions; the repository map.
7. **Every write is a command.** The `execute()` pipeline, idempotency keys, the audit log, sign-offs. Diagram 4.
8. **From proposal to decision.** Autonomy levels, spend caps, who may approve what. Diagram 5.
9. **Keeping companies apart.** Row-level security, company-matching foreign keys, the three kinds of session. Diagram 6.
10. **The ledger.** Whole cents, entries that balance in every fund, rows that are never changed, statement then reconcile then close. Diagram 7.
11. **The agents.** The table of six; identity (a database row, not a login); no memory beyond the database; untrusted text and the checks on every answer. Diagram 8.
12. **What a model call costs, and the guard in front of it.** Reserve, settle, fail, halt. Diagram 9.
13. **Work that starts by itself.** Temporal: the schedule, the pass, the violation's course. Diagram 10.
14. **The owner-reply repair loop.** LangGraph's one use. Diagram 11.
15. **Laptop and hosted demo.** What runs where, and what the hosted copy refuses. Diagram 12.
16. **Getting started.** Prerequisites, `.env`, `make up`, `make test`, `make check`, `make work`; what each costs in time and money.
17. **Testing and evals.** The layers of tests, the agents' evals, the tuning harness.
18. **Where to read next.** The plan, the specs, the decision logs, four files to start with.
19. **Known limitations.** The open findings of the 2026-12-21 review, in one short list (see Decisions).

## Diagrams

Twelve diagrams, each answering one question.

| # | File | Question it answers |
|---|---|---|
| 1 | `01-propose-approve` | What is the product's one idea? An agent reads and proposes; a person approves; the books change. |
| 2 | `02-domain-model` | What does the product know about? Company, association, home, owner, vendor, fund, period, and how they hang together. |
| 3 | `03-system-overview` | What are the parts? Browser apps, Django and Ninja, Postgres, the worker, Temporal, the model API. Holds the legend. |
| 4 | `04-command-pipeline` | What happens to a write? The nine steps of `execute()` and the ways a call can end. |
| 5 | `05-proposal-lifecycle` | What becomes of a proposal? Pending, approved, rejected; off, suggest, auto; held over its cap. |
| 6 | `06-company-fence` | Why can one company never see another's rows? Session, `set_company`, row-level security, foreign keys. |
| 7 | `07-ledger-month-close` | How do the books stay right? An entry balanced in each fund, then statement, reconcile, close, in order. |
| 8 | `08-agent-run` | What does one run of an agent do? Pick work, build the prompt, one call, check the answer, propose. |
| 9 | `09-spend-guard` | How is model spend limited? The ledger's lines on a timeline, and the halt. |
| 10 | `10-temporal` | What starts the agents, and what waits for days? Schedule, pass and steps; the look, wait, propose loop. |
| 11 | `11-owner-reply-repair` | Where does LangGraph fit? Draft, check, repair, at most three times. |
| 12 | `12-laptop-vs-hosted` | What runs where? Two columns; the hosted copy has no worker, no model key and no Temporal. |

### Visual standard

The bar is the diagrams of Anthropic's engineering posts: calm, flat, few colours, generous space, one idea each.

- **Format.** Hand-written SVG in `docs/images/`. Text stays text, so it is sharp and can be searched. No screenshot and no generated bitmap.
- **Canvas.** 1600 × 900 for wide diagrams, 1600 × 1100 for tall ones, on a grid of 20 units.
- **Colours,** each with one name, as the screens' look does it:

| Name | Light | Dark | Used for |
|---|---|---|---|
| `ground` | `#FAF9F5` | `#1F1E1D` | The page |
| `surface` | `#FFFFFF` | `#2A2927` | A box |
| `ink` | `#1F1E1D` | `#F0EEE6` | Text and strokes |
| `muted` | `#6B6A65` | `#A8A69E` | Second-rank text, plain arrows |
| `accent` | `#C6613F` | `#E08A66` | The one path the eye should follow |
| `person` | `#3D6B8C` | `#8DB4D0` | A person's step |
| `stored` | `#5F7A4E` | `#A3BD92` | Data at rest |

  These are a start. Each pair of text and ground is measured, and a value moves until it holds 4.5 to 1. The values that stand are written into `docs/images/STYLE.md`.
- **Shapes.** One fixed shape each for a person, an agent, code and stored data, the same in all twelve, with the legend in diagram 3. Rounded rectangles, a thin stroke, no shadow and no gradient.
- **Type.** GitHub shows an SVG as an image, which loads no font from elsewhere. So the text uses the stack `-apple-system, "Segoe UI", Helvetica, Arial, sans-serif`, in two sizes, in sentence case. At most about 40 words on a diagram.
- **Text must fit on every machine.** Fonts of the stack differ in width. Every label is centred in its box and may fill at most 80% of the box's width as drawn. Each diagram is also rendered once with Arial forced, the widest of the stack, and looked at for a label that touches an edge.
- **Arrows.** One style, labelled only where the label says something. Numbered steps where order matters.
- **Light and dark from one source.** Each diagram is one SVG written with the colours' names. A small script, `docs/images/build.py`, writes the light and the dark file from it. So the two cannot drift apart. The README embeds them with `<picture>` and `prefers-color-scheme`.
- **Accessibility.** Alt text that states the diagram's point; nothing told by colour alone.

### Tools

- **Rendering:** headless Chrome, which is on this laptop (`Google Chrome --headless --screenshot --window-size=…`), at the width GitHub shows (about 900 px) and at half that. `rsvg-convert`, Inkscape and ImageMagick are not installed and are not needed.
- **The last look** is at GitHub itself: the branch's README, in the light and the dark theme.

### How each diagram is made

1. Write its one-sentence point and list its boxes and arrows, each traced to code.
2. Draw the SVG to the style.
3. Build both themes, render at two sizes and with Arial forced, and look: no clipped or touching text, readable when small.
4. Show the picture alone to a fresh agent and ask what it says. If the answer is not the one-sentence point, redraw.

## Order of work

1. **Style gate.** `STYLE.md`, `build.py`, the shared shapes, and diagram 3 in both themes. **The founder sees it and approves the look, or says what to change, before anything else is drawn.** A change of style after this point costs twelve redraws; before it, one.
2. **In parallel, by agents,** each with one job and one proof of done:
   - six agents for the other eleven diagrams, two each, from the reference;
   - four agents for the README's text: sections 1–6, 7–10, 11–14, 15–19.
3. **Assemble** the README and read it from end to end for one voice and one vocabulary.
4. **Check** (below), write the decision log and the progress file, open a pull request, and wait for the founder's review. Nothing is merged without it.

## Checks before the pull request

- `docs/check_readme.sh` passes. It checks that every relative link and image path resolves, that every heading link matches a heading, that each diagram has its light and its dark file, both newer than their source, and that the counts the README states (agents, commands, endpoints, diagrams) equal what the code gives. It reads only; it is not wired into `make check`, which is the founder's to change.
- The README is rendered through GitHub's markdown API and looked at in both themes.
- Every command of "Getting started" is run on the laptop stack as written. Docker is installed here (29.10.1). A command that costs model spend is not run; the README says what it costs.
- A fact check by a fresh agent: each factual sentence against the file it came from. What is not proved is cut or softened.
- No secret, no real person's name, no company id and nothing from `.env` in text or picture.
- `git diff --stat main` shows only `README.md`, `docs/images/`, `docs/check_readme.sh`, the progress file and the decision log.

## Keeping it true afterwards

- The README carries "Last checked against commit …", set when the checks pass.
- `docs/check_readme.sh` can be run at any time; a count that moved fails it and names the line.
- `STYLE.md` says how to add or change a diagram, so that a later one matches.
- Each diagram's source lists, in a comment, the files its boxes were traced to. Whoever changes one of those files can find the diagrams it touches by a search.

## Risks

| Risk | What is done about it |
|---|---|
| The diagrams look uneven, drawn by several agents | The style gate; shared shapes and named colours; one reference diagram; one final pass by one hand |
| A label overflows on another machine's font | The 80% rule and the render with Arial forced |
| A fact is wrong or goes stale | Tracing to files; the fresh agent's fact check; the script's counts |
| GitHub strips something from an SVG | No script, no outside font or image, no `foreignObject` in any diagram; the last look is at GitHub itself |
| `make up` or `make test` fails on this laptop for a reason of its own | Reported as it is, with the output. The README's commands are then taken from the `Makefile` and marked as not run here |
| The list of known limitations tells an attacker where to look, should the repository become public | The founder's decision 1; the default keeps it, since the repository is private |
| The README repeats `CLAUDE.md` and the two drift apart | The README explains and links; it does not restate rules. Rules stay in `CLAUDE.md` alone |

## Estimate

About eleven agents, with a twelfth for the fact check and short ones for reading the pictures. Half a day of wall-clock time after the style is approved, most of it in rounds of render and redraw. No model spend from the product's own key: nothing here calls the product's agents.

## Decisions for the founder

Each has a default that the work proceeds on unless told otherwise. The first is asked at the style gate, with the picture.

1. **Known limitations in the README?** Default: yes, a short list, since the repository is private. If it may become public, the list moves to a private document.
2. **Dark variants?** Default: yes; they are built from the same source.
3. **A line in `CLAUDE.md` that points to the README?** Default: no change to `CLAUDE.md`; the founder adds it if wanted.
4. **Photographs of the product?** Default: none in this piece. `var/look/` already holds the look's photographs, taken on the synthetic world; a later piece can choose a few.

## Out of scope

Fixing the review's findings; changing `CLAUDE.md`, the `Makefile` or any code; a public website or blog post; a license.
