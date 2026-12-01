# M4 agent 7, piece 1: inspections by hand

Shared conventions: `docs/specs/m0-foundations.md`, `docs/specs/m0-2-actions-audit.md` and `CLAUDE.md`. Branch: `m4-7-1-inspections`. It depends on `main` at `b4eb94a` or later. It is the first of two pieces of the plan's seventh agent ("Violation letter and architectural-request drafts. A person decides."), asked for by the founder on 2026-11-30. The second piece, `docs/specs/m4-7-2-photograph-reading.md`, adds the agent. This piece calls no model and needs no API key.

## For the builder, before anything else

- Where this spec and the code differ on what the code is today, the code wins, and the difference is written in the progress file before anything is built on it.
- The build does not change `CLAUDE.md` or any spec. The text proposed for `CLAUDE.md` below is recorded by the founder's session at the merge.
- The build starts by drawing. The picture samples are made first and handed to the founder's session, which looks at each and shows the founder the sheet. Nothing of the world's file is pinned before the session has said the drawings stand, because a drawing that is on `main` is never redrawn (inspection rule 11).
- A step that needs a change in `server/actions/`, `server/tenancy/`, `db/init/` or a `migrations/` folder beyond what "Files this piece changes" names stops the build, and the founder's session is asked.

| Count | On `main` today | After this piece |
|---|---|---|
| Registered commands | 56 | 63 |
| Names in `COMMAND_PHRASES` | 60 | 67 |
| Command packages | 9 | 10 |
| Rules in `RULES` of `server/audit/things.py` | 58 | 65 |
| Names in `CONTROL_COMMANDS` | 9 | 10 |
| Kinds of work | 7 | 8 |
| Tabs of an association | 8 | 9 |
| Routes held by `web/src/shell/Shell.test.tsx` | 24 | 30 |
| Steps of the demo | 66 | 68 |
| The world's random streams | 8 | 9 |
| Photographs by `zz-look.spec.ts`, and their highest number | 90, `92` | 99, `101` |
| The fixture's commands and audit entries | 57, 59 | 57, 59 |

## Context

A management company walks each community every few weeks and looks at every home from the street. Where a home breaks a rule of the association, a lawn left to grow, trash left out, a trailer kept in a driveway, somebody writes it up, finds the rule, writes a letter to the owner, and comes back later to see whether it was put right. People do all of it today, home by home.

The founder asked on 2026-11-30 how a model that reads pictures could do this work. The answer has two halves. The second half is the agent: it reads each photograph of a round and proposes what it found. It needs a place to stand first, and that is this piece: the association's rules as lines that cite its documents, a round of photographs, a finding on a photograph, the violation a finding opens, the notice that is written from the evidence, and the closing of a violation by a later photograph. In this piece a person does every step. Each step is a command, so that the agent of the second piece can propose the same commands and a person still decides.

It is also the first piece that stores anything but text. A photograph is bytes, and nothing in the product has held bytes before. This piece sets how they are taken in, stored, shown, withdrawn and kept out of the audit log.

Three kinds of rule are in this piece, the three a photograph of a home's front settles best: the lawn, trash containers, and vehicles. Paint and fences are not: a photograph is poor evidence of a colour or a height, and both are best held to an owner's application before the work is done, which is a later piece.

## Current State

Verified 2026-11-30 on `main` at `b4eb94a`, to be re-read on the code before starting:

- The product has no table, command or page for a rule line, an inspection, a photograph, a violation or a notice. The plan (`docs/plans/2026-11-23-agent-first-hoa-platform.md`) lists violations under M2 and this agent as the seventh of M4.
- The world has events of the type `violation_observed`, 13 for each association (`server/world/params.py:255`). Nothing loads them. They stay as they are.
- Every association of the world has documents (`documents.jsonl`, pinned by hash, recorded by `record_document`, never changed). A section's text is one of the two or three wordings of its template (`server/world/documents.py`, `wordings[draw % len(wordings)]`), and the wordings do not forbid the same things:
  - `rules_trash`, first wording, in 29 of the 50 associations: "Household trash goes in closed containers, which are put out no earlier than the evening before pickup and brought in by the end of pickup day. Bulky items are taken away by the resident." It says nothing of what is in view.
  - `rules_trash`, second wording, in 21, `assoc-001` among them: "Trash and recycling are kept in covered bins out of sight from the street except on pickup day. Nothing may be left beside the bins, and large items must be hauled off by the resident they belong to."
  - `rules_parking`, first wording, `assoc-001` among its associations: "Vehicles are parked only in marked spaces, garages and driveways. Boats, trailers and vehicles that do not run may not be kept on the Property, and a vehicle blocking a fire lane may be towed at the cost of whoever left it there." It names no walkway.
  - `rules_parking`, second wording: "Each home uses its own garage, driveway or assigned space before any guest space. No vehicle may be parked on grass or across a walkway, and inoperable vehicles, trailers and boats are not to be stored in the community."
  - `declaration_landscaping_of_a_lot` has three wordings, each of which says who maintains the landscaping of a lot. Where the fact `maintenance_lot_landscaping` is the association's, as for the kind `condo` (`ASSOCIATION_MAINTAINS`), an owner has no duty for a lawn. In `assoc-001`, of the kind `hoa`, the owner has it (Declaration, section 5.8).
  - No document names the day trash is collected.
- Which amendment has replaced a section is asked of the documents piece: `read(document_id)` of `server/agents/papers.py` gives each section with `replaced_by_id` and `replaced_by_title`.
- A home is a `Unit` (`server/tenancy/models.py:78`): `label`, `street`, `city`, `postal_code`. There is no field for a house number. Every `street` of the world of seed 1 begins with digits and a space ("0616 Maria Junctions"); 138 homes at full scale share those digits with another home of their association. `assoc-001` has 272 homes at full scale and 110 at small.
- Nothing stores bytes. No model has a `BinaryField`, no endpoint takes a file, and the only answers that are not JSON are the built screens (`server/homeagent/screens.py`). The server has no dependency that reads or writes an image. A request's body is at most 2,097,152 bytes where the request states its length (`DATA_UPLOAD_MAX_MEMORY_SIZE`, `server/homeagent/settings.py:209`).
- The action layer stores a call's payload whole: in `audit_entry.payload`, also for a call that is refused as not valid, where it is the body's `payload` object as it came (`server/actions/execute.py:95`, `:381`, `server/actions/api.py:127`), and in `proposal.payload` (`execute.py:344`). The Audit log's reading sends an entry's payload (`server/audit/api.py:151`). `command_result` keeps the payload's SHA-256. So today a signed-in person can leave up to about 2 MiB of anything in the audit log with one refused call of any command.
- A command's call over HTTP is `view` of `_command_view` (`server/actions/api.py:78`), at `/api/commands/<name>`. A body Ninja cannot validate never reaches it: `on_validation_error` (`:144`) writes that call's audit entry, and knows a command by a URL name that begins `command_`.
- An actor is a staff member, an agent or the system (`server/actions/actor.py:9`). An agent's call is proposed, or blocked, before any handler runs (`execute.py:141`); a handler's refusal is met when a person approves, and a refused approval leaves the proposal pending (`server/actions/commands/approve_proposal.py:104`). An agent passes the permission step for every command that is not in `CONTROL_COMMANDS` (`server/actions/registry.py:30`). `server/actions/tests/test_agents.py:262` calls every control command with `world.valid_payload(name)` of `server/actions/tests/world.py:164`.
- `lock_unit(unit_id)` of `server/ledger/owner.py:31` takes a home's row lock. The app role cannot lock a row of an append-only table: `SELECT ... FOR UPDATE` needs the right to update.
- A thing of the audit log is a `ThingOut` (`server/audit/things.py:65`): a kind, the values `command_name`, `name`, `name_set`, `home`, `invoice_number`, `amount_cents`, `day`, `period` and `version`, and a target. The Audit log's file gives each value a column (`web/src/pages/reportCsv.ts`).
- The screens show no `<img>`. Look rule 3 says they hold no image file and ask no other origin. `crypto.subtle` is not there where the browser tests open the screens, at `http://web:5173` (`web/src/idempotency.ts:37`).
- An association has eight tabs (`TABS` of `web/src/shell/Shell.tsx:97`). Work has seven kinds (`KINDS` of `server/work/items.py:80`). The counts of the table above were read on `main`.
- Ten tests hold the demo's 66 steps and sums of what a load gains: five under `server/agents/tests/` (`test_close_demo.py`, `test_lender_demo.py`, `test_report_demo.py`, `test_return_by_demo.py`, `test_runs_demo.py`), `server/signoffs/tests/test_demo.py`, and four under `server/world/tests/` (`test_staff_names_demo.py`, `test_vendor_records_demo.py`, `test_demo_year_and_packet.py`, `test_load_demo.py`). `server/world/tests/test_hosting_procedure.py` holds `docs/hosting/railway.md` to the number.
- `server/documents/tests/test_tables.py:339` and `:344` truncate `document` as the owner to reach a trigger. PostgreSQL refuses a table that another references before it asks a trigger.

## Decisions proposed by the founder's session on 2026-11-30

The founder chose the piece ("1": write the spec for ideas 1 to 4, for lawns, trash containers and parked vehicles). The choices below are the session's. The founder was told each, and on 2026-11-30 said to start this build ("1 a"); none was changed.

| Decision | Choice |
|---|---|
| Two pieces | This one, by hand, and then the agent. The agent needs the records, and each is a build of its own. |
| What a photograph is, for now | A picture drawn by this project's own code from a made-up scene, as an invoice was a plain-text email. Design rule 4 allows no photograph of a real home, and a hosted copy takes none in. |
| File types | PNG alone. JPEG comes with real photographs, and with it what a camera writes into a file. |
| Which home a photograph is of | The person who adds it says. Reading it from a place or from the picture is later. |
| Who decides | A person records every rule line, finding, notice and closing. An agent may propose one and no more, whatever level is set. |
| A photograph added by mistake | It is withdrawn: shown to nobody and usable for nothing. Its bytes stay in the database, since nothing here is ever deleted. Deleting bytes is settled before any real photograph is taken in. |
| What a notice is | A letter the product writes from the finding and the rule's own section, for a person to print. The product sends nothing, as with a board packet. |
| What a notice does not say | No fine, no hearing and no legal consequence. Those steps are a later piece. |
| The owner's side | Not in this piece. An owner is no actor of a command today, so an owner's own photograph of the repair needs a change to the action layer and is a piece of its own. |
| Rule lines read from the documents by an agent | Not in this piece. A person records a rule line, and the world records its own. |

## Proposed Change

A new Django app `server/inspections/`, the tenth command package, with ten tables, seven commands, nine read endpoints, one endpoint that takes a file, and one page of an association with three views. The world gains a drawing module, a module that says which condition breaks which wording, one file beside `world.json`, a loader and a verify command, and the demo two steps.

### The three kinds

`RULE_KINDS = ("lawn", "trash_containers", "vehicles")` in `server/inspections/kinds.py`. The words the page shows under each name:

| Kind | Name on a page | The product's words |
|---|---|---|
| `lawn` | Lawn | The lawn and the planting of a home, where the owner keeps them. |
| `trash_containers` | Trash containers | Trash and recycling containers, bags and bulky items, and when they may be out. |
| `vehicles` | Vehicles | Where a vehicle may stand, and what may not be kept at a home. |

These words say what a kind is about and state no rule. The rule is the section a rule line cites, in that association's own wording, and a kind with no rule line in force can hold no finding.

### Tables

In `server/inspections/migrations/0001_initial.py`. Each has the base columns, the fence with `FORCE`, and `UNIQUE (company_id, id)`, and every reference is a same-company reference (`server/tenancy/rls.py`). All ten are append-only: the app role has `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role. The composite references below are written as SQL in the migration, as the same-company references are.

**`inspection_rule`**: a rule line. It says that one section of one of the association's documents is the rule for one kind.

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | |
| `kind` | text | one of `RULE_KINDS` |
| `document_id` | uuid | a document of that association |
| `section_number` | text | 1 to 20 characters; a section of that document |
| `pickup_weekday` | smallint | 0 for Monday to 6 for Sunday; set exactly when the kind is `trash_containers` |
| `in_force` | boolean | false withdraws the kind's rule line |
| `recorded_by_type`, `recorded_by_id` | text, uuid | as on a document |

Of an association's lines of one kind the row recorded last stands, which is the row with the greatest id. A kind's rule is in force when that row says so.

**`inspection_round`**: one walk of an association on one day. It need not cover every home.

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | |
| `walked_on` | date | unique with the association: one round for a day |
| `started_by_type`, `started_by_id` | text, uuid | |

**`inspection_photograph`**: a photograph of one home, taken in one round. It holds everything but the bytes.

| Column | Type | Rule |
|---|---|---|
| `round_id` | uuid | |
| `unit_id` | uuid | a home of the round's association |
| `sha256` | text | 64 lower-case hexadecimal characters; `UNIQUE (id, sha256)`, for the reference below |
| `byte_count` | integer | 1 to 1,500,000 |
| `content_type` | text | `image/png` |
| `width`, `height` | integer | 1 to 4,096 each |
| `added_by_type`, `added_by_id` | text, uuid | |

A home may have several photographs in a round. No unique key holds the SHA-256: the command refuses a file the home already has in that round, below.

**`inspection_photograph_image`**: the bytes of one photograph, in a table of their own so that no list reads a byte.

| Column | Type | Rule |
|---|---|---|
| `photograph_id`, `sha256` | uuid, text | together a reference to `inspection_photograph (id, sha256)`; `photograph_id` is unique |
| `content` | bytea | `octet_length(content)` from 1 to 1,500,000, and `encode(sha256(content), 'hex') = sha256`, both as checks |

So the database itself holds that the bytes are the ones the row names.

**`inspection_photograph_withdrawal`**: a photograph that was added by mistake.

| Column | Type | Rule |
|---|---|---|
| `photograph_id` | uuid | unique: a photograph is withdrawn once |
| `why` | text | 1 to 300 characters |
| `withdrawn_by_type`, `withdrawn_by_id` | text, uuid | |

**`violation`**: a home's breach of one kind of rule, from the first finding to its closing.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `unit_id` | uuid | |
| `kind` | text | one of `RULE_KINDS`; `UNIQUE (id, unit_id, kind)` and `UNIQUE (id, kind)`, for the references below |
| `previous_closing_id` | uuid | null for a home's first violation of a kind; otherwise, with `unit_id` and `kind`, a reference to `violation_closing (id, unit_id, kind)` |

`UNIQUE NULLS NOT DISTINCT (company_id, unit_id, kind, previous_closing_id)`, as `server/actions/models.py` already writes one. With the references this holds, in the database, that a home has at most one violation of a kind that is not closed: a new one must name a closing of the same home and kind that no other names, a closing is of one violation, and so only the one closed last can be named.

**`violation_closing`**: the end of a violation.

| Column | Type | Rule |
|---|---|---|
| `violation_id`, `unit_id`, `kind` | uuid, uuid, text | together a reference to `violation (id, unit_id, kind)`; `violation_id` is unique: a violation is closed once; `UNIQUE (id, unit_id, kind)` |
| `reason` | text | `cured` or `withdrawn` |
| `photograph_id` | uuid | set exactly when the reason is `cured`: the photograph that shows it put right |
| `note` | text | 0 to 300 characters, and at least 1 when the reason is `withdrawn` |
| `closed_by_type`, `closed_by_id` | text, uuid | |

A closed violation is never opened again. A later finding of the same kind on the same home opens a new one, which names that closing.

**`inspection_finding`**: what was seen on one photograph, of one kind.

| Column | Type | Rule |
|---|---|---|
| `photograph_id` | uuid | |
| `kind` | text | one of `RULE_KINDS` |
| `rule_id` | uuid | the rule line that stood and was in force when the finding was recorded |
| `observation` | text | 1 to 300 characters: what is seen and where, in one sentence |
| `violation_id` | uuid | with `kind`, a reference to `violation (id, kind)`: the violation the finding opened or was added to; unique with the photograph, so a photograph holds one finding for a violation |
| `recorded_by_type`, `recorded_by_id` | text, uuid | |

A violation's sightings are its findings, in the order of their rounds' days and then of their ids. A finding whose violation was closed as `withdrawn` is a finding that was taken back: it stays and is shown as withdrawn, and it does not count where a rule below asks whether a photograph holds a finding of a kind.

**`violation_notice`**: a letter to the owner of the home, as it was made.

| Column | Type | Rule |
|---|---|---|
| `violation_id` | uuid | |
| `number` | integer | 1 or more; unique with the violation |
| `notice_date` | date | the day the letter carries |
| `cure_by` | date | on or after `notice_date` |
| `rule_id` | uuid | the rule line that stood for the kind when the notice was made |
| `letter` | text | 1 to 40,000 characters: the letter itself, not a pointer to what it was made from |
| `photograph_id` | uuid | the photograph of the violation's latest sighting when the notice was made |
| `made_by_type`, `made_by_id` | text, uuid | |

**`violation_notice_sighting`**: one finding a notice reports.

| Column | Type | Rule |
|---|---|---|
| `notice_id` | uuid | |
| `finding_id` | uuid | unique with the notice |

The command that makes a notice writes one row for each finding the violation holds at that moment, under the home's lock. So which sightings a notice reports is stored and is read from no order of ids across two tables. Within one table the row with the greatest id is the one recorded last, for a rule line as for a vendor's record or a bill's due day. The words a notice quoted are in its letter and nowhere else: a later amendment changes what `rule_text` gives and never a letter.

### Where the bytes travel

A photograph's bytes never stand in a payload. A payload is stored whole in the audit log, even for a call that is refused, and a proposal holds one: a picture there would be kept twice and sent with every page of the log.

So `add_inspection_photograph` names its bytes by their SHA-256 and their count, and the bytes come beside the call:

- `server/inspections/bytes_beside.py` holds one `ContextVar` and two functions. `beside(source)` is a context manager that sets, for the calls made inside it, the bytes or a function that gives them. `current()` gives the bytes, calling the function then and only then, or none. Nothing else in the server reads or sets that variable. A replay, which runs no handler, so asks for no bytes and draws no picture.
- The handler takes the bytes from `current()`. With none it refuses `bytes_missing`. It works out their SHA-256 and their count and refuses `bytes_differ` unless both are the payload's.
- **The endpoint.** `POST /api/inspection-photographs`, in `server/inspections/api.py`, takes `{idempotency_key, round_id, unit_id, image_base64}`, where `image_base64` is a text of 1 to 2,000,000 characters by the body's own schema. The body has no `payload` object, on purpose: what the action layer keeps of a refused body is its `payload` object, and with none it keeps `{}`. The page sends no SHA-256: the browser's own digest is not there on plain HTTP, where the browser tests run. The endpoint decodes the text strictly, as standard base64 with no character outside its alphabet, works out the SHA-256 and the count itself, and calls `execute("add_inspection_photograph", {round_id, unit_id, sha256, byte_count}, key, Actor.for_staff(...))` inside `beside(bytes)`, answering with `http_status` and the response body of `server/actions/api.py`, as `view` does.
- **A body that is not valid.** `server/actions/api.py` gains one small table, `OPERATIONS_FOR_A_COMMAND`, from an operation's URL name to the command it stands for, with this one entry, `inspection_photograph_upload` for `add_inspection_photograph`. For an operation of that table `on_validation_error` writes the audit entry of a body Ninja refuses, a missing `image_base64` among them, as it does for a command's own operation, with the body's idempotency key and with the payload `{}`: nothing else of the body is copied, whatever names it holds. For a text that is not base64 the endpoint does the same itself with `record_rejected`, handing it `{}`, and answers 422. So no entry of a call made through this endpoint holds a character of a file, whatever the body was, a `payload` object written into it by hand among it.
- 1,500,000 bytes are 2,000,000 characters of base64, and the whole body is then under the 2,097,152 the server takes; that is why the limit is 1,500,000. The limit is on the bytes read and not on a schema: a request that states a longer body is refused before it is read; one that states no length is read as empty and refused as not valid; and one that sends more than it states is read only as far as it states, since the server hands the app no byte past the stated length, and then fails as JSON. A test holds all three, and a body of the largest valid size with one more name of 200,000 characters, which is refused before anything is decoded.
- `/api/commands/add_inspection_photograph` exists as every command's does and answers `bytes_missing`, or `uploads_off` on a hosted copy. The page does not use it.
- An agent can never call this command: a proposal cannot hold bytes. Its name is added to `CONTROL_COMMANDS`, whose comment gains the sentence that says so, and `valid_payload` of `server/actions/tests/world.py` gains its branch, which makes a round and names a home.
- **What the bytes are** is read from the bytes and from nothing a request says. `server/inspections/image_header.py` reads a PNG's eight-byte signature and its `IHDR` chunk, which must be the first, for the width and the height. Anything else is `not_an_image`: a JPEG, a GIF, an SVG, a text. It decodes no pixel and calls no library, so a file that begins as a PNG does and is broken further on is stored, and is shown as a picture that does not load. A width or a height of 0 or over 4,096 is `image_too_large`.
- **A hosted copy takes in no photograph from a person, and no copy takes in a picture the world did not draw.** `settings.PHOTOGRAPH_UPLOADS` is true only where `HA_PHOTOGRAPH_UPLOADS` is `1`, which `.env.example` sets for the laptop's stack and `docker-compose.yml` passes to `server` and `tools`; unset it is false, and under `HA_HTTPS=1` the settings refuse to start with it set, as they refuse a model key (hosting rule 1). Where it is false `add_inspection_photograph` and `withdraw_inspection_photograph` refuse a staff member with `uploads_off`. Where it is true a staff member's file is still taken only when the company already holds a photograph with that SHA-256 that the system actor added, one of the world's drawings: any other file is refused with `not_a_world_picture`. So the rule that no real photograph is taken in is held by code and not by a person's care, the form is still exercised, and what a person can add is a picture the world already drew, to a round or a home it was not in. The system actor is not refused, so that the release job can load the demo's drawn pictures. A visitor who cannot add a picture has none of their own to withdraw, and one who could withdraw the demo's would hide them for good: the loader's next run is a replay and puts nothing back. A hosted copy is a demo of made-up data on a public address (hosting rule 1), and a form that stores any file a visitor chooses would let it hold a photograph of a real home, or worse.

### Commands

In `server/inspections/commands/`, registered when the app is ready. None moves money. All seven have the roles `ADMIN_MANAGER`. Six set `agent_may_execute = False`: an agent may propose one and no more, whatever level is set. The seventh, `add_inspection_photograph`, is in `CONTROL_COMMANDS`. The system actor may carry out each, which is how the world's loader records the made-up company's history; `server/world/inspections_load.py` joins `SYSTEM_ACTOR_FILES`. `association_of` gives each command its association: the payload's, the round's, the photograph's round's, or the violation's.

A handler that writes to a home's photographs, findings or violations takes the home's lock with `lock_unit` first.

**`record_inspection_rule`**. Payload: `{association_id, kind, document_id, section_number, pickup_weekday: int | None, in_force: bool}`. A payload whose `pickup_weekday` is set for another kind than `trash_containers`, or missing for that kind, is not valid. Refusals: `wrong_association` when the document is not that association's; `no_such_section` when the document has no section of that number. Result: `{rule_id}`. It does not refuse a line equal to the one that stands.

**`start_inspection_round`**. Payload: `{association_id, walked_on: IsoDate}`. Refusal: `round_exists`. Result: `{round_id}`. It reads no clock: a day in the future is not refused.

**`add_inspection_photograph`**. Payload: `{round_id, unit_id, sha256, byte_count}`, with `byte_count` from 1 to 1,500,000. Refusals, in this order: `uploads_off`; `bytes_missing`; `bytes_differ`; `not_an_image`; `image_too_large`; `not_a_world_picture`, for a staff member alone; `wrong_association` when the home is not of the round's association; `duplicate` when the home holds a photograph of that round with that SHA-256 that is not withdrawn. It writes the photograph's row and the row of its bytes. Result: `{photograph_id, content_type, width, height}`.

**`withdraw_inspection_photograph`**. Payload: `{photograph_id, why}`. Refusals: `uploads_off`; `already_withdrawn`; `in_use` when the photograph holds a finding, taken back or not, or a notice or a closing names it. Result: `{withdrawal_id}`. A withdrawn photograph is in no list and no count, its own reading and its image answer 404, an entry of the Audit log that names it links nowhere, and no finding, notice or closing can name it. A photograph that is in use is put right through its violation, which is closed as withdrawn; the photograph then stays, shown as it was.

**`record_inspection_finding`**. Payload: `{photograph_id, kind, observation}`. Refusals: `withdrawn`; `no_rule` when the association's rule line of that kind is not in force; `already_recorded` when the photograph holds a finding of that kind that was not taken back; `shows_it_put_right` when a closing names this photograph for a violation of that kind; `not_after_cure` when a violation of that kind of the home was ever closed as `cured` and the photograph's round was not walked after the round of the photograph the latest such closing names. That last holds whatever the home's latest violation is, open, withdrawn or put right, so that no finding on an old photograph lands after a cure. Where the home has a violation of that kind that is not closed, the finding is added to it. Otherwise the handler opens one, which names the closing of the home's latest violation of that kind, or none, and then writes the finding. So after a violation was closed as `withdrawn`, a finding of that kind is taken again, on the same photograph too: a mistyped observation costs a closing and no more. Result: `{finding_id, violation_id, opened: bool}`.

**`make_violation_notice`**. Payload: `{violation_id, notice_date: IsoDate, cure_by: IsoDate, letter_sha256: str | None}`; a `cure_by` before `notice_date` is not valid. A staff member's call holds the digest. The system actor's holds none, and is not held to a draft: the world's loader has read no draft, and a digest in its payload would change with every later finding or word of a letter, so that a second load on a copy a visitor has touched would be a key used for another payload. Refusals: `closed`; `no_rule` when the kind's rule line is not in force; `before_last_seen` when `notice_date` is before the day of the violation's latest sighting's round, so that no letter reports what came after its own date; `before_last_notice` when it is before the day of the violation's latest notice; `letter_too_long` when the letter would pass 40,000 characters; `draft_changed` when a staff member's call holds no digest, or the digest of the notice it would store is not `letter_sha256`, the one the draft's reading gave, which is the SHA-256 of the letter followed by one line with the id of the notice's photograph, so that the draft binds the evidence as well as the words: something that changes the letter or its photograph was recorded since the person read the draft, a finding, a rule line or an amendment, and a person makes the notice they read and no other. The number is one more than the violation's notices. The letter is made by `notice_letter` of `server/inspections/letter.py`, from the rule line that stands now and not from a sighting's, so that a line recorded wrongly is put right for the notices that follow. Result: `{notice_id, number}`.

**`close_violation`**. Payload: `{violation_id, reason, photograph_id: UUID | None, note}`. A payload with a photograph and `withdrawn`, with none and `cured`, or with an empty note and `withdrawn` is not valid. Refusals: `already_closed`; and for `cured`: `withdrawn` when the photograph is; `wrong_home` when it is not of the violation's home; `still_seen` when it holds a finding of the violation's kind that was not taken back, which is asked before the next so that both can be met; `not_later` when its round was not walked after the round of the violation's last sighting; `pickup_day` when the kind is `trash_containers` and its round was walked on the pickup weekday of the rule line that stands or on the day before it, since on those days a rule may let containers stand out and a picture then shows nothing of the others. Result: `{closing_id}`.

The handlers ask one function each for what stops them, in `server/inspections/rules.py`: `why_no_finding`, `why_no_notice` and `why_not_to_close`. The endpoint that drafts a letter asks `why_no_notice` too.

### One rule each

- **Which rule line stands**: `standing_rules(association_id)` of `server/inspections/standing.py`, and for a statement its join.
- **What a rule line's text is**: `rule_text(rule)` there too: the title of the document, the section's number, its heading and its body, as they stand. Where the documents piece says an amendment has replaced the cited section, the title is the amendment's and the body is that of the amendment's section of the same number. The letter, the readings, the forms and the second piece's request all ask it, so that a person holds a picture to the very words a notice then quotes.
- **A violation's status**: `violation_status` of `server/inspections/status.py` for a row, and the fragments `VIOLATION_STATUS_SQL` and `VIOLATION_WAITING_SQL` for a statement. It is `to_notice` while the violation is not closed and has no notice, `noticed` while it is not closed and has one, and `cured` or `withdrawn` by its closing. A test holds the fragments to the function, row by row.
- **A photograph's state**: `photograph_state` there too: `finding_recorded` when it holds a finding that was not taken back, and `no_finding` otherwise. The second piece gives it more. A withdrawn photograph has no state: no list holds it.
- **The number a home shows**: `house_number(street)` of `server/inspections/house_number.py`: the digits `street` begins with, as text, with their zeros, or none. The world's scenes use it now and the agent's check later.
- **The letter**: `notice_letter`, below.
- **Past its day**: a violation with a notice whose `cure_by` is before the page's own day is marked by `dueState` of `web/src/states.ts`, as a bill is. It is a mark and no state, no reading reads a clock for it, and a violation whose day is the page's day is not marked.

### The letter

`notice_letter(...)` returns one text, its paragraphs divided by one empty line. It reads no clock and no person's name. A day is written by `day_in_words` of the same module: the month's English name, the day with no zero before it, a comma and the year. For a fixture whose company is "Example Management", whose association is "Taylor Homeowners Association", and whose home is `0042` at "961 Ashlee Grove" in "Springfield" with the postal code "32003", a first notice is exactly:

```
Example Management
On behalf of Taylor Homeowners Association

