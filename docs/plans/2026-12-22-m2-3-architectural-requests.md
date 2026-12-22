# Plan: architectural requests by hand, and the owner's home page

Spec: `docs/specs/m2-3-architectural-requests.md`, approved by the founder on 2026-12-22 with its ten decisions and the shared-folder changes it lists. The founder also said that a small missed change of a test list in a shared folder may be made and is then named in the progress file. Anything that changes how permissions, the separation of companies or the audit log work stops and waits. No model is called. The home page's aim is 9.5, judged from photographs.

## The parts

| Part | Holds | Files of its own | Waits for |
|---|---|---|---|
| A. Server core | The app, tables, migration, status, due, three commands, `submitting.py`, both sides' endpoints, their tests, and the lists of existing tests that name tables, commands and endpoints | `server/architectural/`, `server/actions/`, `settings.py`, `homeagent/api.py`, the tests of tables | Nothing. The schemas first, so that B, C and D have types |
| B. Work, count, log | The thirteenth kind, the seventh figure, what the log names, their tests | `server/work/`, `server/audit/things.py`, tests of work, correspondence, signoffs | A's models and `status.py` |
| C. Owner's page | `/portal/changes` | `web/src/portal/PortalChanges.tsx`, its test, `PortalApp.tsx`, `client.ts`, styles under `.portal-changes` | A's schemas |
| D. Staff's pages | The list, the open request, the form; the place, its count, Work's kind, phrases, states | `web/src/pages/architectural-requests/`, the shared files of `web/src/` the spec lists | A's schemas; B's for the count |
| E. Owner's home page | As the spec's section says | `web/src/portal/PortalHome.tsx`, `home/`, the tests that hold its words, `web/e2e/zz-portal-mock.ts` | C's words for a state |
| F. Browser file and gate | The file, its configuration, the Makefile, the gate's file tests | `web/e2e-architectural-requests/` | A to E |

Then: documents, a review by a reader who did not build it, `make check JOBS=8`, `make check-prod` alone, pull request.

Styles: each part adds a block of its own at the end of the part of `web/src/styles.css` that holds its neighbours, under its own first class. Nobody edits another part's block.

## The answers, as every part reads them

Days are `YYYY-MM-DD`, times ISO 8601 in UTC with six digits, as elsewhere. `Kind` is `paint`, `fence`, `roof`, `solar`, `landscaping`, `addition`, `other`. `Status` is `waiting`, `approved`, `approved_with_conditions`, `denied`, `more_information`, `closed`. `Outcome` is `Status` with `not_decided` for `waiting`. `DecidedBy` is `committee`, `board`.

`GET /api/portal/architectural-requests` gives `PortalArchitecturalPage`: `items`, `next_cursor`. An item, `PortalArchitecturalOut`:

- `id`; `unit` {`id`, `label`, `street`}; `association` {`id`, `name`}; `kind`; `text`; `sent_on`; `state`: `Status`
- `follows_sent_on`: the day of the request it follows, or null; `sent_again_on`: the day of the one that follows it, or null
- `may_send_again`: true for `denied` and `more_information` with nothing after it
- `corrects_shown_on`: the day the replaced record was made, where the one that stands is a correction and is shown as one, or null
- `decision`: null while `waiting`; else {`decided_by` or null, `decided_on` or null, `recorded_on`, `text` or null, `section`: null or {`title`, `section_number`, `heading`, `section_text`, `replaced`}}

`POST` takes `press_id`, `unit_id`, `kind`, `text`, `follows_id` and answers 200 with an item, 404 `{detail}`, 409 `{error}`, 422.

`GET /api/architectural-requests` gives `ArchitecturalPage`: `items`, `next_cursor`. An item, `ArchitecturalOut`:

- `id`; `person` {`id`, `full_name`}; `unit` {`id`, `label`, `street`}; `association` {`id`, `name`}; `kind`; `text_start` (at most 200 characters); `sent_on`; `sent_at`; `status`; `decide_by`: a day or null

`GET /api/architectural-requests/{id}` gives `ArchitecturalDetailOut`, an item with:

- `text`; `owner_still_owns`: true or false
- `follows`: null or {`id`, `sent_on`, `status`}; `followed_by`: the same
- `others`: at most twenty of {`id`, `sent_on`, `kind`, `status`}
- `decide_by_record`: null or {`day`, `by`, `at`}
- `standing_id`: the id of the record that stands, or null, also where it is `not_decided`
- `records`: newest first, each {`id`, `replaces_id`, `outcome`, `decided_by`, `decided_on`, `text`, `section` as the owner's or null, `by`, `at`}
- `may_correct`: something stands and no later request follows
- `company_name`

The commands, by `POST /api/actions/<name>` as every page sends one:

- `record_architectural_decide_by_day` {`request_id`, `day`}
- `decide_architectural_request` {`request_id`, `replaces_id`, `outcome`, `decided_by`, `decided_on`, `document_id`, `section_number`, `text`}, a field that does not go with the outcome null

Work: kind `architectural_request`, target and thing field `architectural_request_id`, waiting figure `architectural_requests`.
