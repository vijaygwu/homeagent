# 0050: the gate runs side by side, and agent 5 is built in two pieces

Date: 2026-11-28
Decided by: the founder, in the session, in two answers ("1 and 2", then "2"); and the founder's session, where the founder left the choice to it.

## Decision

| Question | Founder's choice | The session had recommended |
|---|---|---|
| What else is done while the lender agent's second piece and the round of repairs are built | A piece that runs the server's tests side by side, and the spec of the plan's agent 5, the month-end close assistant | The same |
| What the close assistant's first version does | A close desk, and bank lines the rules cannot place: one page that shows what stops a month from closing, where the agent proposes each step and a manager approves; and a model that reads the bank's text for a line no rule matches and proposes a match or hands the line to a person | The same |

Not chosen: the close desk alone, and a review of the month's bills for a wrong account, which could only flag what no command can yet correct.

Left to the founder's session, and chosen by it:

- **Agent 5 is two pieces.** The close desk first (`docs/specs/m4-5-1-close-desk.md`): a runner that is code and calls no model, a page, and a month of the demo that waits there. Then the bank lines, with a golden file of months in which lines are planted beside the world, never in `world.json` or `events.jsonl`, which every proof rests on.
- **The side-by-side tests are a piece of their own** (`docs/specs/g1-server-tests-side-by-side.md`), which owns `server/conftest.py` while it is built. One after another stays a way to run them, exactly as today.

## Why

- The gate takes about 36 minutes, about 31 of them the server's tests one after another, and every piece waits on it at least three times.
- A month cannot be closed on a screen today: reconciling and closing are management commands, and the pages only read. So the desk is of use by itself, and the model's part needs it.
- The made-up books close by rule with nothing left over. Lines planted on the bank's side are the only work that gives a model a task and an eval a known answer without touching the files the proofs rest on.

## Tradeoffs accepted

- Four pieces are built at once and meet in shared files: the shell's tabs and routes, the photographs, the generated files. Whoever merges later joins them.
- The second piece's score will measure twists that were made up for it.
- A wrong match that still sums passes every check of the books and cannot be undone. The second piece has to hold that with its bar and with a person's decision on every such line.