February 14, 2025

To the owner of 0042, 961 Ashlee Grove, Springfield 32003

Notice 1 about the lawn

On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill.

Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, says:

Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.

Please put this right by February 28, 2025.

If you have put it right already, or if you believe this notice is a mistake, contact Example Management.
```

The first two lines are one paragraph. A second notice, made after a second sighting, differs in its date, in "Notice 2", in its cure-by day, and in one more sentence at the end of the paragraph of what was seen, after a space: "It was seen again on March 12, 2025: Grass and weeds still stand above the door's sill." One such sentence is added for each later sighting of the notice, in their order.

- The words after "about" are "the lawn", "trash containers" and "vehicles", in `server/inspections/kinds.py`; no page writes them.
- The rule is what `rule_text` gives for the rule line that stands.
- The letter states no fine, no hearing, no law and no consequence, and names no person. It is stored and shown as text and never set as HTML.

### Reading

In `server/inspections/api.py`, a router added in `server/homeagent/api.py`. A staff session is needed and every role may read. No reading writes a row or an audit entry, and none reads a clock. A row of another company or an unknown id answers 404, and so does a withdrawn photograph: it is in no reading, and an entry of the Audit log names its home and its day and no target.

1. `GET /api/associations/{association_id}/inspections`: what the page opens on. `{"uploads": bool, "rules": [...], "rounds": [...], "violations": {"to_notice", "noticed", "closed"}}`. A rule is `{"kind", "rule_id", "in_force", "pickup_weekday", "document": {"id", "title"}, "section": {"number", "heading", "body", "replaced_by": null | {"document_id", "title"}}, "recorded_by", "recorded_at"}`, one for each kind that has a line, in the order of `RULE_KINDS`. `document` is the one the line cites; `section.heading` and `section.body` are what `rule_text` gives, the amendment's where one stands in the section's place. A round is `{"id", "walked_on", "photographs", "with_finding"}`, the latest day first; `with_finding` counts the photographs that hold a finding that was not taken back, and neither number counts a withdrawn photograph. `recorded_by`, here and below, is the label of `server/audit/api.py`.
2. `GET /api/inspection-rounds/{round_id}/photographs?state=&cursor=&limit=`: `{"round": {"id", "association_id", "walked_on"}, "counts": {"all", "finding_recorded", "no_finding"}, "items": [{"id", "unit": {"id", "label", "street"}, "state", "findings": [{"id", "kind", "observation", "violation_id", "taken_back"}]}], "next_cursor"}`, by the home's label and then the id, 50 to a page. `state` is one of the two states; anything else answers 422. With no `state` the list holds every photograph.
3. `GET /api/inspection-photographs/{photograph_id}`: the photograph with its round, its home, its `width`, `height` and `byte_count`, who added it and when, its findings with who recorded each and when and whether each was taken back, the kinds whose rule is in force for the association, each with its rule's text and, for trash containers, its pickup weekday, the home's violations that are not closed, each with its kind, its status and the day it was first seen, and whether it may be withdrawn.
4. `GET /api/inspection-photographs/{photograph_id}/image`: the bytes, and the one answer of this piece that is not JSON. Its headers: `Content-Type: image/png`; `Content-Length`; `ETag`, the SHA-256 in quotes; `Cache-Control: private, no-cache`, so that every showing asks the server, which answers 304 to a request that names the tag and 404 once the photograph is withdrawn; `Content-Disposition: inline`; `Content-Security-Policy: default-src 'none'; sandbox`; `Cross-Origin-Resource-Policy: same-origin`; and Django's `X-Content-Type-Options: nosniff`. It is the only reading that reads `inspection_photograph_image`. A withdrawn photograph's answers 404.
5. `GET /api/associations/{association_id}/inspection-homes`: `{"items": [{"id", "label", "street"}]}`, by label, for the form that adds a photograph.
6. `GET /api/associations/{association_id}/inspection-documents`: `{"items": [{"id", "title", "sections": [{"number", "heading"}]}]}`, for the form that records a rule line.
7. `GET /api/associations/{association_id}/violations?status=&cursor=&limit=`: `{"items": [{"id", "unit": {"id", "label", "street"}, "kind", "status", "first_seen", "last_seen", "sightings", "notice": null | {"number", "notice_date", "cure_by"}, "closed": null | {"reason", "at"}}], "next_cursor"}`. `notice` is the violation's latest, and the order and the mark of what is overdue go by it. `status` is `open`, `to_notice`, `noticed`, `closed` or `all`, and `open` when it is left out. Those that are not closed come first: those with no notice by the day first seen, then those with one by `cure_by`, earliest first; the closed after them, the latest closing first. Of two with one day, the home's label and then the id decide.
8. `GET /api/violations/{violation_id}`: the violation with its home, kind and status; its rule as the letter would read it now; its sightings, each with the finding, the photograph, the round's day, the observation and who recorded it; its notices, each with number, days, letter, photograph and who made it; its closing; and `later_photographs`, the photographs of the home in rounds walked after its last sighting's round, each with `{"id", "walked_on", "pickup_day"}`, the last true, for trash containers, on the pickup weekday and on the day before it. None of them holds a finding of the kind that was not taken back: one that did would be the violation's last sighting.
9. `GET /api/violations/{violation_id}/notice-draft?notice_date=&cure_by=`: `{"number", "letter", "letter_sha256", "photograph_id"}`, the notice `make_violation_notice` would make for those two days, by the same two functions, and the digest of the letter and its photograph's id, which the page hands back with the command. Where the command would refuse, 409 with the refusal's code.

**Work** gains one kind, `violation_to_notice`, the last of `KINDS` and one of `LINE_KINDS` of `server/work/items.py`, and the last of `KIND_WORDS` of `web/src/work.ts`: the violations of one association that wait for a notice, as one line with their count, as the bills of one state are. Its heading is "Violations that need a notice" and its two forms "1 violation needs a notice" and "N violations need a notice". The line holds its count and nothing else: its `date`, its `due` and its `total_cents` are null, and it stands among the lines by its association's name, as a line of bills with no day does. Its target is the page `inspections` with the association's id and the status `to_notice`, which `addressOf` of `web/src/pages/Work.tsx` gives the address of the violations under that filter. `server/work/api.py` gains the kind in `WorkKind`, the page in `TargetPage` and in `_ASSOCIATION_PAGES`, and `to_notice` among the values of a target's `status`. The board and the queue count the line by `VIOLATION_WAITING_SQL`, and ask the database no more often for it than for a line of bills.

**Things.** `ThingKind` gains `inspection_rule`, `inspection_round`, `inspection_photograph` and `violation`. `ThingOut` gains one value, `rule_kind`, one of `RULE_KINDS` or null. `ThingPage` gains `inspections`, and `ThingTargetOut` gains `round_id`, `photograph_id` and `violation_id`. Each of the seven commands gains its rule in `RULES`:

| Command | Kind of thing | Values | Target |
|---|---|---|---|
| `record_inspection_rule` | `inspection_rule` | `rule_kind`; `name`, the document's title | the association's rules, at `/associations/:id/inspections/rules` |
| `start_inspection_round` | `inspection_round` | `day`, the day walked | the round |
| `add_inspection_photograph` | `inspection_photograph` | `home`; `day`, the round's | the photograph in its round; the round, for a call the handler refused; nothing, for a body refused as not valid, whose entry names nothing as every such entry does (work rule 10); none, once the photograph is withdrawn |
| `withdraw_inspection_photograph` | `inspection_photograph` | `home`; `day` | none |
| `record_inspection_finding` | `violation` | `rule_kind`; `home`; `day`, the round's | the photograph in its round, for a proposal; the violation, for an entry that was carried out |
| `make_violation_notice` | `violation` | `rule_kind`; `home`; `day`, the notice's | the violation |
| `close_violation` | `violation` | `rule_kind`; `home` | the violation |

A thing is named for a proposal too, which has a payload and no result: where a rule cannot reach a home from a photograph or a violation with the rows it is given in one pass, the rules' reader gains a way to ask for a row with its home and its round, and the test that counts the log's statements holds that a page of two asks as often as a page of fifty. `web/src/things.tsx` words the four kinds, and the kind's name by `RULE_KIND` of `web/src/states.ts`. The Audit log's file gains one column, "Rule kind", after the last value it has, whose cell holds the kind as stored, `trash_containers`, as the file's other values are; `web/src/pages/reportCsv.ts`, its test and the browser file that holds the file's bytes are brought to it. `web/src/work.test.ts` gains the names.

**Phrases**, in `web/src/commands.ts`:

| Command | Proposed | Done |
|---|---|---|
| `record_inspection_rule` | Record an inspection rule | Recorded an inspection rule |
| `start_inspection_round` | Start an inspection round | Started an inspection round |
| `add_inspection_photograph` | Add an inspection photograph | Added an inspection photograph |
| `withdraw_inspection_photograph` | Withdraw an inspection photograph | Withdrew an inspection photograph |
| `record_inspection_finding` | Record a finding | Recorded a finding |
| `make_violation_notice` | Make a violation notice | Made a violation notice |
| `close_violation` | Close a violation | Closed a violation |

### The page

A ninth tab, **Inspections**, with the segment `inspections`, after **Documents**. The page is `web/src/pages/Inspections.tsx` and the files it is divided into, under `web/src/pages/inspections/`. Under its title it has a `nav` named **Inspections** with three links that have addresses, as the Statements page has its six: **Rounds**, **Violations** and **Rules**.

| Address under `/associations/:id/inspections` | What it shows |
|---|---|
| (nothing more) | Rounds |
| `/rounds/:roundId`, with `?state=` and `?photograph=` | One round, and one photograph open beside its list |
| `/violations`, with `?status=` | The violations |
| `/violations/:violationId` | One violation open beside the list |
| `/violations/:violationId/notices/:number` | One letter |
| `/rules` | The rule lines |

**Rounds.** A table: Day walked, Photographs, With a finding. The day is the link. "No round yet." where there is none. The button **Start a round** opens a form in place (look rule 14) with one field, **Day walked**, and **Start** and **Cancel**.

**A round.** The heading "Round of" and the day in words. A filter **Show**: No finding recorded, Finding recorded, All. It opens on No finding recorded, what nobody has decided yet (look rule 13), and keeps the choice in the address. A finding that was taken back is shown in its row with "Withdrawn" beside its kind, and its photograph stands under No finding recorded. A table in a card that scrolls: Home, with the label and the street under it, and Findings, with each finding's kind and observation, or the state's words. **Load more** under it while there is more, as the Audit log has. The home's label is the link and opens the photograph beside the list; the open row is marked (look rule 13). Under the table, in the card: "A photograph with no finding says only that nobody recorded one here." The button **Add a photograph** opens a form: **Home**, a list of the association's homes by label with their streets, **File**, one PNG file, and **Add** and **Cancel**. The page refuses a file over 1,500,000 bytes with a sentence before anything is sent, reads it, and sends it to `POST /api/inspection-photographs` under a key `randomKey` of `web/src/idempotency.ts` makes when the form opens, and makes anew when the home or the file is changed, and that is kept until then or until the form closes. So a press sent twice is one call, and a file added again after its withdrawal is a new one: `keyFor` would give the same file its old key, and the server would answer with the withdrawn photograph. Where `uploads` is false there is no button, and the sentence "Photographs cannot be added or withdrawn on this copy." stands in its place.

**A photograph.** The picture, as an `<img>` whose source is the image's address, with the stored width and height as its attributes so that nothing moves when it arrives, drawn no wider than its pane, and with the alternative text "Photograph of", the label, the street, "taken on" and the day. Under it the home, the day walked, and who added it and when. Then **Findings**: each with its kind, its observation, who recorded it, and a link to its violation. Then, for a person who may record:

- While a kind in force holds no finding on this photograph that was not taken back, the button **Record a finding**, which opens a form: **Kind**, those kinds; under the chosen kind the text of its rule, so that the person holds the picture to the rule's own words, and for trash containers the line "Collected on", the pickup weekday, ". This round was walked on a", the round's weekday, "."; **What is seen**, a text of 1 to 300 characters; and **Record** and **Cancel**. Where the home has a violation of the chosen kind that is not closed, the form says: "This home has an open violation for this kind, first seen on", the day, ". The finding is added to it."
- Where no kind is in force for the association the pane says "No rule is recorded for this association. A finding needs one." with a link to **Rules**.
- A finding that was taken back is shown with "Withdrawn" beside its kind.
- An address that names a photograph that was withdrawn, or one the round does not hold, shows "This photograph was withdrawn or is not in this round." in the pane's place.
- Where the photograph may be withdrawn and `uploads` is true, the button **Withdraw**, which opens a form with **Why**, 1 to 300 characters, the sentence "A withdrawn photograph is shown to nobody and cannot be used. It is not deleted.", and **Withdraw photograph** and **Cancel**. After it the round's list is read again and the pane closes.

**Violations.** A filter **Status**: Open, Needs a notice, Notice made, Closed, All. It opens on Open and keeps the choice in the address. A table: Home, Kind, First seen, Last seen, Notice, State, with **Load more**. Under a notice's number stand its cure-by day and, where that day is before the page's day, the mark of what is overdue, in that cell (look rule 15). The home's label is the link.

**A violation.** Beside the list: the kind and the home as its heading, the state as a pill, the rule with its document, its section and its text, and "Replaced by" with the amendment's title where it was replaced. **Sightings**, each with its day, its observation, who recorded it and a link to its photograph; the picture of the latest sighting stands under them. **Notices**, each a line "Notice 1, dated", the day, ", to put right by", the day, with the link **Open letter**. For a person who may act, while the violation is not closed:

- **Make a notice** opens a form with **Notice date** and **Put right by**. Once both hold a day the page asks for the draft and shows the letter under the fields, as text. **Make notice** sends the command with the draft's `letter_sha256`, and **Cancel** closes the form. On `draft_changed` the page asks for the draft again and shows it, and nothing is made until the person presses once more.
- **Close** opens a form with **Reason**: "Put right" or "Withdrawn". For "Put right" a list **Photograph that shows it**, of the home's photographs of rounds walked after the last sighting's, the latest first, for trash containers those taken neither on the pickup day nor on the day before it. Which of them shows it put right is the person's to judge: a later picture may be of the pickup day, or may show nothing of the yard; the chosen picture stands beside the picture of the last sighting, the two under the words "Last seen" and "Later", so that the person compares them before pressing. Where there is no such photograph the form says "No later photograph of this home can show it put right." and offers no button for that reason. For "Withdrawn" a field **Why**, 1 to 300 characters. **Close violation** and **Cancel**.

**A letter.** The letter's paragraphs as text, the notice's photograph under them, and the button **Print**. On paper the letter and its photograph stand alone: no navigation, no header of the association, no tabs and no button. The block for paper of `web/src/styles.css` names the letter's page, and `web/src/styles.test.ts` holds it there (look rule 7).

**Rules.** For each of the three kinds a card: its name, the product's words, and either the line that stands, with the document's title as a link to the document, the section's number, heading and text, "Collected on" and the weekday in words for trash containers, who recorded it and when, and "Withdrawn" where it is not in force, or "No rule recorded." The button **Record a rule** opens a form: **Kind**, **Document**, **Section**, the sections of the chosen document by number and heading, **Pickup day** for trash containers alone, and **In force**, ticked. **Record** and **Cancel**. Under the cards: "A finding can be recorded only for a kind whose rule is in force. The rule is the section's own text. The words under a kind's name say what the kind is about and are not a rule."

**What a refusal says.** Each is an alert in its form. Anything not listed says "Could not save. Try again.", and 403 "Your role cannot do this."

| Code | Words |
|---|---|
| `round_exists`, and `duplicate` in the form that starts a round | This association already has a round for that day. |
| `not_an_image` | That file is not a PNG picture. |
| `not_a_world_picture` | Only a picture the made-up company already holds can be added. |
| `image_too_large` | That picture has no size, or is wider or taller than 4,096 pixels. |
| `duplicate` | This home already has that file in this round. |
| `uploads_off` | Photographs cannot be added or withdrawn on this copy. |
| `wrong_association` | That does not belong to this association. |
| `no_such_section` | That document has no such section. |
| `in_use` | This photograph holds a finding or is named by a notice or a closing, and stays. |
| `already_withdrawn`, `withdrawn` | This photograph was withdrawn. |
| `no_rule` | No rule of this kind is in force for this association. |
| `already_recorded` | This photograph already holds a finding of this kind. |
| `shows_it_put_right` | This photograph was used to close a violation of this kind as put right. |
| `not_after_cure` | A violation of this kind was put right at this home in the same round or a later one. |
| `closed`, `already_closed` | This violation is closed. |
| `before_last_seen` | The notice cannot be dated before the day this was last seen. |
| `letter_too_long` | The letter would be too long to store. |
| `draft_changed` | Something was recorded since this draft was made. Read it again. |
| `before_last_notice` | The notice cannot be dated before the notice before it. |
| `wrong_home` | That photograph is of another home. |
| `not_later` | That photograph was not taken after the last sighting. |
| `still_seen` | That photograph holds a finding of this kind. |
| `pickup_day` | That photograph was taken on the pickup day or the day before it, when containers may stand out. |

Words and states stand in `web/src/states.ts` and nowhere else: `RULE_KIND` for the three names and the product's words, `VIOLATION` (`to_notice` "Needs a notice", amber; `noticed` "Notice made", blue; `cured` "Put right", green; `withdrawn` "Withdrawn", grey), `PHOTOGRAPH` (`finding_recorded` "Finding recorded", blue; `no_finding` "No finding recorded", grey), `CLOSE_REASON` and `WEEKDAY`. Every day is written by `web/src/dates.ts`. Every command but the adding of a photograph is sent under the key `keyFor` gives the user, the command and the row it is about, where the row of a finding is its photograph with the number of findings the photograph holds, so that the same sentence typed again after a finding was taken back is a new call, and after a call with no answer nothing more is sent until the reading has been asked again. A command that changes what waits invalidates `WAITING_KEY` once.

Look rule 3 is amended: an `<img>` whose source is a photograph's own address on this server is data the product was given and no file of the screens. The screens still hold no image file and ask no other origin.

### The world's pictures

`server/world/pictures.py` draws a scene. It is plain Python: no image library is added to the server.

- `draw(scene) -> bytes` gives a PNG of 800 by 600 pixels with a palette of at most 256 colours, no transparency and no text chunk. It remembers the pictures it drew, by scene, for the length of the process.
- The bytes are a function of the scene and of this project's code alone. The module writes the compressed stream itself, with the fixed codes of the DEFLATE format, and calls no compressor: `zlib` gives the two checksums and nothing else, and the tests use it to read a picture back. How the module finds what repeats is the build's. So a picture's SHA-256 is the same in every image and every year, and a second load on a hosted copy is a replay. A test holds the digests of three scenes.
- A picture is at most 60,000 bytes, which a test holds for every sample. One is drawn in 0.15 seconds or less on the founder's laptop, in the `tools` container; the build measures it over the samples and reports it, and where it measures more it stops and says so before anything is pinned, since the two minutes below rest on it. Rows are filled by slices and runs found by a pattern, never pixel by pixel in Python.
- A scene is a frozen dataclass with these values and no others:

| Value | Choices | What is drawn |
|---|---|---|
| `drawing` | 1 | The version of the drawing. What a version draws is never changed once it is on `main`; a better drawing is version 2, which leaves every picture of version 1 as it was |
| `number` | text of digits, or empty | The number on the wall beside the door, in digits at least 24 pixels tall, dark on a light plate; nothing where it is empty |
| `house` | 4 shapes, 6 wall colours, 4 roof colours | The home's front, with a door, windows, a garage door, a driveway, a walk and the street's edge |
| `light` | `day`, `dusk`, `dark` | The palette: `dusk` is dimmer and everything can still be told apart; `dark` leaves nothing of the home to tell apart, its number among it |
| `lawn` | `kept`, `overgrown` | Short even grass; or grass and weeds taller than the door's sill across the whole yard |
| `containers` | `none`, `at_curb`, `beside_garage`, `bags` | Two wheeled bins at the street's edge; or beside the garage in view; or bags heaped beside the garage |
| `vehicles` | a tuple of `car_on_driveway`, `car_on_lawn`, `car_across_walk`, `trailer`, `boat` | Each where its name says; a trailer and a boat on its trailer stand on the driveway |
| `covered` | yes or no | A dark blur over the lower part of the picture, as a finger over the lens leaves, that hides the yard, the driveway and the street's edge and leaves the wall with the number in view. It is no vehicle and nothing a rule could speak of |
| `sign` | text of at most 40 capital letters, digits and spaces, or empty | A yard sign with those words, in letters at least 18 pixels tall, on at most three lines |
| `garden` | 4 choices | A tree and shrubs that hide nothing a finding rests on |

- `manage.py draw_picture_samples --out DIR`, and `make picture-samples`, which hands it `var/pictures/`, a folder git ignores, write one picture for each of about thirty named scenes, every choice of every value among them, and one sheet that sets them side by side, for a person to look at.
- **Before anything is pinned.** The founder's session, which reads pictures, opens every sample, reads its number and names its conditions without the scene beside it, and shows the founder the sheet. A sample it cannot read is drawn again. Only then does the build pin the file below.

A drawing is not a photograph, and nothing here claims it is. It gives the product something to store, show and hold a finding against, and the second piece a set of pictures whose right reading is known.

### Which condition breaks which wording

`server/world/sightings.py` is the world's own reading of its own made-up texts. It holds one table, from each wording of the two templates that have no fact in them to the conditions that wording forbids, keyed by the template's line as it is written:

| Wording | Forbids |
|---|---|
| `rules_trash`, first | `at_curb` on a day that is neither the pickup day nor the day before it; `bags` on a day that is neither the pickup day nor the day before it |
| `rules_trash`, second | `at_curb` and `beside_garage` on a day that is neither the pickup day nor the day before it; `bags` on a day that is neither the pickup day nor the day before it |
| `rules_parking`, first | `car_on_lawn`; `trailer`; `boat` |
| `rules_parking`, second | `car_on_lawn`; `car_across_walk`; `trailer`; `boat` |
| `declaration_landscaping_of_a_lot`, each wording, where the owner maintains | `overgrown` |

`breaches(scene, rules, walked_on)` gives the kinds a scene breaks, an empty answer for a scene that breaks nothing, or none, which is no answer, where the table does not settle it: `rules` is, for each kind in force, the rule's text and, for trash containers, the pickup weekday. For trash containers and vehicles the text must be a key of the table. For the lawn the text is not read: its three wordings have a fact in them, and all three lay the lot's upkeep on whoever the fact names, so a lawn rule in force is enough, and `overgrown`, a yard nobody has kept at all, breaks each. A test holds that every line of `rules_trash.txt` and `rules_parking.txt` is a key of the table, so that a new wording cannot go unread.

Four things are never drawn, in this file or in the second piece's, because the texts do not settle them or settle them apart: containers of any kind on the day before the pickup day; `beside_garage` under the first trash wording; `bags` on the pickup day; and `car_across_walk` under the first parking wording. Dead plants are not drawn at all: one wording gives the owner "a reasonable time" for them, which one picture cannot show. `breaches` gives none, and raises nothing, for a scene that holds one of the four and for a text that is no key, an amendment's or a document a person recorded. The two modules that write a file fail where it gives none.

### The world's file

`server/world/inspections.py` writes `inspections.jsonl` beside `world.json`, from a ninth stream, `random.Random(seed + INSPECTIONS_SEED_OFFSET)` with the offset 8,000,003, so that no draw of the eight before it moves. It reads `world.json`, `documents.jsonl` and `document-facts.jsonl` and changes none. `manage.py build_inspections --dir D` writes it and fails for seed 1 at full scale unless the file has the hash pinned in the code; `make inspections SEED=1 SCALE=full` runs it. It fails, and writes nothing, for a world whose `assoc-001` has fewer than 100 homes or lacks a rule line of one of the three kinds: seed 1 has both at either scale, and nothing loads another seed. The module keeps the rules of the world's code that `server/world/documents.py` states at its head, since the pinned hash rests on them.

The file holds, in this order:

1. **Rule lines for every association**, in key order: `vehicles` for the section the template `rules_parking` wrote; `trash_containers` for the section of `rules_trash`, with a pickup weekday drawn for the association from Monday to Friday; and `lawn` for the section of `declaration_landscaping_of_a_lot`, only where the fact `maintenance_lot_landscaping` is the owner's. An association whose documents hold no such section has no line of that kind. A test holds each line's section to its heading and its text in `documents.jsonl`.
2. **Two rounds of `assoc-001`**, each with one photograph of each of its first hundred homes by label: the home's key, the scene, and the picture's SHA-256 and byte count. A scene's `number` is `house_number` of the home's street. A home's `house` and `garden` are drawn once for the home and are the same in both rounds, so that two pictures of a home show one home; whether a car stands on a clean home's driveway is drawn for each round. Every scene is of drawing 1, by day, with no sign, and not covered but for the two named below. A condition is drawn only where `breaches` names its kind for `assoc-001`'s own wordings on the round's day.
   - **Round 1** is walked on the first day from 2025-02-10 on that is neither the association's pickup weekday nor the day before it. 12 homes show a condition: 5 a lawn, 4 containers, 3 a vehicle. 2 of those 12 show a second condition, of another kind. That is 14 conditions on 12 homes. Every other home is clean, with a car on the driveway of about half.
   - **Round 2** is walked on the first such day from 2025-03-10 on. Of the 14 conditions 8 are gone: both conditions of each of the two homes that had two, and the one condition of four others. 6 are still there, on six homes. 3 homes that were clean in round 1 show a new condition, one of each kind. Of the homes that are clean in both rounds, 2 are covered and 1 shows the number of another home of the association, which differs from its own as a whole number.
3. **What the made-up company did**, as lines of three more types, a finding, a notice and a closing: the 14 findings of round 1, each with an observation from a list of at least four texts for each condition, written for this project, `OBSERVATIONS` of `server/world/inspections.py`; a first notice for each of the 14 violations, dated two days after round 1 with fourteen days to put it right; of round 2, findings on 2 of the six homes where the condition is still there, a second notice for one of those 2, dated two days after round 2 with fourteen days, and closings as put right for 2 of the four homes whose one condition is gone, each naming the home's photograph of round 2. Each notice's line holds the SHA-256 of its letter.

So after a load `assoc-001` holds 2 rounds, 200 photographs, 16 findings, 14 violations, 15 notices and 2 closings: 12 violations are open, each with a notice, and none waits for one. At full scale the file holds 135 rule lines, 50 for vehicles, 50 for trash containers and 35 for the lawn, and a load carries out 370 commands: 135, 2, 200, 16, 15 and 2. Round 2 is left with 4 conditions that are still there and that nobody has recorded yet, 3 new ones, 6 violations whose condition is gone and that are not closed, 2 covered pictures and 1 with another home's number. Those are for a visitor, and for the agent of the second piece. A test holds each of these numbers to the file.

`server/world/inspections_load.py` records every line through the action layer as the system actor, under keys of the form `world:<seed>:<scale>:<command>:<the line's key>`. A photograph's payload takes its SHA-256 and its count from the file, and the bytes come beside the call as a function that draws the scene, so that a replay draws nothing. A notice's payload holds no digest. So every payload of the loader is a function of the file alone, and a second load is a replay whatever a visitor has done. It writes `inspections-report.json`. `manage.py load_inspections --dir D`, and `make load-inspections SEED=1 SCALE=full`. Running it again executes nothing. `manage.py verify_inspections --dir D [--expect-replay]` holds the database to the file: every rule line, round, photograph with its size and its SHA-256, finding, violation, notice, with its sightings and with the SHA-256 of its stored letter, which must be the one the file gives, and closing, and no row more. The file's digest of a letter is worked out by `build_inspections` with `notice_letter` from the world's own files, so the check holds a stored letter to what the world said and not to a remaking from rows a visitor may since have added to. It draws nothing: the database already holds each picture's bytes to its SHA-256.

