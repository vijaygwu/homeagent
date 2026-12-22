# 0085: the builder's choices in part 1a of the homeowner assistant

Date: 2026-12-21
Decided by: the builder of part 1a of `docs/specs/m4-3-homeowner-assistant.md`, for every choice the spec left open. The spec's nine decisions and the three changes in founder-owned folders it names (the app's first migration, `ask_owner_question` in `CONTROL_COMMANDS`, and one entry of `SYSTEM_ACTOR_FILES`) were approved by the founder on 2026-12-21. Each choice below is the builder's and can be changed by the founder's session.

1. **Four more test files in shared folders changed**, each a written-out list of what the product has: `server/tenancy/tests/test_fence.py`, and `test_api.py`, `test_agents.py` and `test_registry.py` of `server/actions/tests/`. No rule in any is loosened. They were not among the three changes named with the spec; the founder approved them on 2026-12-21. The sample payload of `ask_owner_question` stands in `test_agents.py` and not in the shared `world.py`, which was not named.
2. **The system asks, in one module.** `server/assistant/asking.py` alone builds the system actor, for the login of the session. The payload names that login, and the request's body cannot.
3. **A press has an id of the page's own.** The same words about the same home keep the same press after a failure, so a question whose answer was lost is stored once. A refusal frees its key in the action layer, so the same press the next day is asked anew.
4. **An owner is told what a refusal means in the portal's own words**, one sentence for each: ten questions today, a login that was shut, a home that is no longer theirs, and a result that is not known.
5. **A home the owner does not own answers as one that does not exist**, 404, by the command and by the page.
6. **The states' words on the staff's page** are "To answer", amber; "Replied", green; and "Closed", grey. They stand in `web/src/states.ts`.
7. **A question on Work is titled by its home**, "Home" and its label, and never by its text. The Audit log names it by the home and the day.
8. **The side link stands eighth**, directly after **Owner emails**, and carries the fifth count.
9. **Closing a question asks once more in the page**, since it cannot be opened again. A reply asks nothing: it is typed first.
10. **A reply typed while another person finished the question is kept on the page** with a line that it was not saved.
11. **Where the asker no longer owns the home, the staff's page says that they will not see a reply.** The buttons stay, so that the question can still be finished.
12. **The browser file stands in a folder of its own**, `web/e2e-owner-questions/`, and runs after the violations' and before the inbox's: the files before it hold counts that a question would change.
