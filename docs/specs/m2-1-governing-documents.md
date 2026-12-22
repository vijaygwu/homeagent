# M2 piece 1: governing documents, version 1

Parent: `docs/specs/m1-ledger.md`, for the conventions all pieces share, including its "Fourth slice". Branch: `m2-1-governing-documents`, cut from the commit of `main` that holds this spec, the parent's "Fourth slice" and `docs/decision-logs/0029`. Depends on M3 piece 1 and M1 child 8 merged, which they are. It does not depend on `m1-9-year-end` or on `m3-2-board-packet`, which are built at the same time, and uses nothing from either.

The founder's session makes the worktree and its `.env`, with a Compose project name and three ports of its own. Do not change them, and never run a Compose command against another project: `make check` wipes the database of the project it runs in.

## Context

Every association is run by its own written rules: a declaration, bylaws, rules and regulations, and beside them an insurance policy and a reserve study. Four of the plan's agents answer from those papers and must cite them: inbox triage (agent 2), the homeowner assistant (agent 3), the lender questionnaire (agent 6) and onboarding (agent 10). Today the made-up world has no such paper, and the product has nowhere to keep one.

This piece gives each of the world's associations a set of documents that differ from one association to the next, with an answer key that says where each fact is written. It adds two tables that hold a document as numbered sections, one command that records a document, and one staff page to read and search them. It calls no model. The agents come later; this is what they will read, and what their golden sets will be cut from.

## Current State

Verified 2026-11-26 on the code of `main` at `f31ed3b`, to be re-read before starting:

- `world.json` holds, for seed 1 at full scale, 50 associations (25 `hoa`, 15 `condo`, 10 `townhome`; 20 in FL, 15 in TX, 15 in CA), 4,878 units, and from 3 to 7 board seats per association. Each association has `name`, `city`, `state`, `kind`, `assessment_frequency`, `fiscal_year_start_month`, `assessment_cents_2025`, `reserve_cents_2025`, `opening_reserve_cash_cents` and more. The two assessment figures are monthly whatever the billing frequency. It holds `seed` and `scale`. It holds no document and no rule.
- The generator draws from three streams, and the invoice golden set from a fourth: `random.Random(seed + MAIL_SEED_OFFSET)` with `MAIL_SEED_OFFSET = 3_000_003` (`server/world/params.py:228`). `server/world/mail.py` shows the pattern this piece follows: a module of the world that reads `world.json`, writes a file of its own beside it, changes nothing else, and pins the file's SHA-256 for seed 1 at full scale (`GOLDEN_SHA256`, `server/world/mail.py:34`). Its rules are the world's: integer arithmetic only, no random call but `randrange`, no set, no clock.
- Templates of the world's texts are files under `server/world/templates/`.
- The loader (`server/world/loader.py`) creates the company through commands as the system actor, with an idempotency key built from the world's seed and scale, the command and the entity's key, and writes `id-map.json`, which maps each association's key to its id.
- A command's payload is kept in `audit_entry.payload` and its result in `command_result.result`. A payload with a NUL character makes any command raise, because the refused payload is itself written to the audit log and `jsonb` cannot hold that character (`docs/decision-logs/0025-m4-agent-1-choices.md`, item 12). That is a known limit of the action layer, and this piece neither fixes it nor tests it. A request body may be up to 2 MB (`DATA_UPLOAD_MAX_MEMORY_SIZE`, `server/homeagent/settings.py:87`); a larger one is refused before the action layer sees it and leaves no audit entry. Every payload string is stripped of surrounding white space (`str_strip_whitespace`, `server/actions/registry.py:194`), and `server/actions/tests/test_payloads.py:41` requires it of every registered payload. **Mended on 2026-12-22:** such a call is refused as `rejected_invalid`, `validation_error`, with one audit entry (`docs/decision-logs/0089-a-nul-character-is-refused.md`).
- The registry test allows commands from four packages: `actions.commands.`, `ledger.commands.`, `agents.commands.` and `portal.commands.` (`server/ledger/tests/test_registry.py:122`).
- The associations page shows two cells of links in each row: "Ledger" (`Trial balance · Bills · Bank · Statements`) and "People" (`Owners`), the fifth and sixth cells (`web/src/pages/Associations.tsx:64`). `web/src/pages/Bank.test.tsx:520` lists a row's links one by one.
- `make check` runs three scripts after `make test` and then the browser tests, one file at a time in name order (`Makefile:33`).
- Postgres 18 has full-text search built in (`to_tsvector`, `websearch_to_tsquery`, `ts_rank`, `ts_headline`). Nothing uses it yet.

## Decisions made by the founder on 2026-11-26

| Decision | Choice |
|---|---|
| What is delivered | Written documents for every association of the world, saved in the database, with a staff page to read and search them. Not files alone, and not yet in the owner portal. |
| Which documents | A declaration, bylaws, rules and regulations, an insurance summary and a reserve study summary for each association, and an amendment for some. |
| How it is built | In its own worktree, at the same time as year end and the board packet. |

Design decisions that follow. The reasons are in `docs/decision-logs/0029`:

| Area | Decision |
|---|---|
| What a document is | A title, a kind, a date and numbered sections of plain text. No file, no PDF, no formatting. A section is what an agent will cite and what a link on the page points at. |
| Changing one | Never. A document is recorded once. A change to the rules is another document, an amendment, that names the one it amends. |
| Who records | An admin or a manager. An agent may propose a document and no more, whatever level is set: these papers are what every later answer is checked against, so a person puts them in. |
| The world's documents | Worked out by a new module from `world.json` and a stream of its own. `world.json`, `events.jsonl`, the generator and every pinned hash stay as they are. |
| The answer key | A second file that gives each association's facts and, for each, the document and section that states it and the words it is stated in. Some facts are stated nowhere, on purpose: an agent must be able to say "not found". Some are changed by an amendment: an agent must cite the amendment and not the original. |
| The text | Written for this project from general knowledge of what such papers cover. Nothing is copied or adapted from a real association's document, a statute or a vendor's sample, and no statute is cited by number. The documents are made up and are not legal texts. |
| Search | Postgres full-text search, worked out when asked, over one association's sections. An association has about sixty sections, so no index and no stored search column. |
| Loading | A step of its own after `load_world`, as adopting the budget is a step of its own. `load_world` and its counts do not change. |

## Proposed Change

A module of the world and two files, two tables, one command, three read endpoints, one page, a loading step with its check, and one script in the gate.

### The world's documents

`server/world/documents.py`, with `DOCUMENTS_SEED_OFFSET = 4_000_003` added to `server/world/params.py`. It keeps the world's rules: integer arithmetic only, no random call but `randrange`, no set, no clock, and one stream, `random.Random(seed + DOCUMENTS_SEED_OFFSET)`. It reads `world.json` and imports nothing from `ledger`, `actions`, `documents` or `django`, and from `world.generator` only `dump_line` and the names of the world's files: it finds its own folder of templates.

**The draws.** First, for each association in key order, it takes the 45 draws of the table below, in the table's order: 45 for the first association, then 45 for the second, and so on. Only when every association has its 45 does it take the wording draws described under "The text", again association by association in key order. So no association's facts depend on how many sections there are, and a section added later moves no fact. Every draw is taken for every association, whatever its kind and whether or not the result is used. "One of" means `values[randrange(len(values))]`.