### What `make check` and the demo run

`scripts/check_inspections.sh` runs after `scripts/check_staff_names.sh` and before the browser tests, and is given no number: it builds the file, which fails unless it is the pinned one, loads it, verifies it, loads it again, which must execute no command, and verifies it with `--expect-replay`. It draws 400 pictures, 200 to write the file and 200 to load it, and is expected to add under two minutes to the gate. The build reports what the script, `make test` and a run of `make check-prod` each gained.

The demo gains two steps after its 66, `build_inspections` and `load_inspections`. The ten tests that hold 66 are brought to 68, with their sums of what a load gains and the lines they count from the end of its output; `load_demo.py` says what `--steps 66` loads; and `docs/hosting/railway.md` gains the number and one line of its walk: under **Inspections** of Taylor Homeowners Association, two rounds, a home's drawn picture, twelve open violations and a letter. The demo's tests run on the small world, where each whole load draws 200 pictures once for each process, since `draw` remembers them.

`scripts/check_prod.sh` gains: `verify_inspections`; a reading in the database that the company holds 2 rounds, 200 photographs, 16 findings, 14 violations, 15 notices and 2 closings and as many rule lines as the file has, and that no violation waits for a notice; and, where it loads the settings as a host's services are given them, that `PHOTOGRAPH_UPLOADS` is false. `web/e2e/smoke.spec.ts`, which runs against both stacks, opens one photograph of the demo, holds its picture to 800 by 600 pixels as the browser decoded it, and holds the page to what the reading's `uploads` says: the button where it is true and the sentence where it is false.

