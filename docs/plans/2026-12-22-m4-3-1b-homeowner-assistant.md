# Plan: part 1b of the homeowner assistant

Spec: `docs/specs/m4-3-homeowner-assistant.md`. The founder approved its shared-folder changes for part 1b on 2026-12-22: the assistant app's second migration, two names in `CONTROL_COMMANDS`, the agent's name in `server/accounts/names.py` with one migration. Any other shared change stops the work and is asked for: `server/tenancy/tests/test_fence.py`, which lists every fenced table, is one, and was not among those approved. No model is called, `ANTHROPIC_API_KEY` stays empty, and `agent_may_execute` of `post_assistant_answer` stays False.

## The parts

| Part | Holds | Waits for |
|---|---|---|
| A. Foundation | Three tables, migration, status, `post_assistant_answer`, `ask_for_a_person`, `log_assistant_reading`, `answer_seen`, the staff-name rule | Nothing |
| B. Model and checks | `quoting.py`, `assistant/suggested.py`, `homeowner_assistant_model.py`, `build_request` and `check_reply` | Nothing |
| C. Golden file | Wordings, generator, the page of `dev` cases for the founder. It is not pinned before the founder has read them | Nothing |
| D. Runner | `answer_questions`, the command, the worker's row, the answer inside the request, settings | A, B |
| E. Readings | The owner's and the staff's endpoints, Work, the Audit log, the Agents page | A |
| F. Screens | The owner's page, the staff's page, the card | E |
| G. Eval | Record, grading, eval, failures. No live run | B, C |
| H. Demo and gate | The 78th step, its script, `check_prod.sh`, the browser file | D, E, F |

After H: documents, `make check`, `make check-prod` alone.

## The interfaces between them

- `server/agents/quoting.py` holds `one_spaced`, `sentence_bounds`, `sentences_of`, `stands_in` and what they rest on, moved unchanged. It imports no model client. `owner_reply_model.py` imports them from it.
- Groups of figures: `balance` is (`owed`, `paid_ahead`), `latest_payment` is (`latest_payment`, `latest_payment_day`), `latest_charge` is (`latest_charge`, `latest_charge_day`), by the names of `correspondence/sheet.py`. The constant is `FIGURE_GROUPS: dict[str, tuple[str, str]]` in `server/assistant/figures.py`.
- A pick as `post_assistant_answer` takes it: `{"kind": "section", "document_id", "section_number", "quotation"}` or `{"kind": "figures", "group", "values": [first, second]}`, the two values as the sheet's texts.
- A stored part: `{"kind": "section", "document_id", "title", "section_number", "heading", "quotation"}` or `{"kind": "figures", "group", "figures": [{"name", "text", "value"}, ...]}`.
- `check_reply(reply, request)` gives `Checked(usable, left_out, codes, invalid)`: usable picks in order, each with the real document's id; `left_out` as (place, rule); the codes.
- The codes are `not_answered`, `report`, `complaint`, `request`, `other`. The rules are `malformed`, `unknown_source`, `false_quotation`, `repeated`.
- `server/assistant/suggested.py` holds the six suggested questions, once, for the page, the stand-in and the seed. It imports no model client.
- The agent's name is `Homeowner assistant`.