| # | Draw | Drawn as | What it gives, and where that is stated |
|---|---|---|---|
| 1 | `year_built` | `1975 + randrange(45)` | The fact of that name. Declaration, The Property |
| 2 | `late_fee_grace_days` | one of 10, 15, 30 | The fact. Declaration, Assessments |
| 3 | `late_fee` | one of: 25.00 flat, 35.00 flat, 50.00 flat, 5 percent of the overdue amount, 10 percent | The fact. Declaration, Assessments |
| 4 | `overdue_interest_percent` | one of 0, 6, 10, 12, 18 a year; 0 is written as no interest being charged | The fact. Declaration, Assessments |
| 5 | `pet_limit` | one of none, 2, 2, 3, 4 | The fact. Rules, Pets |
| 6 | `pet_weight_limit_lbs` | one of none, none, 25, 40, 75 | The fact. Rules, Pets |
| 7 | `rental_cap_percent` | one of none, none, 10, 15, 20, 25 | The fact. Declaration, Use Restrictions |
| 8 | `minimum_lease_months` | one of none, 6, 12, 12 | The fact. Declaration, Use Restrictions |
| 9 | `short_term_rentals` | one of `prohibited`, `prohibited`, `allowed`, none. When `minimum_lease_months` is not none, as drawn or as an amendment leaves it, the fact is `prohibited` whatever was drawn | The fact. Declaration, Use Restrictions |
| 10 | `quorum_percent` | one of 10, 20, 25, 30, 51 | The fact. Bylaws, Meetings of Owners |
| 11 | `annual_meeting_month` | `1 + randrange(12)` | The fact. Bylaws, Meetings of Owners |
| 12 | `meeting_notice_days` | one of 10, 14, 21, 30 | The fact. Bylaws, Meetings of Owners |
| 13 | `board_term_years` | one of 1, 2, 3 | The fact. Bylaws, Board of Directors |
| 14 | `amendment_vote_percent` | one of 51, 67, 75 | The fact. Declaration, Amendment |
| 15 | `special_assessment_board_limit_percent` | one of 5, 10, 20: the share of the year's budget the board may levy without a vote of the owners | The fact. Declaration, Assessments |
| 16 | `architectural_response_days` | one of 30, 45, 60 | The fact. Declaration, Architectural Control |
| 17 | `architectural_no_response` | one of `approved`, `denied`: what a request is taken to be when no answer comes in time | The fact. Declaration, Architectural Control |
| 18 | `fine_first_cents` | one of 2500, 5000, 10000 | Three facts: `fine_first_cents`, `fine_second_cents`, which is twice the first, and `fine_later_cents`, four times the first. Rules, Fines |
| 19 | `hearing_notice_days` | one of 10, 14 | The fact. Rules, Fines |
| 20 | `windows_and_doors` | one of `association`, `owner` | No fact of its own. See "Kinds" |
| 21 | `balconies_and_patios` | one of `association`, `owner` | No fact of its own. See "Kinds" |
| 22 | `roofs` | one of `association`, `owner` | No fact of its own. See "Kinds" |
| 23 | `property_coverage_cents` | with `d` as `randrange(20,000,001)`: `units × (15,000,000 + d)` for a `condo` or a `townhome`, and `(units × (15,000,000 + d)) // 10` for an `hoa`, the whole product divided and rounded down | The fact. Insurance summary, Property |
| 24 | `property_deductible_cents` | one of 500,000, 1,000,000, 2,500,000, 5,000,000 | The fact. Insurance summary, Property |
| 25 | `liability_coverage_cents` | one of 100,000,000, 200,000,000 | The fact. Insurance summary, Liability |
| 26 | `fidelity_months` | one of 3, 6 | The fact `fidelity_coverage_cents`: `opening_reserve_cash_cents + months × units × assessment_cents_2025`, rounded up to a whole 10,000 dollars. Insurance summary, Fidelity |
| 27 | `flood_zone` | `randrange(100) < 30` | The fact, true or false. Insurance summary, Flood |
| 28 | `insurer` | one of Alderwick, Brambleton, Corvane, Dunmere, Elmhollow, Fenwright, Garrowby, Halvering; then one of Casualty, Indemnity, Assurance, Surety, Property, General; then "Mutual": two draws, giving a name such as "Fenwright Assurance Mutual" | The fact. Insurance summary, Insurer |
| 29 | `policy_renewal_month` | `1 + randrange(12)` | The fact `policy_expires`: the first day of that month in 2027. Insurance summary, Insurer |
| 30 | `reserve_study_year` | `2021 + randrange(4)` | The fact. Reserve study, The Study |
| 31 | `percent_funded` | `35 + randrange(61)` | The fact. Reserve study, Funding |
| 32 | `recommended_contribution_percent` | `90 + randrange(41)` | The fact `recommended_annual_contribution_cents`: `units × reserve_cents_2025 × 12 × percent // 100`. Reserve study, Funding |
| 33 | the components | for each of `roofing`, `painting` and `paving`, in that order: `1 + randrange(25)`, then units × (base + randrange(span)), with base and span 300,000 and 500,001 for roofing, 60,000 and 120,001 for painting, 80,000 and 200,001 for paving: six draws | Six facts: `roofing_remaining_life_years`, `roofing_replacement_cost_cents` and the same two for `painting` and `paving`. Reserve study, a section for each component |
| 34 | `commercial_space_percent` | one of 0, 0, 0, 5, 10, 20 for a `condo`; 0 for the others, with the draw still taken | The fact. Declaration, The Property |
| 35 | `pending_litigation` | `randrange(100) < 12` | The fact, true or false. Stated nowhere |
| 36 | `developer_turnover_year` | `year_built + 1 + randrange(4)` | The fact. Stated nowhere |
| 37 | `amended` | `randrange(100) < 30` | The amendment, below |
| 38 | `amended_fact` | one of `rental_cap_percent`, `late_fee`, `minimum_lease_months`, `quorum_percent` | The amendment |
| 39 | `amended_year` | `max(2015 + randrange(9), year_built + 2)`: one draw | The amendment |

**The facts.** The answer key holds the same 57 facts for every association:

- 34 from the draws: the 16 facts named by rows 1 to 17 other than row 3, `late_fee` from row 3, the three fines of row 18, `hearing_notice_days`, and from rows 23 to 36 `property_coverage_cents`, `property_deductible_cents`, `liability_coverage_cents`, `fidelity_coverage_cents`, `flood_zone`, `insurer`, `policy_expires`, `reserve_study_year`, `percent_funded`, `recommended_annual_contribution_cents`, `commercial_space_percent`, `pending_litigation` and `developer_turnover_year`.
- The six facts of the components.
- Nine maintenance facts, under "Kinds".
- Eight taken from `world.json`: `name`, `city`, `state` and `kind`, which are written in many places (see rule 7), `unit_count` (Declaration, The Property), `assessment_frequency`, with the rule that an assessment is due on the first day of its period (Declaration, Assessments), `fiscal_year_start_month` (Bylaws, Fiscal Matters), and `board_size`, the number of the association's board seats (Bylaws, Board of Directors).

**Kinds.** What the kind of association decides, with no draw:

- Maintenance. Nine facts, each `association` or `owner`: `maintenance_roofs`, `maintenance_exterior_walls`, `maintenance_windows_and_doors`, `maintenance_balconies_and_patios`, `maintenance_plumbing_within_a_home`, `maintenance_plumbing_serving_several_homes`, `maintenance_heating_and_cooling`, `maintenance_lot_landscaping` and `maintenance_common_areas`. Each is stated in a section of its own in Declaration, Maintenance. In an `hoa` the owner has every part but the common areas, and rows 20 to 22 are not used. In a `condo` the association has roofs, exterior walls, plumbing serving several homes, lot landscaping and common areas, the owner plumbing within a home and heating and cooling, and rows 20 and 21 decide windows and doors and balconies and patios; row 22 is not used. In a `townhome` it is as in a `condo`, except that row 22 decides roofs and the owner has lot landscaping.
- The declaration's title: "Declaration of Condominium of" the name for a `condo`, "Declaration of Covenants, Conditions and Restrictions of" the name for the others. The association's name itself tells its kind: every name of the world holds "Homeowners Association", "Condominiums" or "Townhomes" (`KIND_SUFFIX`, `server/world/params.py:84`).
- The rules have a section on moving in and out for a `condo` only.

**A value of none.** Five facts can be none: `pet_limit`, `pet_weight_limit_lbs`, `rental_cap_percent`, `minimum_lease_months` and `short_term_rentals`. The documents then give no figure or rule for it. The section that deals with the subject still exists, and about that subject it says only that this document sets no rule on it, which stays true of a section an amendment later replaces. It never says that the thing is allowed, unlimited or free: none of "no limit", "unlimited", "any number", "allowed", "permitted" and "free to" is found in a `speaks_of` section, whatever the letter case. The key gives such a fact the value null and no source, and names that section under `speaks_of`, so that an answer of "the documents set no rule" can point at where one looked. A fact with a value has a `speaks_of` of null.

**Stated nowhere.** `pending_litigation` and `developer_turnover_year` have no source and no `speaks_of`, and none of "litigation", "lawsuit", "lawsuits", "turnover" and "turned over" is found in a title, heading or body of the association's documents, whatever the letter case. In the key, a value with no source and no `speaks_of` means that the right answer is "the documents do not say", and the value is what a person who knew would say.

**An amendment.** When row 37 says so, the association has a sixth document, "First Amendment to" the title of the declaration, or of the bylaws when the fact is `quorum_percent`, dated the first of January of `amended_year`. It has one section, with the number and the heading of the section it replaces, which says that the section of that number is replaced and states the new value: it holds the new value's clause and no clause of any other value of that fact. The section of the base document that stated the fact keeps what was drawn; every other section of the base document is written from the facts' final values, so a declaration whose amendment adds a minimum lease already says that short-term rentals are prohibited. The fact's value is the next value of its table after the drawn one that is neither none nor equal to the drawn one, going round to the start: so an amendment always states a value, and an amendment to a drawn none adds a rule where there was none. The fact's only source is the amendment's section, and the base section is listed under `superseded` with the drawn value, which may be null. Each of the four facts an amendment can change is stated in a section that states no other fact.

