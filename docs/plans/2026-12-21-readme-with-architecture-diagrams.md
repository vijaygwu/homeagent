# Plan: a detailed README with architecture diagrams

Date: 2026-12-21. Branch for the work: `readme`. Nothing in `server/` or `web/` changes.

## Goal

The repository has no README; `CLAUDE.md` does that job, and it is written for coding agents. This plan produces a `README.md` that lets an engineer new to the project understand what homeagent is, how it is built and how its agents work in about 20 minutes, with diagrams of the quality of a good engineering blog post.

## Reader

An engineer or technical reviewer who has not seen the code. They know Django and React in general. They do not know fund accounting, Temporal or this project's vocabulary.

## Sources

Everything in the README comes from the code and from these, in this order of trust:

1. The code itself (`server/`, `web/`, the Compose files, the `Makefile`).
2. `CLAUDE.md`, `docs/specs/`, `docs/decision-logs/`.
3. The code review and the three explanations of 2026-12-21 (agents, Temporal, LangGraph), which were checked against the code.

Each factual sentence is traced to a file before it is written. Numbers (files, tests, commands, endpoints) are counted by a command at writing time, never copied from a document.

## README outline

1. **Title and one-paragraph summary.** What it is, who it is for, what "agent-first" means here: agents propose, people approve.
2. **Status.** A private, pre-release project with a laptop stack and a hosted demo. What works today.
3. **The idea in one picture.** Diagram 1.
4. **Tour of the product.** The staff screens, the owner portal, the vendor portal; the main workflows (invoices, month close, board reports, lender questionnaires, inspections and violations, owner email).
5. **Architecture.** Diagram 2; the stack table with versions; the repository map.
6. **Every write is a command.** The `execute()` pipeline, idempotency keys, audit log, sign-offs. Diagram 3.
7. **Keeping companies apart.** Row-level security, company-matching foreign keys, the three session types. Diagram 4.
8. **The ledger.** Integer cents, entries that balance in every fund, append-only rows, statement → reconcile → close. Diagram 5.
9. **The agents.** The table of six agents; identity (a database row, not a login); autonomy levels and spend caps; no memory beyond the database; untrusted text and output checks. Diagram 6.
10. **What a model call costs, and the guard in front of it.** Reserve, settle, fail, halt. Diagram 7.
11. **Work that starts by itself.** Temporal: the schedule, the pass, the violation course. Diagram 8.
12. **The owner-reply repair loop.** LangGraph's one use. Diagram 9.
13. **Laptop and hosted demo.** What runs where, and what the hosted copy refuses. Diagram 10.
14. **Getting started.** Prerequisites, `.env`, `make up`, `make test`, `make check`, `make work`; what each costs in time and money.
15. **Testing and evals.** The test layers, the agent evals, the tuning harness.
16. **Where to read next.** The plan, the specs, the decision logs, four files to start with.
17. **Known limitations.** The open findings of the 2026-12-21 review, in one short list (see Decisions).

Target length: 2,500 to 3,500 words, most sections under 250. Detail beyond that goes to `docs/architecture/*.md`, linked from the section.

## Diagrams

Ten diagrams, each answering one question.

| # | File | Question it answers |
|---|---|---|
| 1 | `hero-propose-approve` | What is the product's one idea? An agent reads, proposes; a person approves; the ledger changes. |
| 2 | `system-overview` | What are the parts? Browser apps, Django + Ninja, Postgres, worker, Temporal, the model API. |
| 3 | `command-pipeline` | What happens to a write? The nine steps of `execute()` and the six ways a call can end. |
| 4 | `company-fence` | Why can one company never see another's rows? Session, `set_company`, row-level security, foreign keys. |
| 5 | `ledger-month-close` | How do the books stay right? A balanced entry per fund, then statement, reconcile, close in order. |
| 6 | `agent-run` | What does one agent run do? Pick work, build the prompt, one call, check the answer, propose. |
| 7 | `spend-guard` | How is model spend limited? The ledger's lines on a timeline, and the halt. |
| 8 | `temporal-pass-and-course` | What starts the agents, and what waits for days? Schedule, pass and steps; the look, wait, propose loop. |
| 9 | `owner-reply-repair` | Where does LangGraph fit? Draft, check, repair, at most three times. |
| 10 | `laptop-vs-hosted` | What runs where? Two columns; the hosted copy has no worker, no model key, no Temporal. |