### What the browser file leaves

`web/e2e/inspections.spec.ts` runs with the other files of `web/e2e/` and changes what the script left. After `make check` `assoc-001` holds 3 rounds, 202 photographs of which 1 is withdrawn, 18 findings, 15 violations, 16 notices and 3 closings, with 12 violations open and none waiting for a notice, and one more rule line for vehicles, equal to the one that stood. The file changes these rows of round 2 and no others, each the first by its home's label of its kind in the world's file: the home with the new lawn condition, where it records a finding and makes a notice; the first home whose condition is still there and has no finding, where it records one; and the first home whose one condition is gone and whose violation is open, which it closes. A helper beside it, `web/e2e/inspections-rows.ts`, reads the world's file and names them, and the second piece's counts are worked out from it. No later browser file reads a number of this piece; the `zz-` files that read this page read what cannot have changed, and the file says which rows it changed, as `web/e2e/zz-vendor-choice.ts` does for the vendors.

### Fixture

The tests' fixture gains nothing: its counts stay 57 commands and 59 audit entries. The ten tables join `FENCED_TABLES` with no row for a company, and their references join `SAME_COMPANY_REFERENCES`. Since the shared test then shows nothing of these tables, this piece's own test holds a row of each of the ten for each of two companies and shows that neither company reads the other's.