**Where a fact is written.** One function of the module, `fact_text(name, value)`, gives the clause a fact's value is written with: a run of words that names its subject and its value, such as "a grace period of 15 days" for `late_fee_grace_days` and never the bare "15 days". The templates use it, and the key carries it, so that a test, a browser test and later a grader of an agent's answer can each find a fact in its section. The wording of the clauses is the builder's, within these rules:

1. Two values of one fact give two clauses, and neither is found in the other.
2. No clause of one fact is found in a clause of another fact, for any values the two can take. For a fact drawn from a range this is checked for every value it takes in the six folders of D1-2.
3. A clause is found in a text where it stands with no letter or digit straight before it or after it. "Found" means that everywhere in this spec.
4. Every stated fact but `name`, `city`, `state` and `kind` has exactly one source. The clause of a stated fact is in the body of the section the key names as its source, and in no other section of that association's documents, apart from a section the key lists as superseded.
5. A fact that is true or false, or one of a few words, has a clause for each value that names its subject, such as the short-term rentals or the flood zone.
6. Looking for a clause is exact, letter case included.
7. `name`, `city`, `state` and `kind` are written in many places. Their `text` is the name, the city, the state's full name, and for `kind` the words of the name that tell it, "Homeowners Association", "Condominiums" or "Townhomes". Their `sources` list every section of the association's documents in which that text is found, in document order, but not a section the key lists as superseded for any fact: it is no longer in force and must not count as a place to cite. Rules 1, 2, 4 and 10 do not apply to them. The Property has a section that holds all four. For the other four facts taken from `world.json`, the values rule 2 is checked for are those of the associations of the six folders.
8. The two facts stated nowhere have no clause, and a value of none has none: `fact_text` raises `ValueError` for either.
9. Apart from clauses, no body holds a digit: every digit of a body lies inside a clause the key gives for that section, as a source's or a superseded entry's `text`, or inside the association's name, or, in an amendment, inside the number of the section it replaces. The same holds for a number written in words: none of these is found in a body, whatever the letter case, outside such a clause: two, three, four, five, six, seven, eight, nine, ten, eleven, twelve, thirteen, fourteen, fifteen, sixteen, seventeen, eighteen, nineteen, twenty, thirty, forty, fifty, sixty, seventy, eighty, ninety, hundred, thousand, half, third, quarter, twice, double, percent. A section that states no fact is written without figures, and no section restates in other words a fact the key places elsewhere. That last part is a rule for whoever writes the templates; no test can see a paraphrase, and none is asked for.
10. A fact whose value is a word and not a figure could be restated without its clause. So each such fact has a subject phrase, fixed here, that is found, whatever the letter case, in no body outside the fact's source section, its `speaks_of` section and a section superseded for it: "roofs", "exterior walls", "windows and doors", "balconies and patios", "plumbing within a home", "plumbing serving several homes", "heating and cooling", "landscaping of a lot" and "upkeep of the common areas" for the nine maintenance facts in their order; "assessments are due" for `assessment_frequency`; "short-term" for `short_term_rentals`; "fails to answer" for `architectural_no_response`; "flood" for `flood_zone`; "annual meeting" for `annual_meeting_month`; "fiscal year" for `fiscal_year_start_month`; "interest" for `overdue_interest_percent`, whose value can be written with no figure; "number of pets" for `pet_limit`; "weight" for `pet_weight_limit_lbs`; "homes that may be leased" for `rental_cap_percent`; "term of a lease" for `minimum_lease_months`; and for `insurer` the insurer's name. Each phrase is found in the body of its fact's source section, or of its `speaks_of` section when the fact is none, so that the section really is about the subject. A month is written by its English name.
11. A fact is stated by the body of a section and by nothing else. A document's title and its date are not sources, though the declaration's date falls in `year_built`, the reserve study's in `reserve_study_year` and the insurance summary's in the month the policy renews.

**The documents.** Each association has five, in this order, and the amendment last. This is also the order of the six kinds everywhere in this spec.

| Kind | Title | Sections |
|---|---|---|
| `declaration` | as above | Numbered `article.section`. Articles: 1 Definitions, 2 The Property, 3 Membership and Voting, 4 Assessments, 5 Maintenance, 6 Use Restrictions, 7 Architectural Control, 8 Insurance, 9 Enforcement, 10 Amendment, 11 General Provisions |
| `bylaws` | "Bylaws of" the name | Numbered `article.section`. Articles: 1 Name and Offices, 2 Meetings of Owners, 3 Board of Directors, 4 Officers, 5 Fiscal Matters, 6 Records, 7 Amendment |
| `rules` | "Rules and Regulations of" the name | Numbered 1 upward: Pets, Parking, Trash, Quiet Hours, Pool, Leasing, Architectural Requests, Fines, and Moving for a `condo` |
| `insurance_summary` | "Summary of Insurance of" the name | Numbered 1 upward: Insurer, Property, Liability, Fidelity, Flood, Owners' Own Insurance |
| `reserve_study` | "Reserve Study Summary of" the name | Numbered 1 upward: The Study, Roofing, Painting, Paving, Funding |
| `amendment` | as above | One section, with the number and heading of the section it replaces |

In a declaration and in bylaws, a section's heading is its article's name, a colon, a space and the section's own subject, such as "Assessments: Late Fees", and the part of its number before the dot is the article's number. In the other kinds each heading of the table is exactly one section, numbered by its place there, so that Pets is `1` and Fines `8` in every association's rules. Those three kinds have exactly the sections of the table; only a declaration and bylaws may have more, inside their articles. Every article has at least one section, and every stated fact a section in the article or under the heading the table of draws names for it. A document may have more sections than that; none of them states a fact of the key. A section's number holds letters, digits and dots only. An association has about sixty sections.

The declaration is dated the first of January of `year_built`, the bylaws the same day, the rules the first of January of `year_built + 1`, the insurance summary the first day of `policy_renewal_month` in 2026, and the reserve study the first of July of `reserve_study_year`.

**The text.** Each section's text is rendered from a template file under `server/world/templates/documents/`. A template holds one to three wordings of its section: every section of a declaration has three, and every section of bylaws and of rules at least two. The module holds one fixed list of every section any association can have, in document order, with the Moving section and, as one entry whichever fact is amended, the amendment's section among them. The amendment's entry has at least two wordings. In the wording draws an association takes one draw for each entry of that list, `randrange(3)`, and gets the wording at that number modulo the section's number of wordings. A section the association does not have still takes its draw. A section is short, plain English: at most 1,200 characters, in ASCII, with no white space before or after it, and without the markers `[[` and `]]`. Money is written like `$1,250.00`, a share like `20 percent`, a count of days like `15 days`, always inside a fact's clause.

No real person, company, insurer, street address, phone number or statute appears. An email address, if any, ends in `@example.com`.

**The files.** `write_documents(folder)` reads `world.json` there and writes two files beside it, ASCII, one JSON object per line, keys sorted, as `dump_line` writes:

- `documents.jsonl`, one line per document, in association order and then the order above: `{"key", "association", "kind", "title", "effective_date", "amends", "sections": [{"number", "heading", "body"}]}`. `key` is the association's key, a colon and the kind, such as `assoc-001:declaration`. `amends` is the key of the amended document, or null, and `effective_date` is `YYYY-MM-DD`.
- `document-facts.jsonl`, one line per association: `{"association", "draws", "amendment", "facts": {name: {"value", "sources", "superseded", "speaks_of", "also_supported_by"}}}`. `draws` is the list of the 45 numbers `randrange` gave for the table, in order, so that every fact can be worked out again from `world.json` and this list by someone who has not read the module. `sources` is a list of `{"document", "section", "text"}`: a document's key, a section's number and the fact's clause. A fact with no source has `[]`, and so has `superseded` for a fact no amendment changed. `superseded` is a list of `{"document", "section", "value", "text"}`, where `text` is the old value's clause, or null when the old value is none. `speaks_of` is `{"document", "section"}` or null. `also_supported_by` is a list of `{"document", "section"}` and is empty but for one fact: when a minimum lease stands, `short_term_rentals` lists there the source section of `minimum_lease_months`, since a lease of months already rules a short stay out, and an answer that cites it is right too. `amendment` is null, or `{"fact", "year", "document"}` with the amendment's key.