### Visual standard

The bar is the diagrams in Anthropic's engineering posts: calm, flat, few colors, generous space, one idea each. The style is this project's own; no logo, font file or artwork of anyone else is used.

- **Format:** hand-written SVG, one file per diagram per theme, in `docs/images/`. Text stays text, so it is sharp and searchable. No screenshots and no generated bitmap art.
- **Canvas:** 1600 × 900 for wide diagrams, 1600 × 1100 for tall ones, drawn on a 20-unit grid.
- **Palette:** a warm off-white ground, near-black ink, one accent (a clay orange) for the path the eye should follow, and two muted supporting tones for "person" and "stored data". A dark variant swaps ground and ink and keeps the accent.
- **Shapes:** rounded rectangles with a thin stroke, no shadows or gradients. People, agents, code and stored data each get one fixed shape, the same in all ten diagrams, with a legend in diagram 2.
- **Type:** the system sans-serif stack, two sizes, sentence case. At most about 40 words on a diagram; a label is a noun or a short verb phrase.
- **Arrows:** one style, labelled only where the label adds something. Numbered steps where order matters.
- **Light and dark:** each diagram is embedded with `<picture>` and `prefers-color-scheme`, so GitHub shows the right one.
- **Accessibility:** alt text on every image that states the diagram's point; contrast of at least 4.5:1 for text; nothing told by color alone.

A short `docs/images/STYLE.md` records these rules and the exact color values, so that later diagrams match.

### How each diagram is made

1. Write its one-sentence point and list its boxes and arrows, each traced to code.
2. Draw the SVG by hand to the style.
3. Render it to PNG at the width GitHub shows (about 900 px) and at half that, in both themes, and look at it: no clipped or overlapping text, readable when small.
4. Fix and repeat until it passes. Then a second person's eye: a fresh agent is shown the PNG alone and asked what it says; if its answer is not the one-sentence point, the diagram is redrawn.

## Order of work

1. **Style first.** `STYLE.md`, a shared SVG snippet of the shapes and colors, and diagram 2 as the reference.
2. **In parallel, by agents:** the other nine diagrams, each from its point and the reference; and the README's text in four groups (sections 1–5, 6–8, 9–12, 13–17).
3. **Assemble** the README and read it end to end for one voice and one vocabulary.
4. **Check** (below), open a pull request, and wait for the founder's review.

## Checks before the pull request

- Every relative link and image path resolves; every heading link matches a heading.
- The README is rendered through GitHub's markdown API and looked at in both themes.
- Every command in "Getting started" is run on the laptop stack as written. A command that costs model spend is not run; the README says what it costs.
- A fact check by a fresh agent: each factual sentence against the file it came from; anything unproved is cut or softened.
- No secret, no real person's name, no company id, and nothing from `.env` appears in text or images.
- `make check` is not affected: the change adds only `README.md`, `docs/images/` and `docs/architecture/`.

## Decisions for the founder

Each has a default that the work proceeds on unless told otherwise.

1. **Known limitations in the README?** Default: yes, a short list linking to tickets, since the repository is private. If it may become public, the list moves to a private document.
2. **Dark-mode variants?** Default: yes. It doubles the image files but not the drawing work.
3. **Depth.** Default: one README of about 3,000 words plus three deeper pages under `docs/architecture/` (commands, agents, ledger).
4. **Screenshots of the product?** Default: none in this piece. They go stale quickly, and the stack must be running with synthetic data to take them. Can follow as a second piece.

## Out of scope

Fixing the review's findings; changing `CLAUDE.md`; a public website or blog post; a license.