### What the founder should see

On the hosted copy, or on the laptop after `scripts/check_inspections.sh` alone, as a manager: Taylor Homeowners Association has a tab **Inspections**. **Rounds** lists two, of 100 photographs each, 12 with a finding in February and 2 in March. A home opens to its drawn picture. **Violations** lists 12 open, each with a notice whose cure-by day is marked as overdue on any day of 2026; one opens to its rule, its sightings, its picture and its letter, which prints alone. **Rules** shows three lines, each with its section's own text, and the day the containers are collected. On Work nothing of this piece waits until a finding is recorded on a home that had none, and then one line says so.

## Acceptance Criteria

1. `make check` exits 0 from a clean state with `ANTHROPIC_API_KEY` empty, and leaves the tree unchanged. `make check-prod` exits 0.
2. The ten tables exist, fenced with `FORCE`; the app role cannot `UPDATE`, `DELETE` or `TRUNCATE` any of them, and the owner role is refused by a trigger. Tests show each.
3. A row of `inspection_photograph_image` whose bytes do not have the SHA-256 its row names, or whose `(photograph_id, sha256)` is not a photograph's, is refused by the database.
4. The database refuses a second violation of a home and a kind while one is not closed: one with no closing named, one that names a closing another violation names, one that names a closing of another home, and one that names a closing of another kind. Two transactions that each open a home's first violation of one kind cannot both commit; that test uses two connections and is marked `serial` with its reason.
5. `add_inspection_photograph`, called as the system actor, which alone can add a file the company does not hold, stores a PNG with the width and height read from its bytes, and refuses, with the code named above, a call with no bytes beside it, bytes that differ from the payload, a JPEG, a GIF, an SVG, a text file, a PNG cut off inside its header, a PNG whose first chunk is not `IHDR`, an image 4,097 pixels wide, one of width 0, a home of another association, and a file the home already holds in the round. The same file is taken for a second home, and for the same home once the first was withdrawn. A staff member's file that the company does not hold from the system actor is refused `not_a_world_picture`, a valid PNG among them, and the system actor's is taken.
6. No audit entry and no proposal holds a character of a file sent through `POST /api/inspection-photographs`, after a call that was carried out, one that was refused, one with a `round_id` that is no id, one with no `image_base64`, one whose text is not base64, and one whose body holds the text a second time under a name of its own. A test searches the stored payloads for the first hundred characters of the text.
7. `POST /api/inspection-photographs` gives the same status and body as `/api/commands/<name>` does, and leaves an audit entry of the same command, outcome and code, for a call that is carried out, refused, replayed, and made under a key used for another payload. A body that is not valid, one with no `image_base64` and one whose text is not base64 among them, answers 422 and leaves an entry of the command with the outcome `rejected_invalid` and the payload `{}`.
8. With `PHOTOGRAPH_UPLOADS` false a staff member's call to add a photograph and to withdraw one each end `uploads_off`, and the system actor's is carried out; the settings give false with `HA_PHOTOGRAPH_UPLOADS` unset, true with it `1`, and refuse to start with it `1` under `HA_HTTPS=1`. The page then shows the sentence, no **Add a photograph** and no **Withdraw**.
9. An agent's call of `add_inspection_photograph` ends `denied_permission` at every level. An agent's call of each of the other six ends `proposed` at `suggest` and at `auto`, and `blocked_off` at `off`.
10. The image endpoint answers a photograph's exact bytes with the eight headers above, `nosniff` among them and each held by name, 304 to a request that names its tag, 404 for a photograph of another company and for a withdrawn one, and 401 without a staff session. A PNG whose bytes hold HTML after its last chunk, added by the system actor in the test, is answered as `image/png`.
11. `withdraw_inspection_photograph` refuses with each of its three codes; after it the photograph is in no list and no count, its own reading and its image answer 404, the entry of the Audit log that added it names its home and its day and no target, and it can hold no finding and close no violation.
12. `record_inspection_finding` opens a violation for a home's first finding of a kind, adds a second finding of that kind on another photograph to the same violation, opens a new one after a closing, which names that closing, takes a finding on the same photograph again after a closing as withdrawn, and refuses with each of its five codes. A finding on a photograph of a round walked before a cure is refused where the home's latest violation of the kind is open, where it was withdrawn and where it was put right.
13. `make_violation_notice` stores the letter. For the fixture named under "The letter" the stored letter equals the text written there, character by character, and the second notice equals it with the four differences named. A third test shows a rule whose section an amendment has replaced, a fourth that a notice made after a rule line was recorded again quotes the new line, a fifth that a notice dated before the latest sighting is refused, a sixth that a letter over 40,000 characters is refused with its code and not as a failure, a seventh that a finding recorded between the draft and the command ends `draft_changed` and stores nothing, and an eighth that a staff member's call with no digest ends `draft_changed` while the system actor's is carried out.
14. `close_violation` refuses with each of its six codes, `pickup_day` for the pickup day and for the day before it, and a closed violation takes no notice and no second closing.
15. The draft endpoint returns exactly the letter the command then stores, with its SHA-256, and 409 with the command's own code where the command would refuse. `rule_text` gives the cited section's words, and an amendment's where one stands in its place; the letter, the three readings that show a rule and the finding form show the same words for one rule line, which a test holds.
16. `violation_status` and its SQL fragments agree for every row of a test that holds each of the four statuses, and the Work line counts what the violations list shows under `status=to_notice`.
17. No reading of this piece writes a row. The list of a round's photographs and the list of violations ask the database the same number of times for a page of two as for a page of fifty, and neither reads `inspection_photograph_image`: a test counts the statements and holds their text.
18. `draw` gives the same bytes for the same scene; the digests of three scenes are pinned; `zlib` reads every sample back to 800 by 600 pixels; `pictures.py` calls no compressor, which a test holds by reading the file; and no sample is over 60,000 bytes.
19. `breaches` is held by a table of scenes written out in a test, one at least for each line of the table of wordings, and gives none, raising nothing, for each of the four things never drawn and for a text that is no key.
20. `build_inspections` writes the pinned file; its numbers are those of "The world's file"; every condition it draws is one `breaches` names; `load_inspections` run twice executes nothing the second time and draws nothing the second time; `verify_inspections` passes after each and fails when one row is missing or one letter differs, which a test shows on a copy.
21. The page: every address of the table opens its view and marks its link; the browser's Back returns from an open photograph and an open violation to the list as it stood; every form closes on success and on Cancel and returns the keyboard's place to its button; every code of the table of refusals shows its words.
22. A read-only member and an accountant see every view and no button of this piece.
23. The browser file, as a manager: reads the two rounds' counts against the world's file; opens round 2 and a home the file says shows a new lawn condition; holds the picture to 800 by 600 as decoded; reads the section's text in the form and records a finding there, and finds a new violation under "Needs a notice" and one line on Work; reads the draft letter, makes the notice, opens the letter and holds its text to the draft; records a finding on a home whose condition is still there and finds its violation with two sightings and no new violation; closes a violation as put right with round 2's photograph, with the two pictures side by side; starts a round for 2025-04-07, asks the image endpoint for a picture of round 1 and adds those bytes as a file to the new round for another home, one the helper names that is clean in both rounds, is not covered and has no violation, withdraws that photograph, and adds the same file for the same home again, which the list then shows once; records the vehicles rule line again as it stands; and reads the seven commands' phrases in the Audit log.
24. Under print media a letter's page shows the letter and its photograph and nothing else.
25. At 390 by 844 the round with a photograph open, the violations with one open and its notice form open, and the rules have a document no wider than the window.
26. `web/e2e/zz-look.spec.ts` writes `93` to `101`: the rounds; a round with a photograph open; the finding form with the section's text; the violations; a violation open with the close form and its two pictures; the notice form with its draft; a letter; a letter on paper; and a round at 390 by 844.
27. The counts of the table at the head of this spec hold, each by the test that holds it today, and no such test is made looser.
28. The screens name `<img` in the files of this page and in no other, and a test holds that list.