A value in the key is written like this: a count, a year, a month's number, a percent and an amount of cents as a whole number; `late_fee` as `{"kind": "flat", "cents": 2500}` or `{"kind": "percent", "percent": 5}`; a maintenance fact, `architectural_no_response`, `short_term_rentals`, `kind`, `assessment_frequency`, `name`, `city`, `state` and `insurer` as a string; `flood_zone` and `pending_litigation` as true or false; `policy_expires` as `YYYY-MM-DD`; none as null, which means that the documents set no rule. An answer about a none fact is right by its value; `speaks_of` is one place such an answer may fairly point at, and not the only one. A citation is always a document and a section of it: an answer that leans on a document's title or date is judged by its value alone. The key has no field for that. The facts a title or a date also gives are fixed: `name` and `kind` by every title, `year_built` by the date of the declaration and of the bylaws, `reserve_study_year` by the reserve study's date, and the month of `policy_expires` by the insurance summary's.

The module pins the SHA-256 of both files for seed 1 at full scale, as `mail.py` pins the golden set's, and `manage.py build_documents --dir D` writes the two files and exits 1 when the folder holds seed 1 at full scale and either hash differs. With no `world.json` in the folder it exits 1 with one line that names it, and writes nothing. It also removes `documents-report.json` from the folder, which a new pair of files makes stale. The builder writes the two hashes into the module once the criteria below hold, and reports them. `make documents SEED=1 SCALE=full` runs `make build` and then that command.

### Tables

A new app, `server/documents/`, with `server/documents/migrations/0001_initial.py`. Same base columns, fence with `FORCE`, `UNIQUE (company_id, id)` and two-column same-company constraints as the ledger's tables. `document` also has `UNIQUE (company_id, association_id, id)`, which the two three-column references below need, added as `server/ledger/migrations/0006_budget.py` adds its own. The triggers call a function of this app's own, as the portal's do, that raises the table's name and "is append-only"; the app's migration depends on no ledger migration. Both are append-only like `ledger_budget`: the app role has `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role. Every reference is `PROTECT`.

**`document`**: a document of an association.

| Column | Type | Rule |
|---|---|---|
| `association_id` | uuid | same-company reference to `association` |
| `kind` | text | one of `declaration`, `bylaws`, `rules`, `insurance_summary`, `reserve_study`, `amendment` |
| `title` | text | 1 to 200 characters; a check of the database |
| `effective_date` | date | |
| `amends_id` | uuid, null | `(company_id, association_id, amends_id)` references `document`; not null exactly when `kind` is `amendment` |
| `recorded_by_type`, `recorded_by_id` | text, uuid | as `adopted_by` on `ledger_budget` |

Unique: `(company_id, association_id, title)`.

**`document_section`**: one numbered section of a document.

| Column | Type | Rule |
|---|---|---|
| `association_id`, `document_id` | uuid, uuid | `(company_id, association_id)` references `association`, and `(company_id, association_id, document_id)` references `document` |
| `position` | integer | from 1, a check of the database; the order in the document |
| `number` | text | 1 to 20 ASCII letters, digits and dots, such as `4.3` or `7`; a check of the database |
| `heading` | text | 1 to 200 characters; a check of the database |
| `body` | text | 1 to 20,000 characters; a check of the database |

Unique: `(company_id, document_id, position)` and `(company_id, document_id, number)`.

### The command

**`record_document`**, in `server/documents/commands/record_document.py`. Roles `admin`, `manager`. It does not set `moves_money`. It sets `agent_may_execute = False`, with everything that follows from the flag for `adopt_budget`.

Payload: `{association_id, kind, title, effective_date: IsoDate, amends_document_id: UUID | null, sections: [{number, heading, body}]}`. `sections` holds 1 to 200 items, in the order of the document. Every text is stripped of surrounding white space, as every payload string is, and what is inside it is kept byte for byte. A `number` named twice, a `number` with any character but an ASCII letter, a digit or a dot, a kind that is not one of the six, a text outside its length once stripped, bodies that together are more than 500,000 bytes as UTF-8, an `amendment` without `amends_document_id` and any other kind with one each end `validation_error`.

`references` names the association and, when given, the amended document. `association_of` returns the association.

1. Lock the association row with `select_for_update(no_key=True)`, so that two recordings of one title take turns.
2. `wrong_association` if the amended document belongs to another association.
3. `amends_amendment` if the amended document is itself an amendment.
4. `title_taken` if the association has a document with that title.
5. Insert the document with the caller as `recorded_by`, and its sections with `position` from 1.

Result: `{document_id, section_count}`. New error codes, each answering 409 over HTTP: `amends_amendment`, `title_taken`. `wrong_association` exists.

### Reading

In `server/documents/api.py`, a router added to `server/homeagent/api.py`. Each endpoint needs a staff session and answers every role. Each answers 404 for an association or a document of another company or that does not exist.

- `GET /api/associations/{association_id}/documents`: `{"association": {id, name}, "items": [...]}` with every document of the association, ordered by the kind's place in the order of "The documents", then `effective_date`, then `title`, each ascending and `title` by code point, which is `COLLATE "C"`, as everywhere in this spec that a title orders anything: `{id, kind, title, effective_date, amends_document_id, amended_by: [id], section_count, recorded_at}`, where `amended_by` is in order of `effective_date` and then `title`, and `recorded_at` is the row's `created_at`, written in UTC with six digits of microseconds as the other endpoints write a time. No paging: an association has few.
- `GET /api/documents/{document_id}`: the same fields, `association_id`, and `sections` in position order, each `{number, heading, body, replaced_by}`. `replaced_by` says which amendment now stands in a section's place, or is null. Take the base document, which is the document itself or, for an amendment, the one it amends, and that base document's amendments in order of `effective_date` and then `title`. A section of the base document is replaced by the last of them that has a section of the same number. A section of an amendment is replaced by the last of the later ones that has a section of the same number. The value is `{document_id, title}` of that amendment. Replacement is read from equal numbers and nothing else: an amendment gives its section the number of the section it replaces, or a number the base document does not use for a section it adds.
- `GET /api/associations/{association_id}/document-search?q=`: `q` is stripped of surrounding white space and must then be 1 to 200 characters, or the answer is 422, also for an association that does not exist. `{"items": [...]}` with up to 20 sections of that association's documents that match, best first: `{document_id, title, kind, number, heading, snippet, replaced}`, where `replaced` is true for a section whose `replaced_by` is not null. A section matches when `to_tsvector('english', heading || ' ' || body)` matches `websearch_to_tsquery('english', q)`. The rank is `ts_rank` of that vector and that query, with no third argument, and the snippet is `ts_headline('english', body, query, 'StartSel=[[, StopSel=]]')`, with every other option as Postgres has it. The order is `ts_rank`, the highest first, then the list endpoint's order of documents, which is kind, `effective_date` and `title`, then `position`. `snippet` comes from `ts_headline` over the body with the markers `[[` and `]]` around each matched word; a section that matches in its heading alone has a snippet with no marker. A body recorded by hand that itself holds a marker is shown with a wrong highlight and nothing worse. Exactly one SQL statement reads `document_section`, with `q` passed as a parameter; whether the association exists may be asked by a statement before it. Whether the association exists is settled before anything is answered: for a `q` that passes the checks above, an association of another company or one that does not exist answers 404, also when `q` asks for no word. A `q` that asks for no word answers no items: that is when `querytree(websearch_to_tsquery('english', q))` is empty or `T`, as for `the`, for `-dogs`, which would otherwise match every section without the word, for `the -dogs` and for `-dogs or cats`. A `q` that holds a NUL character answers 422.

`web/openapi.json` and `web/src/api/schema.d.ts` gain the three operations and the command.

### The page

`web/src/pages/Documents.tsx`, at `/associations/:associationId/documents` and `/associations/:associationId/documents/:documentId`. The associations page gains a column "Records" after "People", with one link, "Documents", in each row.

