# 0087: the builder's choices in part 1b of the homeowner assistant

Date: 2026-12-21
Decided by: the builder of part 1b of `docs/specs/m4-3-homeowner-assistant.md`, for what the spec left open, but for 1 and 2, which the founder decided. Each other choice can be changed by the founder's session.

1. **The changes in shared folders** are those the founder approved for this part: the assistant app's second migration, `ask_for_a_person` and `log_assistant_reading` in `CONTROL_COMMANDS` with the tests that write the list out, and the agent's name among the reserved names with the accounts app's sixth migration. `server/tenancy/tests/test_fence.py` was asked for apart and approved: it gains three tables and eight references. No rule in any is loosened.
2. **Two wordings of `test` were replaced before the golden file was pinned**, on the founder's word: the question on the pipes under a sink and the one on the shortest lease. The file was pinned after that, and no run had been made on it.
3. **A staff member who bears the agent's name loses it.** The migration takes the name away before it makes the check, and says whose it was. The person signs in as before, is shown by their email address and can set another name.
4. **The agent is named "Homeowner assistant"** and stands first in a worker's pass, since an owner waits for it.
5. **A drafted answer waits on Work as its proposal**, which leads to its question, and the question itself is then not listed a second time.
6. **On the Agents card an answer a person posted with the figures of now, or replied past, is counted under "Rejected"**, since its proposal ends rejected. The card says so under its counts.
7. **`holdout-a` opens once `test` was run to its end, passed or failed.** The spec asks for a pass on both before a second association may be set to Auto. The switch's test of part three must therefore hold that both passes are of one model and one fixed text.
8. **The demo's owner is one who owns one home alone**, the first such home of `assoc-001`. Their login's password is random and is kept and printed nowhere: a visitor who wants to be that owner is invited again by the staff.
9. **The gate's browser file asks as an owner of `assoc-002`**, so that the six questions the script left are changed by nothing.
10. **The new photographs are `124` and `125`**: `122` and `123` were the vendors' invoices' already.

A limit found while building: staff and agents share one space of idempotency keys in a company, as the spec says. A staff member who sent a call under the key `assistant-reading:<question id>` would have that question asked of the model again on every pass, each under the run's own limit.