## Testing Plan

Server tests under `server/inspections/tests/`, each file holding tests that are rolled back or tests that commit and never both: the tables and their triggers; the database's rules of criteria 3 and 4; `image_header` on files written out byte by byte in the test; each command's refusals in the order the spec gives; the bytes beside a call, with a call inside `beside`, outside it, a second call inside the same block, and a function that is not called on a replay; the endpoint against the generic one; the letter; the status rule against its SQL; the readings' counts of statements; the fence, with two companies. Under `server/world/tests/`: the pictures, the wordings, the file, the loader twice, the verify command's failures, the demo's two steps on a copy that holds them and on one where a visitor has recorded a finding, made a notice, closed a violation and recorded a rule line again, each of which must leave the second load a replay. Under `server/work/tests/`: the new kind against its rows, and the seven rules of things, for an entry and for a proposal.

Page tests beside each file of the page, with `stubFetch`: every view from its reading, every form's fields, its refusals and its keys, the alternative text of a picture, the day's mark on a stated day through `readersDay`, and the words of each view against a text written out. The browser file and the photographs as above.

The founder's session, before the merge: every sample picture read; its own deliberate breaks, one at a time, of at least the database's rules, each refusal, the bytes' check, the type read from the bytes, `uploads_off`, the control command, the withdrawal, the letter's paragraphs, the status rule, each line of the table of wordings, and the page's keys; the gate from a clean state; `make check-prod`; the diff against the list below; and every new photograph looked at.

## Files this piece changes

New: `server/inspections/` (`models.py`, `apps.py`, `kinds.py`, `bytes_beside.py`, `image_header.py`, `house_number.py`, `standing.py`, `status.py`, `rules.py`, `letter.py`, `api.py`, `commands/`, `migrations/0001_initial.py`, `tests/`); `server/world/pictures.py`, `sightings.py`, `inspections.py`, `inspections_load.py`, the management commands `build_inspections`, `load_inspections`, `verify_inspections` and `draw_picture_samples`, and their tests; `scripts/check_inspections.sh`; `web/src/pages/Inspections.tsx` and `web/src/pages/inspections/`, with their tests; `web/e2e/inspections.spec.ts` and a helper that names the rows it changed; `docs/progress/m4-7-1-inspections.md`; `docs/decision-logs/0070-m4-7-1-choices.md`.

Changed, and only as stated:

| File | What changes |
|---|---|
| `server/actions/registry.py` | `add_inspection_photograph` in `CONTROL_COMMANDS`, and the comment |
| `server/actions/api.py` | `OPERATIONS_FOR_A_COMMAND` with its one entry, and the branch of `on_validation_error` that records a refused body of such an operation with the payload `{}`; a public name for the function that makes a response's body, if the new endpoint cannot import it as it is. Nothing else of what the file does, and its own tests gain the case |
| `.env.example`, `docker-compose.yml` | `HA_PHOTOGRAPH_UPLOADS` |
| `server/actions/tests/world.py`, `test_agents.py`, `test_registry.py`, `test_permissions.py` | The control command's payload and its place in the lists written out; `SYSTEM_ACTOR_FILES`; the role tables; the counts |
| `server/ledger/tests/test_registry.py` | The tenth package |
| `server/tenancy/tests/test_fence.py` | The two lists |
| `server/documents/tests/test_tables.py` | The two statements that truncate `document` with no `CASCADE` name `inspection_rule`, `inspection_finding` and `violation_notice` as well, after the tables that are there: the first references `document` and the other two reference it, and PostgreSQL refuses a referenced table before it asks a trigger (sign-off rule 10). The build searches the tests for every truncate and every ORM delete of `document`, `unit` and `association` and brings each the same way |
| `server/homeagent/settings.py`, `server/homeagent/api.py` | The app, `PHOTOGRAPH_UPLOADS`, the router |
| `server/audit/things.py` and its tests | The four kinds, the value, the page, the three ids, the seven rules |
| `server/inspections/rules.py` | Also `why_no_finding`, `why_no_notice` and `why_not_to_close`, each the one place its command and its reading ask |
| `server/work/items.py`, `server/work/api.py` and their tests | The kind; in `api.py`, `WorkKind`, `TargetPage`, `_ASSOCIATION_PAGES` and the values of a target's `status` |
| `server/world/tests/loading.py` | `expected_counts` gains the ten tables |
| `server/world/params.py`, `demo.py`, `management/commands/load_demo.py` | The offset; the two steps; what `--steps 66` loads |
| The ten tests named under "Current State" and `server/world/tests/test_hosting_procedure.py` | 68, the sums and the lines counted from the end |
| `docs/hosting/railway.md` | The number of steps and the walk's new line. The one file under `docs/` the build changes beside its own two |
| `scripts/check_prod.sh`, the `Makefile` | The checks; the targets `inspections`, `load-inspections` and `picture-samples`; the script's place in `make check` |
| `web/src/shell/Shell.tsx`, `App.tsx` and `Shell.test.tsx` | The tab, the six routes |
| `web/src/states.ts`, `commands.ts`, `work.ts`, `things.tsx`, `pages/Work.tsx`, `pages/reportCsv.ts`, `styles.css`, `api/commands.typecheck.ts`, and the tests that hold each | As this spec says of each |
| `web/e2e/smoke.spec.ts`, `zz-look.spec.ts`, and the browser file that holds the Audit log's file | The photograph; `93` to `101`; the column |
| `web/e2e/zz-small-window.spec.ts`, `zz-association-in-view.spec.ts`, `zz-navigation.spec.ts`, `web/src/pages/Associations.test.tsx`, `web/src/pages/AuditLog.test.tsx` | The ninth tab, which is now the last; the file's column |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Generated again |

No file under `server/ledger/commands/`, `server/agents/` outside its tests, or `db/` changes, and no package file: this piece adds no dependency. A test that holds an exact list this piece lengthens, and that the table above does not name, is brought to this piece and named in the progress file; no assertion is taken out or made looser.

## Rules for this piece, proposed for `CLAUDE.md` as "Inspection rules"

The founder's session records these at the merge, with the two rows of the targets' table, the script's place in the row `make check` and what the stack is left with, the demo's steps in hosting rule 4, and the new one-rule places in work rule 2.

1. A rule line, a round, a photograph, a withdrawal, a finding, a violation, a notice and a closing are each recorded once and never changed or deleted. A wrong rule line is put right by a later one, a photograph added by mistake by its withdrawal, a wrong finding by closing its violation as withdrawn.
2. A person decides. An agent may propose a rule line, a round, a withdrawal, a finding, a notice and a closing and no more, whatever level is set, and cannot call `add_inspection_photograph` at all.
3. A photograph's bytes stand in no payload: a payload names them by their SHA-256 and their count, they come beside the call through `server/inspections/bytes_beside.py`, and the database holds the stored bytes to the SHA-256 their row names. The endpoint that takes a file has no `payload` object in its body, so the entry of a body it refuses holds `{}`, and no audit entry and no proposal of a call the page makes through it holds a character of a file.
4. What a file is comes from its own bytes: a PNG, at most 1,500,000 bytes and 4,096 pixels a side, read by `server/inspections/image_header.py`. Nothing a request says about a file is believed, no file is answered with a type its bytes did not give, and the image endpoint is the one place that reads a photograph's bytes for a page.
5. A hosted copy takes in no photograph from a person: `PHOTOGRAPH_UPLOADS` is false unless `HA_PHOTOGRAPH_UPLOADS=1`, which the settings refuse under `HA_HTTPS=1`. Where it is true a person can add only a picture the world drew and the company already holds. The world's pictures are drawings made by this project's code, and no photograph of a real place or person is added to the repository, a test or a copy. Before one ever is, four things are settled first: how a photograph's bytes are deleted, what a camera wrote into a file, a size a phone's photograph fits, and that a browser keeps no copy of one (`no-store`).
6. A finding needs a rule in force, and the rule is the cited section's own text in that association's own wording. The words under a kind's name say what the kind is about and are no rule.
7. A home has at most one violation of a kind that is not closed, and the database holds it. A finding of that kind is added to it; a closed violation is never opened again. No finding is taken on a photograph of a round that was not walked after the home's last cure of that kind, whatever the home's latest violation is. A finding whose violation was closed as withdrawn was taken back: it stays, is shown as withdrawn, and counts for nothing but to keep its photograph from being withdrawn.
8. A notice is the letter as it was made. `notice_letter` of `server/inspections/letter.py` is the one place that writes one, from the rule line that stands when the notice is made, whose words `rule_text` gives. A person makes the letter they read: the command is handed the SHA-256 of the draft and refuses another letter. A letter states no fine, no hearing, no law and no consequence, names no person, and is shown as text and never set as HTML. The product sends nothing.
9. A violation's status, a photograph's state and which rule line stands have one rule each, in `server/inspections/status.py` and `standing.py`. Whoever shows or counts one calls it there. Past its day is a mark by the page's own day and no state.
10. No reading and no command of this piece reads a clock. A day is one a person stated or a round's.
11. A drawn picture's bytes are a function of its scene and of `server/world/pictures.py` alone, which calls no compressor. What a version of the drawing draws is never changed once it is on `main`: a copy that holds the old pictures could not be loaded again. A better drawing is a new version.
12. Which condition breaks which wording has one place, `server/world/sightings.py`, and it is the world's reading of the world's own texts. Whoever adds a wording to a template of a rule adds its line there, and what the texts do not settle is never drawn.
13. An `<img>` of the screens has a photograph's own address on this server as its source, its stored width and height, and an alternative text that names the home and the day. The files that may write one are listed in a test.