- An `<h1>` that reads "Documents", `p.page-links` with one link, "Associations", and, once the list is read, an `<h2>` with the association's name. While the list or a document is being read: "Loading documents…". When a read fails: "Could not load the documents." with a "Try again" button, as the bills page has.
- On the left, the association's documents under a heading for each kind that has one, in the order of the list endpoint. The six headings read "Declaration", "Bylaws", "Rules and regulations", "Insurance summary", "Reserve study" and "Amendments". An amendment shows "Amends" and the title it amends; a document that has been amended shows "Amended by" and each amendment's title. Both are links. A section that an amendment replaces shows, above its body, "Replaced by" and the amendment's title, a link to that section of the amendment; and a search hit in such a section shows "Replaced" before its heading. So the old words are never read as the rule in force.
- On the right, the chosen document: its title, its kind by the label of its heading on the left, its date as `YYYY-MM-DD`, and every section with its number, heading and body. A body is in an element with the class `document-body`, which the style sheet gives `white-space: pre-wrap`, so that a line break in it shows. Each section has an anchor, `s-` and its number, and the page scrolls to the section the address names after `#`, so that `/associations/<id>/documents/<document id>#s-4.3` opens one section. With no document chosen, the first of the list is shown, and the address stays as it is.
- Above both, a search box that takes no more than 200 characters. Submitting it with text puts `q` in the address and shows the hits in place of the list, and "Searching…" until they come. The chosen document stays on the right meanwhile, and the list is still read, since the association's name comes from it. A hit shows the document's title, the section's number and heading, and the snippet, with each marked word in a `<mark>` element. The snippet is split on the markers in the page; nothing from the server is ever set as HTML. A hit is a link to its section; following it leaves the search, so `q` is no longer in the address and the list is back. Submitting the box empty, or with spaces only, takes `q` out of the address and brings the list back too, and sends no search. A search that fails shows "Could not search the documents." with a "Try again" button.
- An association with no document shows "No documents yet." A search with no hit shows "Nothing found." A 404 shows "No such association or document.", and so does a document that belongs to another association than the address names.

There is no form to record a document on the page. One is recorded through the command.

### Loading the world's documents

`server/world/documents_load.py`, with two management commands:

- `manage.py load_documents --dir D` reads `world.json`, `documents.jsonl` and `id-map.json` in the folder, and exits 1 with one line naming the first of them, in that order, that is missing. It also exits 1, before any command, unless `documents.jsonl` is, byte for byte, what `world.json` gives when the documents are worked out again: the generator removes its own side files when it writes a new world and leaves these, so a file of an older world, or of another, could otherwise be loaded and then verified against itself. It executes `record_document` for each document, in file order, as the system actor, with an idempotency key built as the loader builds its own, from the world's seed and scale, the command and the document's `key`. The amended document's id comes from the result of its own command in the same run. Each command runs and commits on its own, so the documents before a failure stay, and so does the audit entry of the call that was refused. It prints how many commands it issued, executed and replayed, and exits 1 at the first command that ends in anything but `executed`, without writing a report. It writes `documents-report.json` beside the files, replaced on each run: `commands_issued`, `commands_executed` and `commands_replayed` for the run, and `documents`, which maps each document's `key` to its id in the database. Running it again executes nothing. Loading again after the texts have changed is not possible on the same database: the same key with another payload ends `key_reuse_mismatch` and a recorded document cannot be removed, so a builder who changes a template runs `make reset` and loads afresh. `make load-documents SEED=1 SCALE=full` runs `make build` and then that command.
- `manage.py verify_documents --dir D [--expect-replay]` exits 1 with one line naming the first of `world.json`, `documents.jsonl`, `id-map.json` and `documents-report.json` that is missing. Otherwise it exits 0 when the database holds, for every association of the folder, exactly the documents of `documents.jsonl`: each one's kind, title, date and amended document, and its sections in order with equal numbers, headings and bodies, and no other document. It also requires that `documents` in `documents-report.json` names exactly those documents by their ids. With `--expect-replay` it also requires that the last `load_documents` executed no command, as the report says.

`scripts/check_documents.sh`, run by `make check` after `scripts/check_invoice_inbox.sh`:

```sh
make documents SEED=1 SCALE=full
make load-documents SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_documents --dir /repo/var/world/seed-1-full
make load-documents SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_documents --dir /repo/var/world/seed-1-full --expect-replay
```

It starts with the comment block the other check scripts have and stops at the first failing command. The stack is left with every association's documents loaded.

### Fixture

`build_company` in `server/conftest.py` gains two commands as the admin, after the budget, on the first association: a `declaration` titled "Declaration of" the association's name, dated 2020-01-01, with two sections numbered `1` and `2`, and an `amendment` to it, titled "First Amendment to Declaration of" the name, dated 2023-01-01, with one section numbered `2`. So the fixture's declaration has one section in force and one replaced. `CompanyData` gains `document_id` and `amendment_id`, the ids of the two. Counts in `server/tenancy/tests/test_fence.py`: `command_result` 37 becomes 39, `audit_entry` 39 becomes 41, and `document` is added with 2 and `document_section` with 3. `SAME_COMPANY_REFERENCES` gains four pairs: `document` to `association` by `association_id` and to `document` by `amends_id`, and `document_section` to `association` by `association_id` and to `document` by `document_id`. The comments above those counts say what was added. `expected_counts()` in `server/world/tests/loading.py`, which lists every table, gains `document` and `document_section` with 0, which is what `load_world` leaves in them.

### What the founder should see

Worked out on 2026-11-26 by a script of the founder's session that follows the table of draws and reads only `world.json`. The first association's 45 draws depend on nothing the builder chooses. For seed 1 at full scale, `assoc-001`, an `hoa` in FL with 272 units:

`draws`: 16, 2, 1, 2, 0, 2, 1, 3, 1, 2, 5, 1, 1, 0, 0, 1, 1, 0, 1, 1, 1, 1, 16500392, 3, 1, 0, 58, 5, 2, 8, 0, 7, 7, 10, 435358, 2, 54876, 18, 67562, 1, 69, 0, 38, 2, 2.

| Fact | Value | Fact | Value |
|---|---|---|---|
| `year_built` | 1991 | `late_fee_grace_days` | 30 |
| `late_fee` | 35.00 flat | `overdue_interest_percent` | 10 |
| `pet_limit` | none | `pet_weight_limit_lbs` | 25 |
| `rental_cap_percent` | none | `minimum_lease_months` | 12 |
| `short_term_rentals` | `prohibited` | `quorum_percent` | 25 |
| `annual_meeting_month` | 6 | `meeting_notice_days` | 14 |
| `board_term_years` | 2 | `amendment_vote_percent` | 51 |
| `special_assessment_board_limit_percent` | 5 | `architectural_response_days` | 45 |
| `architectural_no_response` | `denied` | `fine_first_cents` | 2500 |
| `hearing_notice_days` | 14 | `property_coverage_cents` | 856,810,662 |
| `property_deductible_cents` | 5,000,000 | `liability_coverage_cents` | 200,000,000 |
| `fidelity_coverage_cents` | 109,000,000 | `flood_zone` | false |
| `insurer` | Fenwright Assurance Mutual | `policy_expires` | 2027-09-01 |
| `reserve_study_year` | 2021 | `percent_funded` | 42 |
| `recommended_annual_contribution_cents` | 27,465,744 | `commercial_space_percent` | 0 |
| `roofing_remaining_life_years` | 11 | `roofing_replacement_cost_cents` | 200,017,376 |
| `painting_remaining_life_years` | 3 | `painting_replacement_cost_cents` | 31,246,272 |
| `paving_remaining_life_years` | 19 | `paving_replacement_cost_cents` | 40,136,864 |
| `pending_litigation` | false | `developer_turnover_year` | 1992 |

It has no amendment, and every maintenance fact but `maintenance_common_areas` is `owner`.

All 50 associations. Write each association's 45 draws on a line of its own, joined by commas, the lines in key order and each ended by a line feed: the SHA-256 of that text is `027b529fc0cf6bfea67000e7c24fb50e825ff77d0e8a79fb8b425366a98644f8`. From those draws: 18 associations have an amendment, 5 of `quorum_percent`, 5 of `minimum_lease_months`, 4 of `rental_cap_percent` and 4 of `late_fee`, so `documents.jsonl` has 268 lines; 12 have `pending_litigation` true; every value of every table of rows 2 to 22 other than row 11 is drawn for at least one association; and 18 have `short_term_rentals` set to `prohibited` by a drawn minimum lease where row 9 drew something else.

The founder's session also checks these with a script of its own that reads the two files and `world.json`, before it merges:

- 50 lines in `document-facts.jsonl` and 268 in `documents.jsonl`: five documents for every association and an amendment for each of the 18.
- Every association's facts follow from its `draws` and `world.json` by the table: each value, each formula and each rule of "Kinds", with `unit_count` and `board_size` the numbers of its units and its board seats there.
- For every source in the key, its `text` is found in the cited section and, but for `name`, `city`, `state` and `kind`, in no other section of that association's documents apart from a superseded one.
- No two associations have the same body in more than two thirds of the declaration sections both have, matched by number, once the `text` of each association's `name`, `city` and `state` facts is taken out of its bodies.

## Acceptance Criteria

The world's documents.

- **D1-1.** `write_documents` on a folder written by `generate_world` writes the two files and changes no other file there. Run twice, it writes the same bytes. `world.json` and `events.jsonl` are unchanged by a byte, the generator and every pinned hash of the world's files and of the invoice golden set are unchanged, and the tests of the parameters that exist pass unchanged. That `server/world/params.py` differs only by the new constant and its comment is read from the branch's diff by the founder's session, not by a test.
- **D1-2.** For seeds 1 to 5 at small scale and seed 1 at full scale: every association has the five documents in order, with every article of the table, told by the number before the dot and by the start of the heading, and, for the other kinds, every heading of the table as one section with the number of its place; an amendment exactly when `amendment` is not null, naming the declaration or the bylaws as the rule says, with one section that has the number and heading of the section it replaces; every `number` is unique in its document and holds letters, digits and dots only; every date is as stated; every title, heading and body is ASCII, within its length, with no white space before or after it; no body is longer than 1,200 characters or holds `[[` or `]]`; and every document passes the payload rules of `record_document`.
- **D1-3.** The facts. For the same folders: every association has exactly the 57 facts, by the names the test lists one by one; `draws` holds 45 numbers, each below its row's bound; every fact equals what the table gives for those draws and `world.json`, worked out in the test and not by the module: the values, the formulas, the fines, and `short_term_rentals` being `prohibited` wherever a minimum lease stands; the eight from `world.json` equal it, with `unit_count` and `board_size` counted there; for seed 1 at full scale `assoc-001` has the draws and the facts under "What the founder should see"; a month is written by its English name in what `fact_text` gives; the nine maintenance facts follow the kind's rule and rows 20 to 22; every value is written in the shape "The files" gives; `also_supported_by` is empty for every fact but `short_term_rentals` where a minimum lease stands, and there it names the source of `minimum_lease_months`; `amendment` is null exactly when row 37 says no; an amended fact has the value the amendment's rule gives, the amendment's section as its only source and the base section as superseded with the drawn value. With a stub in place of the stream that draws no minimum lease, `allowed` for row 9, an amendment and `minimum_lease_months` as its fact, `short_term_rentals` is `prohibited`, its clause for `prohibited` is found in its section of the base declaration, and the clause for `allowed` is found nowhere. A `condo` has the Moving section in its rules and the other two kinds do not.
- **D1-4.** Where a fact is written, for the same folders. For every source, `text` is what `fact_text` gives for the fact's value, and it is found in the body of the cited section. But for `name`, `city`, `state` and `kind`, it is found in no other section of the association's documents apart from a superseded one. A superseded section with a value holds that old clause and not the new one; one with none holds no clause of the fact and none of the six words of "A value of none". A fact whose value is none has no source, a `speaks_of` that names a section the association has, in which none of the six words of "A value of none" is found, and no clause of any value of its table in any section of the association's documents that is not superseded. `pending_litigation` and `developer_turnover_year` have no source and no `speaks_of`, and none of the five banned words is found in any title, heading or body of the association, whatever the letter case. `name`, `city`, `state` and `kind` list as sources exactly the sections their text is found in that the key lists as superseded for no fact, one section of The Property among them. Every other fact has one source or none. Each subject phrase of rule 10 is found, whatever the letter case, in its fact's source section, or in its `speaks_of` section when the fact is none, and nowhere the rule does not allow.
- **D1-4a.** The clauses. For every two different facts other than `name`, `city`, `state` and `kind`, and every value each can take in its table or, for a fact drawn from a range or taken from `world.json`, takes in the six folders, neither clause is found in the other. Two values of one fact give two clauses, and neither is found in the other. In the six folders every digit of every body, and every number word of rule 9's list, lies inside a clause the key gives for that section, inside the association's name, or, in an amendment, inside the replaced section's number. A section that is the source of one of the four amendable facts, or superseded for it, is the source of no other fact but `name`, `city`, `state` and `kind`. An amendment's section holds no clause of any value of its fact but the new one. In the module's list of sections every section of a declaration has three wordings, and every section of bylaws and of rules, and the amendment's entry, at least two. `fact_text` raises `ValueError` for a value of none and for each of the two facts stated nowhere.
- **D1-5.** The draws. A test with a stub in place of the stream records the calls for a world of an `hoa`, a `condo` and a `townhome`, one of them amended: first three runs of 45 draws, one for each association in key order, each in the order of the table (row 28 is two draws and row 33 six) with the bound the table gives; then three runs of one draw of bound 3 for each entry of the module's list of sections. The three runs of each kind are equal in length and in every bound. Each section's body is its template's wording at the number the stub gave for it, modulo the number of wordings the section has: with a stub that gives 0, 1 and 2 in turn, a section of three wordings shows each of the three, and one of two shows its first for 0 and for 2.
- **D1-6.** For seed 1 at full scale: the draws of the 50 associations have the SHA-256 under "What the founder should see"; the counts given there hold, each worked out in the test from `draws`; and no two associations have the same body in more than two thirds of the declaration sections both have, matched by number, with the `text` of each association's `name`, `city` and `state` facts taken out.
- **D1-7.** Nothing real. No title, heading, body or clause `text` of either file contains an email address that does not end in `@example.com`, a run of ten digits, the character `§`, or the words "Statute", "Chapter" or "Code" followed by a number. The test asserts the 48 insurer names the two lists of row 28 make.
- **D1-8.** `build_documents` exits 0 for seed 1 at full scale with the pinned hashes, exits 1 when a hash in a copy of the module's constants is changed, tried by patching the constant, and exits 0 for another seed whatever the hashes. It removes a `documents-report.json` that is in the folder; `write_documents` itself touches nothing but its two files. `server/world/documents.py` imports nothing from `ledger`, `actions`, `documents`, `django` or `world.generator` beyond `dump_line` and the file names, checked by a test that reads its imports, and keeps the world's rules, checked on the module's syntax tree and not on its text, so that the words of a clause cannot trip the check: the stream is drawn from with `randrange` alone, nothing calls `set` or builds a set, and nothing imports `time` or `datetime`. `float_faults` (`server/world/tests/test_money.py:516`), which that file applies to the generator and the parameters, is applied to `documents.py` as well and finds nothing: no division that leaves the whole numbers and no number with a point.

The tables and the command.

- **D1-9.** `record_document` for a declaration of three sections ends `executed` and stores the document with its kind, title, date and the caller, and three sections with positions 1 to 3 and the numbers, headings and bodies given, including a body of 20,000 characters and one with a line break, a quotation mark and a `<b>` tag inside it. A title, a heading and a body given with a space before and a line break after are stored without them, and what is inside each is kept byte for byte. An amendment that names it ends `executed` and stores `amends_id`.
- **D1-10.** Each refusal ends with its code and changes nothing but the one audit entry every call leaves: `wrong_association` for an amendment naming a document of another association of the same company; `amends_amendment`; `title_taken` for a second document with the same title in the association, while the same title in another association ends `executed`. The three come in the order of the steps: an amendment that names an amendment of another association under a title already taken ends `wrong_association`, and one that names an amendment of its own association under such a title ends `amends_amendment`. An unknown association or amended document, and one of another company, ends `not_found`.
- **D1-11.** Payload rules: no section, 201 sections, a number named twice, two numbers that differ only by a space after one, a number of 21 characters, a number of `4/3` and one of `4 3`, an empty heading, a heading of 201 letters, an empty body, a body of 20,001 letters, a body of spaces only, 26 bodies of 20,000 letters each, a number with a letter that is not ASCII, a kind of `policy`, an `amendment` without `amends_document_id` and a `declaration` with one each end `validation_error`. 25 bodies of 20,000 letters end `executed`, over HTTP as well.
- **D1-12.** Roles: `admin` and `manager` get `executed`; `accountant` and `read_only` get `denied_permission`. An agent's call ends `proposed` at the default level and nothing is stored; `set_autonomy_level` with `auto` for `record_document` ends `validation_error`; with a stored row of `auto` written by raw SQL the agent's call still ends `proposed`. When a staff member approves the proposal the document is stored with that staff member as `recorded_by`.
- **D1-13.** Two `record_document` calls with one title for one association at the same time, in two real connections: one ends `executed` and the other `title_taken`, never `duplicate`. A replayed call returns the stored result and inserts nothing.
- **D1-14.** Both tables refuse `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role, and are fenced: with two companies that each hold a document, each reads only its own through every endpoint and by raw SQL. Each of these, inserted by raw SQL, is refused by the database: a kind outside the six; an amendment with no `amends_id` and a declaration with one; an `amends_id` of another association; a second document with one title in an association; a section with `position` 0; a second section with one position, and one with one number, in a document; a section whose `association_id` is not its document's; an empty title, heading or body; a title and a heading of 201 characters and a body of 20,001; a number of 21 characters and one with a space.

Reading.

- **D1-15.** The list endpoint returns the association and its documents in the stated order with `amended_by` and `section_count`, and an empty list for an association with none; `recorded_at` is in UTC with six digits of microseconds. The document endpoint returns the sections in position order, with `replaced_by` as the rule gives it: for a declaration with a section 4.3 and two amendments that each have a 4.3, the declaration's and the earlier amendment's both point to the later amendment, the later amendment's is null, and so is that of every section with another number; with the two amendments dated the same day and their titles beginning `a` and `B`, the one that begins `B` comes first in the list and in `amended_by`, and the one that begins `a` is the later one, which replaces; a search hit in a replaced section has `replaced` true and one in the later amendment false. Each endpoint answers 401 without a session, 404 for another company's association or document and for an unknown one, and 200 to each of the four roles. An owner's session opens none of the three: the existing test that takes the list of staff endpoints from the exported schema covers them, and passes.
- **D1-16.** Search. With documents built in the test: a word of one section's body finds that section; a word of a heading finds it; `pets -dogs` leaves out a section with both words; a quoted phrase finds only the section with those words side by side; a hit's snippet holds a word of the body that matched between `[[` and `]]`; a section of another association of the same company, and one of another company, is never found; the best match comes first, and equal ranks come in the list's order of documents and then by position, two amendments of one day by title; 21 matching sections return 20. `q` empty, missing, of spaces only, of 201 characters, or holding a NUL character answers 422, for an unknown association as well. `q` of `the` answers 404 for an unknown association and for another company's. A section that matches in its heading alone is found, with a snippet that has no marker. `q` of `the`, of `-dogs`, of `the -dogs` and of `-dogs or cats` answers 200 with no items; `q` of `'; DROP TABLE document; --` and of a lone `"` answers 200 with no items or with plain hits, and the tables are as they were. Exactly one SQL statement reads `document_section`, counted in a test.