## Known limits accepted for this piece

- The pictures are drawings. Nothing here shows that the product can hold a real photograph of a home well, beyond its type and its size.
- A photograph over 1,500,000 bytes is refused, and most photographs a phone takes are larger and are JPEG, which this piece does not take. Both are settled with real photographs.
- A withdrawn photograph's bytes stay in the database, where nothing of the product reaches them. That is not deletion. A round started by mistake stays in the list for good: nothing withdraws a round.
- A file that begins as a PNG does and is broken further on is stored and shown as a picture that does not load. A person withdraws it.
- A browser may keep a picture on a shared machine's disk: the answer says `no-cache` and not `no-store`. For drawings that is accepted.
- The person who adds a photograph names its home. A wrong home is caught by a person's eye in this piece; the agent of the second piece reads the number.
- A refused call of any command stores its `payload` object as it came, up to about 2 MiB, on a hosted copy too. That is so today for every command and is not made worse by this piece's endpoint, whose body has no payload; a caller who writes a file into the payload of `/api/commands/<name>` by hand stores it as any other text can be stored. A limit on what a refused call keeps is the action layer's and is put to the founder as a piece of its own.
- The product does not record that a notice was sent, to whom or how, and a notice names no owner. A home that changed hands gets the same letter. The letter gives no way to reach the management company but its name.
- A notice is not checked against any law, any state's notice periods or the association's own steps before a fine. It quotes the rule as it stands when the notice is made, also where an amendment took effect after the day of the sighting.
- A finding is taken back only with its whole violation, by closing that as withdrawn; one wrong sighting among several right ones stays. The finding and its photograph stay, shown as they were recorded.
- A draft is bound to its letter by a digest, so a person never makes a letter they did not read; what changed since the draft is not said, and the person reads the new draft whole.
- A cure is a photograph. A person cannot close a violation as put right without a later photograph of the home; "Withdrawn" with a reason is the way where there is none. For trash containers a photograph taken on the pickup day or the day before it cannot show it.
- The list of homes in the form is one list of all the association's homes, 272 for the demo's.
- On a hosted copy no visitor can add a photograph, so that form is seen only on the laptop.
- A person can add no new picture in this piece, on any copy: only one the world drew and the company holds. A round a person starts can hold only such copies, which show what they showed when they were drawn, under the new round's day. So a person cannot bring a later picture of their own to close a violation. Taking in a picture that is new comes with real photographs, and with the four things inspection rule 5 names.
- The world's `violation_observed` events are not used.

## Rollback Plan

The piece is one merge commit of `main`. Reverting it takes the code and the page away and leaves the ten tables and their rows on a copy that has migrated, as every revert does; nothing else reads them. The migration is never taken back on a hosted copy (inbox rule 10). On the builder's development database it is applied, taken back and applied again once, with the rows of `document`, `unit`, `audit_entry`, `proposal` and `command_result` hashed at the three points.

## Effort Estimate

An estimate, not a measurement. A human team: five weeks. Coding agents: one build of about one and a half times the lender questionnaire piece, most of it the page and the pictures.

## Out of Scope

- Any model call, any agent, any golden set and any eval: the second piece.
- An owner's view of a notice and an owner's own photograph.
- Rule lines proposed from the documents by an agent.
- Fines, hearings, a second step that differs from a first, and anything posted to an owner's ledger.
- Recording that a notice was sent.
- Applications to change a home's outside, and with them paint and fences.
- Reading a home from a place, a map, or a video.
- JPEG, making a photograph smaller, turning it, reading what a camera wrote into it, and deleting a photograph's bytes.
- A limit on what a refused call of a command stores.
- Reports raised by a neighbour, and the world's `violation_observed` events.

## Related

- `docs/decision-logs/0069-inspections-and-agent-seven.md`: why this piece, and the order of what follows.
- `docs/specs/m4-7-2-photograph-reading.md`: the agent.
- `docs/specs/m2-1-governing-documents.md`: the documents a rule line cites.
- `docs/specs/r1-who-checked-and-what-was-sent.md`: the pattern of a record that the product sent nothing.
- `docs/specs/w1-when-it-is-due.md`: the mark of what is overdue.

## Settled at the merge

Settled by the founder's session on 2026-11-30, when the piece was merged. The text above stands as it was written; where it differs, this stands.

1. **Built alone.** Nothing was joined at the merge: the branch was cut from `main` at `1279d26` and `main` did not move while it was built. With this piece `main` holds 63 registered commands and 67 names in the table of phrases, ten command packages, ten control commands, eight kinds of work, nine tabs of an association and 30 routes, 57 commands and 59 audit entries of the fixture for each company, 68 steps of the demo, and 99 photographs by `zz-look.spec.ts`, `93` to `101` this piece's; 2,964 server tests, 1,184 tests of the screens in 72 files, and 107 browser tests beside the close desk's one and the inbox's one.
2. **The drawings were agreed before anything was pinned.** The build was made in two parts. After the first, the drawing module and its 33 samples, the founder's session looked at every sample and the founder agreed to them as drawn at `1d403e7`. Before the world's file and the three digests were pinned, the samples were drawn again and each of the 35 files was byte for byte the one the founder had looked at. `server/world/pictures.py` has no commit after `1d403e7`.
3. **"Fixture" was wrong on one point, and three tests give their company the rows themselves.** The section says every existing test passes with the fixture unchanged. Three tests on `main` held that every fenced table has a row for the fixture's company: `server/actions/tests/test_api.py::test_cross_company_commands`, `server/ledger/tests/test_registry.py::test_cross_company_ledger_commands` and `server/packets/tests/test_commands.py::test_making_a_packet_changes_no_books`. The founder's session settled it while the build ran: the fixture gains nothing, as the section says, and each of the three calls `one_of_each` of `server/inspections/tests/raw_rows.py` before its first count. No assertion of the three changed. Inspection rule 14 of `CLAUDE.md` says so for whoever writes such a test next.
4. **Two files outside the table were changed, on the founder's session's word, given while the build ran.** `server/packets/tests/test_commands.py`, for the call of item 3. And `server/homeagent/tests/test_settings.py`: its fixture `hosted` builds the environment a hosted copy's settings load under, and gains one line that takes `HA_PHOTOGRAPH_UPLOADS` out beside the three things `HA_HTTPS=1` refused before; no assertion changed there either. The table's row for `server/documents/tests/test_tables.py` names three tables; the two statements name four, `violation_notice_sighting` as well, since it references two of the three.
5. **Four loads of `server/signoffs/tests/test_demo.py` no longer run under `--expect-replay`.** Each is the whole list on a copy that holds the first 64 steps, and the list's last step now writes a report and executes its commands on such a copy. Each load is held to an exact sum in the flag's place, and a new test, `server/world/tests/test_inspections_demo.py::test_all_68_steps_under_expect_replay_execute_nothing_and_draw_no_picture`, runs the whole list under the flag on a copy that holds all 68 steps. The founder's session accepted it on that condition.
6. **Existing tests that were brought beyond a count or a list.** Six tests of `server/work/tests/` that hold every kind of work and an entry of every command gained a violation that waits in the world they build and a call of each of the seven commands. `web/e2e/zz-names-and-records.spec.ts` takes the kind of rule out of the names it compares, since the log's file has a column for it, and gained an assertion on that column. The founder's session read every removed line of the 45 existing test files the piece changed: the 42 that assert are counts and positions that moved, and none is looser.
7. **Where the build is not this spec's words**, each said in `docs/progress/m4-7-1-inspections.md` with its item of decision log `0070`, and each stands. `letter_sha256` is 64 lower-case hexadecimal characters or none, and another text is not valid rather than `draft_changed`. A digest the system actor does hand in is held as a person's is. A later photograph of reading 8 holds `round_id`, `width` and `height` as well. The entry an approval's own execution writes for `record_inspection_finding` names the photograph in its round, and the approval's own entry names the violation. A violation and its own closing written in one raw statement are accepted by the database; a home's count of violations that are not closed is unchanged, a test shows it, and no command writes such a statement. Of the three body limits of the endpoint that takes a file, two are answered 400 before anything of the command runs and leave no audit entry. A 304 of the image states no type.
8. **Two faults showed only in a browser and were repaired in the style sheet.** At 1440 by 960 the violations' table was wider than its card beside an open violation, and at 390 by 844 the last of the nine tabs could not be brought wholly into view. Look rule 4 of `CLAUDE.md` and the look spec say what holds now.
9. **Left as found, each known.** A violation's pane holds the pane's own link **Close** and the button **Close** that opens the closing form, as the section "The page" words it; inspection rule 17 asks whoever next changes the pane to give the button words of its own. `breaches` of `server/world/sightings.py` does not read whether a scene is covered; the world's file covers only homes that are clean in both rounds, which a test holds, and the second piece says what a covered picture with a condition is read as. No test holds that nothing is sent: no code of the piece sends. Chromium alone was tried.
10. **The commits.** Twenty-one on `1279d26`. Their order is not the brief's in two places: the table of wordings was committed before the page, and the tests of the app after the code of the readings. The gates ran on the branch's head, `45e265d`, twice, the build's and the founder's session's own, each exit 0; the two commits after `328e83e` change the progress file alone. The founder's session made sixteen deliberate breaks of its own on that head, one at a time, and a test caught each for the reason meant.
11. **The amendments to the look spec** were made on 2026-11-30 and carry that day: an `<img>` of a photograph, the Inspections page in a small and a wide window and a letter on paper, and the photographs `93` to `101`.
12. **Text for `CLAUDE.md` beyond what this spec proposed.** Inspection rules 14 to 17, on the tables this piece references and the fixture, on the loader, the check and the migration taken back, on the rows the browser file changes for good, and on the two controls of a violation's pane; the end of rule 12, on a covered picture; a sentence of look rule 4 on the pixel after the last tab; and the sentence of work rule 2 on the violations that wait. `docs/hosting/railway.md` gained the piece's steps at the two places that tell of each piece's.