The page.

- **D1-17.** From stubbed answers: the page's heading, its link and the association's name; the loading text and the failed-read text with a button that reads again; a body in an element with the class `document-body`; the list shows each kind's heading, by the six labels, and titles in order, with "Amends" and "Amended by" links; a replaced section, of a base document and of an earlier amendment, shows "Replaced by" with a link to the later amendment's section, and a hit in one shows "Replaced"; with no document chosen the first of the list is shown; choosing a document shows its sections with numbers and headings; an address ending `#s-4.3` scrolls to that section, checked by the element the page focuses or scrolls to; a search shows the hits and marks the matched words with `<mark>`, with the chosen document still on the right; a snippet of `[[<img src=x onerror=alert(1)>]]`, and a title, a heading and a body that each hold `<img src=x onerror=alert(1)>`, are shown as text and create no `img` element; following a hit takes `q` out of the address and shows the list again, and so does submitting the box empty, which sends no search; a failed search shows its text and its button; the three messages appear in their cases, the third also for a document of another association than the address names. The search box takes 200 characters and not a 201st, and while a search is on its way the page shows "Searching…". `q`, the document and the section are kept in the address and survive a reload. Each row of the associations page shows a "Records" cell with the link "Documents", after its "People" cell.

The world's documents in the database.

- **D1-18.** At small scale, on a freshly loaded folder: `build_documents`, `load_documents` and `verify_documents` exit 0, the number of documents stored equals the lines of `documents.jsonl`, and `documents-report.json` maps every document's `key` to the id it has in the database. With `id-map.json` taken away, `load_documents` exits 1 and names it, with `documents.jsonl` taken away as well it names that, and `build_documents` on a folder with no `world.json` exits 1, names it and writes nothing; with the `documents.jsonl` of another seed at the same scale, and with its own file after one word of one body was changed, it exits 1 and records nothing. A second `load_documents` executes nothing and `verify_documents --expect-replay` exits 0; on a fresh folder the first `verify_documents --expect-replay` exits 1. `load_world`'s own counts and report are unchanged.
- **D1-19.** With a document recorded by hand beforehand under the title the file gives to one association's bylaws, `load_documents` exits 1 at those bylaws, naming `title_taken`, with the documents before them stored, none after them, one audit entry for the refused call and no report written. With two of its four files taken away, `verify_documents` names the first of them in the stated order. `verify_documents` exits 1 in each of these: one word changed in one body of a copy of `documents.jsonl` after the load; one document's line removed from such a copy; one more document recorded in the database for an association of the folder; two ids swapped in a copy of `documents-report.json`; and that file taken away.
- **D1-20.** `scripts/check_documents.sh` exits 0 inside `make check` for seed 1 at full scale. The time the two loads take is written in the progress file; if the first takes more than 60 seconds, stop and report.
- **D1-21.** Playwright, against that database, as `manager1@example.com`. Follow "Documents" on the row of `assoc-001`. The list shows a heading for each of the five kinds. Open the declaration: its title starts with "Declaration of" and names the association, a body's computed `white-space` is `pre-wrap`, and the section the facts file gives as the source of `late_fee_grace_days` shows that source's `text`, which the test reads from `document-facts.jsonl`. Search for `late fee`: the first hit is in the declaration, which for this association has no amendment, and following it shows that section in view with the address ending in `#s-` and its number. Search for a word that is in no document, `zeppelin`: "Nothing found." Then follow "Documents" on the row of `assoc-002`, whose bylaws are amended: open the bylaws; the section the facts file lists as superseded for `quorum_percent` shows "Replaced by"; following it shows the amendment's section, which holds the `text` of that fact's source.

All of it.

- **D1-22.** The registry holds `record_document` under the roles above, closed to agents, not moving money, from the package `documents.commands.`, which the test of the allowed packages names as the fifth.
- **D1-23.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **D1-24.** No degradation of existing functionality: `make check` exits 0 from a clean state. That it also exits 0 on `main` after the merge is checked by the founder's session.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Unit, world | D1-1 to D1-8, with no database | +18 |
| Integration, command | D1-9 to D1-12, in process and over HTTP | +12 |
| Real commit | D1-13 | +1 |
| Integration, database | D1-14 | +10 |
| Integration, API | D1-15, D1-16 | +12 |
| Integration, world | D1-18, D1-19 | +5 |
| Vitest | D1-17 | +12 |
| Script | `scripts/check_documents.sh` (D1-20) | new |
| E2E | `web/e2e/documents.spec.ts` (D1-21) | +1 |
| Type check | `record_document` added to `web/src/api/commands.typecheck.ts` | +2 calls |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_documents_are_deterministic` | the same seed gives the same two files and leaves the world's own files alone | a byte differs between runs, or another file changes | seeds 1 to 5 small, seed 1 full |
| `test_every_association_has_its_documents` | each association has its five documents, and an amendment when drawn, with the sections the spec lists | a document, an article or a section is missing or misdated | the wording is not judged |
| `test_facts_follow_the_rules` | the answer key agrees with the world and with its own formulas | a fact is missing, differs from `world.json`, or a derived figure is off | six folders |
| `test_facts_are_where_the_key_says` | a fact can be found in the section the key cites and nowhere else, and a fact stated nowhere is nowhere | the cited section lacks the clause, another section holds it, or an unstated figure is written somewhere | exact words only; a paraphrase would not be found |
| `test_clauses_do_not_overlap` | one fact's words are never taken for another's | a clause of one fact or value is inside another's | values of a range are those of six folders |
| `test_draw_order` | adding nothing moves an association's draws | a draw is skipped for a kind, or the order or a bound differs from the table | a stub stands in for the stream |
| `test_documents_vary` | associations differ enough to tell apart | a value of a table never occurs, or two declarations are mostly the same text | seed 1 full only |
| `test_nothing_real_in_documents` | no real address, number, statute or insurer is in the text | a pattern of the list is found | patterns only; a real name outside them would pass |
| `test_record_document_stores_sections` | a document is stored section by section exactly as given | a text is changed, trimmed, reordered or lost | one association |
| `test_record_document_refusals` | a title is used once per association and an amendment names a document of its own association | a refused call stores anything | one association per case |
| `test_agent_cannot_record_document` | an agent can propose a document and never record one | an agent's call is carried out at any level | one agent; the stored `auto` row is written by raw SQL |
| `test_concurrent_recordings` | two recordings of one title at once leave one document | both are stored, or one ends `duplicate` | two connections on one machine |
| `test_document_tables_refuse_changes` | a recorded document cannot be changed or damaged through the database | an update, a delete, a truncate or a row outside the rules is accepted | the owner role can still drop a trigger |
| `test_documents_are_fenced` | a company reads only its own documents, in lists, by id and in search | another company's document or section is returned anywhere | two companies from the fixture |
| `test_search_finds_and_ranks` | a person finds the section that speaks of what they typed | a match is missed, another association's text is found, or the order is unstable | English only; small documents |
| `test_search_takes_any_text` | any typed text is only ever a search | a query string changes a row or breaks the endpoint | three hostile strings |
| `test_documents_page_views` | a person reads a document, jumps to a section and searches | a view shows the wrong section, loses the address, or renders server text as HTML | requests are stubbed |
| `test_world_documents_load_and_verify` | the world's documents are in the database exactly as written, once | a document is missing, doubled or altered, or a second load writes anything | seed 1, small scale |
| `web/e2e/documents.spec.ts` | a manager can open and search an association's documents in a real browser | any step of D1-21 fails | Chromium only; one association |

## Shared files this piece may change

On top of the parent's tables, and reported under rule 3:

| File | Change |
|---|---|
| `server/documents/` | Created: the app, its migration, command, endpoints and tests. |
| `server/homeagent/settings.py` | `"documents"` added to `INSTALLED_APPS`, before `"world"`. Nothing else. |
| `server/homeagent/api.py` | The documents router added after the portal's. |
| `server/world/params.py` | `DOCUMENTS_SEED_OFFSET` and its comment, added at the end. |
| `server/ledger/tests/test_registry.py` | The tuple of allowed command packages gains `"documents.commands."`, and the comment says five. |
| `server/conftest.py`, `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py` | What "Fixture" names. |
| `server/actions/tests/test_permissions.py` | `SYSTEM_ACTOR_FILES` gains `world/documents_load.py`, written relative to `server/` as its other entries are. |
| `server/world/tests/test_money.py` | `float_faults` gains one optional argument, further path joins allowed for the one module it is given, and a call for `documents.py` that passes that module's. The allow-list the generator and the parameters are checked against does not grow. |
| `Makefile` | The targets `documents` and `load-documents`, and `scripts/check_documents.sh` in `check` after `scripts/check_invoice_inbox.sh`. |
| `web/src/pages/Associations.tsx`, `Associations.test.tsx` | The "Records" column and its link, and the expected cells of each row. |
| `web/src/pages/Bank.test.tsx` | The exact list of a row's links (line 520) gains "Documents" and its address. |
| `web/src/App.tsx` | The two routes. |
| `web/src/api/commands.typecheck.ts` | Two calls for `record_document`, added after the last call that is there, before the file's `return`, with their results added to what it returns. |
| `web/src/styles.css` | The new page's styles, appended at the end. Nothing that is there changes. |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated with `make types`. |

An existing test that fails only because it lists, one by one, the registered commands or their packages, the fenced tables, the references between them, the files that may use the system actor, the staff endpoints, or the cells and links of an associations row, may gain the new names, pairs and counts, also where this table does not name it. Each such edit is listed under "Edits beyond the tables". Any other change to an existing test or to a shared path is a reason to stop and report, as the parent says.

Two other branches are open at the same time and also touch `server/conftest.py`, `test_fence.py`, `loading.py`, `test_registry.py`, `settings.py`, `server/homeagent/api.py`, `Makefile`, `App.tsx`, `Associations.tsx` and its test, `Bank.test.tsx`, `commands.typecheck.ts`, `styles.css` and the two generated files. Do not read or use those branches. In each of those files change only what this table and "Fixture" name, and otherwise add lines and leave what is there in its place: no reordering, no reformatting. The founder's session resolves the overlap when it merges.

This piece does not change `docker-compose.yml`, `.env.example`, `server/world/generator.py`, `server/world/mail.py`, `server/world/loader.py`, anything under `server/ledger/` but the one test named, anything under `server/portal/` or `server/agents/`, or any pinned hash that exists.

## Rules for the implementing agent

The parent's rules 1 to 12 apply. In addition:

13. Progress goes in a new file, `docs/progress/m2.md`. It has one line per finished step, a "Deviations" list, an "Edits beyond the tables" list, the two pinned hashes, the number of entries of the list of sections, the time of D1-20, and the text proposed for `CLAUDE.md`.
14. Choices this spec left open go in `docs/decision-logs/0031-m2-piece-1-choices.md`: among them the wording of the templates and of the clauses, how many wordings each section has, and the list of sections. If you know of a real insurer with one of the 48 names, say so there and in your report.
15. Break your own code on purpose in at least twenty places, not ten. At least five of them are in `server/world/documents.py`.
16. No new dependency, in Python or in Node.
17. There is no deadline. If the work takes longer than the estimate, no criterion and no deliberate break is cut to finish sooner: what is not done is reported as not done.
18. The clean-room rule of `CLAUDE.md` holds for every template: write each one yourself, in plain English. Do not search for, open or paste from a real declaration, bylaws, rules, policy, reserve study, statute or sample, and do not reproduce one from memory. If a section cannot be written without one, write less.
19. Never open `../homeagent-spike/`.

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database, and `make check` rebuilds it. The two files are under `var/`, which git ignores. Nothing is deployed and there is no real data.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| The draws, the facts and the two files | 3 days | 3 hours |
| The templates: about 60 sections, up to three wordings each, and the clauses | 3 days | 3 hours |
| Two models, migration, fence, triggers, the command | 2 days | 2 hours |
| Three endpoints and search | 1.5 days | 1.5 hours |
| The page | 2.5 days | 2.5 hours |
| Loading, `verify_documents`, script, browser test | 1.5 days | 1.5 hours |
| Fixture, tests, deliberate breaks, gate | 2.5 days | 3 hours |

About 16 days for a human team and 16.5 hours with a coding agent. These are estimates, not measurements.

## Files Reference

| File | Change |
|---|---|
| `server/world/documents.py`, `server/world/templates/documents/` | The draws, the facts, the texts and the two files |
| `server/world/documents_load.py`, `server/world/management/commands/build_documents.py`, `load_documents.py`, `verify_documents.py` | Writing, loading and checking |
| `server/world/params.py` | One constant |
| `server/documents/models.py`, `migrations/0001_initial.py`, `apps.py` | Two models |
| `server/documents/commands/record_document.py`, `__init__.py` | The command |
| `server/documents/api.py` | Three endpoints |
| `server/homeagent/settings.py`, `server/homeagent/api.py` | The app and its router |
| `scripts/check_documents.sh`, `Makefile` | The gate's new step and two targets |
| `web/src/pages/Documents.tsx`, `Documents.test.tsx` | The page |
| `web/src/pages/Associations.tsx`, `web/src/App.tsx` | Link and routes |
| `web/e2e/documents.spec.ts` | Browser test |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated |
| `docs/decision-logs/0031-m2-piece-1-choices.md` | Choices the spec left open |
| `docs/progress/m2.md` | Progress lines, deviations, hashes, counts |

## Out of Scope

- Any agent, any model call, and a golden set of questions. The answer key is what a golden set will later be cut from.
- Uploading a file, PDF, images, formatting inside a section, and reading a document out of a scan.
- Changing, replacing, withdrawing or deleting a document, and a form on the page to record one. As with a budget's lines, the database does not stop a row being added to a recorded document's sections; only the command inserts, and it inserts a document whole.
- The size of a document in the audit log and in the list of proposals, which show a command's whole payload. A payload inside the command's own limits can still pass 2 MB once its text is written as JSON, when it is full of characters that must be escaped; it is then refused before the command, with no audit entry.
- Documents in the owner portal and for a board member.
- Other papers: meeting minutes, contracts, notices, resolutions, a full insurance policy, a full reserve study.
- Facts for the rules on parking, trash, quiet hours and the pool. Those sections exist, written without figures, and the answer key has nothing for them yet.
- Using a document's facts in the books: the late fee and interest written here are charged by nothing yet (the late fees child).
- Search across associations, search by meaning, and languages other than English.
- Putting an amendment's words into the document it amends. The old section is marked as replaced and is still shown.
- Holding an amendment back until its date. A section counts as replaced from the moment the amendment is recorded, whatever date the amendment carries, and an amendment whose section number matches nothing replaces nothing.
- State law. No document cites or follows a statute, and none is a legal text.

## Related

- `docs/specs/m1-ledger.md`: the conventions and the "Fourth slice".
- `docs/specs/m0-3-synthetic-world.md`, `docs/specs/m4-1-invoice-agent.md`: the world's rules and the golden set's pattern this follows.
- `docs/decision-logs/0029`: the founder's choices for this slice and the design.
- `docs/specs/m1-9-year-end.md`, `docs/specs/m3-2-board-packet.md`: the other two pieces of this slice.
