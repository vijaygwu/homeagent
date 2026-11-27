# 0031: Choices made while building M2 piece 1, governing documents

Date: 2026-11-26
Decided by: the implementing agent, inside the room `docs/specs/m2-1-governing-documents.md` leaves. Nothing here was put to the founder item by item. Items 1, 4, 5 and 9 are the ones to look at first: the list of sections, how a value of none is written, the clauses, and what is known of the insurer names.

## Decision

Each item is a place where the spec is silent, or leaves the choice to the builder by name (rule 14: the wording of the templates and of the clauses, how many wordings each section has, and the list of sections). The piece is built to the spec as amended once on `main`, at `71eb95c`, taken into the branch as `ff56476` before any code was committed. No item changes what an acceptance criterion requires.

### The world's documents

1. **The list of sections has 63 entries.** The declaration has 31 sections in its 11 articles, the bylaws 11 in their 7, the rules 9 with Moving, the insurance summary 6, the reserve study 5, and the amendment's entry is one. An `hoa` and a `townhome` have 61 sections, a `condo` 62, and an amended association one more. The sections a declaration and bylaws have beyond one per article are there so that a fact has a section of its own wherever that keeps the text plain; only the four amendable facts and the nine maintenance facts had to be alone.

   | Document | Number | Heading | Facts |
   |---|---|---|---|
   | declaration | 1.1 | Definitions: Terms | |
   | | 2.1 | The Property: Name and Location | `name`, `city`, `state` and `kind`, in every wording |
   | | 2.2 | The Property: Homes | `unit_count` |
   | | 2.3 | The Property: Construction | `year_built` |
   | | 2.4 | The Property: Commercial Space | `commercial_space_percent` |
   | | 3.1 | Membership and Voting: Members | |
   | | 3.2 | Membership and Voting: Votes | |
   | | 4.1 | Assessments: Regular Assessments | `assessment_frequency` |
   | | 4.2 | Assessments: Grace Period | `late_fee_grace_days` |
   | | 4.3 | Assessments: Late Fees | `late_fee` |
   | | 4.4 | Assessments: Interest | `overdue_interest_percent` |
   | | 4.5 | Assessments: Special Assessments | `special_assessment_board_limit_percent` |
   | | 5.1 to 5.9 | Maintenance: Roofs, Exterior Walls, Windows and Doors, Balconies and Patios, Plumbing Within a Home, Plumbing Serving Several Homes, Heating and Cooling, Landscaping of a Lot, Common Areas | the nine maintenance facts, one each, in their order |
   | | 6.1 | Use Restrictions: Residential Use | |
   | | 6.2 | Use Restrictions: Leasing Cap | `rental_cap_percent` |
   | | 6.3 | Use Restrictions: Lease Term | `minimum_lease_months` |
   | | 6.4 | Use Restrictions: Short-Term Rentals | `short_term_rentals` |
   | | 7.1 | Architectural Control: Review of Requests | `architectural_response_days` |
   | | 7.2 | Architectural Control: Requests Left Unanswered | `architectural_no_response` |
   | | 8.1 | Insurance: Coverage Carried | |
   | | 9.1 | Enforcement: Remedies | |
   | | 10.1 | Amendment: Vote Required | `amendment_vote_percent` |
   | | 11.1 | General Provisions: Severability and Notices | |
   | bylaws | 1.1 | Name and Offices: Name and Office | |
   | | 2.1 | Meetings of Owners: Annual Meeting | `annual_meeting_month` |
   | | 2.2 | Meetings of Owners: Notice | `meeting_notice_days` |
   | | 2.3 | Meetings of Owners: Quorum | `quorum_percent` |
   | | 3.1 | Board of Directors: Number of Directors | `board_size` |
   | | 3.2 | Board of Directors: Terms | `board_term_years` |
   | | 4.1 | Officers: Offices | |
   | | 5.1 | Fiscal Matters: Fiscal Year | `fiscal_year_start_month` |
   | | 5.2 | Fiscal Matters: Budget | |
   | | 6.1 | Records: Books and Records | |
   | | 7.1 | Amendment: Changing the Bylaws | |
   | rules | 1 | Pets | `pet_limit`, `pet_weight_limit_lbs` |
   | | 2 to 7 | Parking, Trash, Quiet Hours, Pool, Leasing, Architectural Requests | |
   | | 8 | Fines | `fine_first_cents`, `fine_second_cents`, `fine_later_cents`, `hearing_notice_days` |
   | | 9 | Moving, for a `condo` | |
   | insurance summary | 1 | Insurer | `insurer`, `policy_expires` |
   | | 2 | Property | `property_coverage_cents`, `property_deductible_cents` |
   | | 3 | Liability | `liability_coverage_cents` |
   | | 4 | Fidelity | `fidelity_coverage_cents` |
   | | 5 | Flood | `flood_zone` |
   | | 6 | Owners' Own Insurance | |
   | reserve study | 1 | The Study | `reserve_study_year` |
   | | 2, 3, 4 | Roofing, Painting, Paving | the remaining life and the replacement cost of each |
   | | 5 | Funding | `percent_funded`, `recommended_annual_contribution_cents` |
   | amendment | as replaced | as replaced | the amended fact |

2. **Every section of a declaration has three wordings and every other section two.** The insurance summary and the reserve study may have one; two were written so that those papers differ between associations as well. The amendment's entry has two, and is one entry of the list whichever fact is amended: its four template files, `amendment_<fact>.txt`, are required to hold the same number of wordings, so the entry has one number of wordings. There are 163 wordings in 66 files, one wording a line, as the world's older templates are.
3. **A template is plain text with placeholders in braces.** `{fact}` stands for the clause of that fact, `{name}`, `{city}` and `{state}` for the association's name, its city and its state's full name, and `{section}`, in an amendment, for the number of the section it replaces. `load_wordings` refuses a file in which a wording lacks a fact of its section, holds it twice, or holds a fact that is not its section's, so a clause cannot reach a section the key does not name for it. Section 2.1 of the declaration must hold all three of `{name}`, `{city}` and `{state}` in every wording, which is how The Property has a section with all four facts: the name tells the kind.
4. **A value of none is written by the same template as a value.** The clause of each of the five facts that can be none is a verb phrase whose subject the template supplies: "This Declaration {rental_cap_percent}." reads "This Declaration limits the homes that may be leased at one time to 15 percent of all homes." with a value, and "This Declaration sets no rule on the number of homes that may be leased." with none. The five things said of none are fixed in the module (`NO_RULE_TEXTS`), each "set(s) no rule on" followed by the fact's subject phrase of rule 10. They are not clauses: `fact_text` raises for none, and `no_rule_text` gives them. What a section says of a none subject is therefore only that this document sets no rule on it, in every wording, and the six words of "A value of none" were kept out of every template, not only out of those four sections.
5. **The clauses.** Each names its subject and its value, and none ends where another begins:

   | Fact | Clause, with a value as an example |
   |---|---|
   | `unit_count` | a total of 272 homes |
   | `year_built` | construction completed in 1991 |
   | `commercial_space_percent` | commercial space making up 5 percent of the floor area; for 0, no commercial space |
   | `assessment_frequency` | assessments are due each month, each quarter, each year |
   | `late_fee_grace_days` | a grace period of 15 days |
   | `late_fee` | a late fee of $35.00; a late fee of 5 percent of the overdue amount |
   | `overdue_interest_percent` | interest at 10 percent a year on an overdue amount; for 0, no interest on an overdue amount |
   | `special_assessment_board_limit_percent` | special assessments of up to 5 percent of the annual budget without a vote of the owners |
   | the nine maintenance facts | the roofs are maintained by the Association, or by the owner of the home; likewise the exterior walls, the windows and doors, the balconies and patios, plumbing within a home, plumbing serving several homes, heating and cooling equipment, the landscaping of a lot; and the upkeep of the common areas is carried out by |
   | `rental_cap_percent` | limits the homes that may be leased at one time to 15 percent of all homes |
   | `minimum_lease_months` | sets the shortest term of a lease at 12 months |
   | `short_term_rentals` | prohibits short-term rentals; allows short-term rentals |
   | `architectural_response_days` | a written decision within 45 days |
   | `architectural_no_response` | a request the committee fails to answer in time is treated as approved, or as denied |
   | `amendment_vote_percent` | the approval of 67 percent of all owners |
   | `annual_meeting_month` | the annual meeting is held in June |
   | `meeting_notice_days` | written notice of a meeting at least 14 days before it |
   | `quorum_percent` | a quorum of 25 percent of the owners |
   | `board_size` | a board of 5 directors |
   | `board_term_years` | a term of 2 years for each director; a term of 1 year |
   | `fiscal_year_start_month` | the fiscal year begins in January |
   | `pet_limit` | limit the number of pets kept in a home to 2 |
   | `pet_weight_limit_lbs` | limit the weight of a pet to 25 pounds |
   | the three fines | a fine of $25.00 for a first violation; for a second violation; for each later violation |
   | `hearing_notice_days` | written notice of a hearing at least 14 days before it |
   | `insurer` | insured by Fenwright Assurance Mutual |
   | `policy_expires` | the current policy expires on September 1, 2027 |
   | `property_coverage_cents` | property coverage of $8,568,106.62 |
   | `property_deductible_cents` | a property deductible of $50,000.00 |
   | `liability_coverage_cents` | liability coverage of $2,000,000.00 |
   | `fidelity_coverage_cents` | fidelity coverage of $1,090,000.00 |
   | `flood_zone` | the property lies inside a mapped flood zone; the property lies outside every mapped flood zone |
   | `reserve_study_year` | a reserve study completed in 2021 |
   | the six component facts | a remaining life of 11 years for roofing; a replacement cost of $2,000,173.76 for roofing; likewise painting and paving |
   | `percent_funded` | the reserve fund is 42 percent funded |
   | `recommended_annual_contribution_cents` | a recommended yearly contribution of $274,657.44 |

   The text of `name` and of `city` is the value itself, of `state` the state's full name, and of `kind` the words `KIND_SUFFIX` gives. A state other than FL, TX and CA has no full name in the module, and `build` then stops with a `DocumentsError`: the world has no other state.
6. **How the templates were written.** Every wording was written for this project by the implementing agent, in one sitting, from general knowledge of what such papers cover and from the spec's own list of subjects. No declaration, bylaws, rules, policy, reserve study, statute or sample was searched for, opened or pasted from, and no web search or web fetch was made for any text. Where a subject could not be written without a figure or without leaning on a real document, the section says less: the sections on parking, trash, quiet hours and the pool name no hour and no number. The papers follow no state's law, cite no statute and are not legal texts.
7. **The words rule 9 and rule 10 keep to their clauses were kept out of every template,** not only where a test looks: no digit, none of the number words, and none of the subject phrases stands in a template. So "interest", "weight", "flood", "roofs", "annual meeting" and "fiscal year" appear in a body only inside a clause or a thing said of none. A section that would naturally use one says it another way or leaves it out: the reserve study speaks of "roofing", and no section of the bylaws but 2.1 names the annual meeting.
8. **A paraphrase of a fact was looked for by reading, since no test can see one.** Two sentences were taken out for it: one in the rules that said residents may keep pets, which could be read as an answer about the number of pets, and one in the reserve study that said painting comes due most often, which could be read against the remaining lives.
9. **The 48 insurer names.** The agent knows of no real insurer that bears one of the 48 names the two lists of row 28 make, such as "Fenwright Assurance Mutual". That is from memory alone and proves nothing: no search was made, because the brief allows no outside call for this piece. Three of the eight first words are also place names (Brambleton, Dunmere, Garrowby), which is not the same thing. A check against a register of insurers before any of this is shown to a customer is the founder's to order.
10. **The widespread facts' sources leave out a superseded section** (the amendment of `71eb95c`). In these templates no section that an amendment can replace holds the name, the city or the state, so the rule changes nothing in the two files; the module applies it all the same, and the test checks it.
11. **A document's date that follows a fact is worked out from the fact.** The insurance summary is dated the first day, in 2026, of the month `policy_expires` names, which is the month the policy renews.
12. **`build` takes the stream as an optional argument,** so that a test can stand a stub in its place (D1-5). `write_documents` and the commands never pass one.
13. **`documents-report.json` is named in `world/documents.py`,** though `load_documents` writes it, because `build_documents` removes it and that module must import nothing of the application.

### The tables and the command

14. **`amends_document_id` may be left out of the payload,** and is then null. The spec types it `UUID | null`; an amendment without it, by either spelling, ends `validation_error`.
15. **A section's number is checked the same way twice,** by the payload's pattern and by a check of the database, `number COLLATE "C" ~ '^[A-Za-z0-9.]{1,20}$'`. The collation keeps the two ranges to ASCII letters whatever the database's own collation is; a test inserts `4.é` and a full-width digit by raw SQL and both are refused.
16. **The total of the bodies is counted in bytes as UTF-8 after stripping,** and 500,000 bytes exactly are accepted.
17. **A title is taken when a document of the association has exactly that title,** letter case included, which is what the table's unique key says. The command looks under the lock, so the second of two recordings at once ends `title_taken`, not `duplicate`.
18. **A document may be amended more than once,** and an amendment of an amendment is refused, as the spec says. Nothing limits which kinds may be amended.
19. **The triggers' function is `document_append_only()`,** of the app's own migration, which depends on `accounts` and `tenancy` only. What the app role is left with is asserted exactly: `SELECT, INSERT` on both tables.

### Reading

20. **The search is one statement.** It asks `websearch_to_tsquery` once in a `WITH`, refuses a query whose `querytree` is empty or `T` in its `WHERE`, and works out `replaced` with an `EXISTS` over the amendments of the same base document, so nothing else reads `document_section`. Whether the association exists is asked first by a statement of its own, which is what answers 404 before a `q` that asks for no word is looked at.
21. **Titles are ordered by code point in Python where the rows are few and in SQL, with `COLLATE "C"`, in the search.** The list, `amended_by` and which amendment replaces are sorted in Python, whose string order is by code point; the search's ties and its `replaced` compare `(effective_date, title COLLATE "C")`. A test with two amendments of one day titled `a…` and `B…` holds all four to the same order.
22. **The three endpoints take the shapes of `AssociationRef` and `DetailOut` from `ledger/api.py`,** as the portal's and the agents' endpoints do, so that the exported schema gains no second shape of the same name. That is a Python import, not a migration dependency.
23. **`q` is checked by the request's own schema:** stripped, 1 to 200 characters, no NUL. A refusal is the 422 every other endpoint gives for a bad query, before the view runs, so it comes for an unknown association as well.

### The page

24. **A document that is not there, or is another association's, leaves the list on the left** and puts "No such association or document." in the document's place. An association that is not there shows the message alone.
25. **The page scrolls to a section and gives it the focus.** The section has `tabindex="-1"`, so the focus is visible and is where a screen reader goes on, without making every section a stop of the Tab key.
26. **A search keeps the document and the section in the address,** and only adds or removes `q`. The search box is made anew when `q` changes, so it always starts with what the address holds.
27. **A snippet's marker with no partner is left as text.** A snippet is cut on pairs of `[[` and `]]`; what is not inside a pair is plain text, whatever it holds.
28. **The link of the document that is shown carries `aria-current="page"`.**

### Loading and checking

29. **`load_documents` looks up every association's id before the first command,** so a world that was not loaded whole stops before anything is recorded.
30. **A refusal's line names the document, the outcome, the code and how far the run got.** No report is written, and a report of an earlier run is left as it was.
31. **`verify_documents` finds a document by the id the report gives its key,** then compares what the spec lists. A document of one of the world's associations that the report does not name is one more than the file holds. It lists up to twenty differences and says how many more there are.

### Tests

32. **The browser test also requires the first hit for `late fee` to be the section the key gives as the source of `late_fee`.** D1-21 asks only that it is in the declaration.
33. **The page's card stands once, at the head of `Documents.test.tsx`,** as the third slice's page tests have theirs.

## Why

The documents are what four later agents will read and be graded against, so the choices lean toward text a grader can search exactly: one clause per fact, one section per amendable fact, and nothing in a template that a clause should be saying.

## Revisit

- When agents 2, 3 and 6 are specified: whether one clause per fact is too easy to find, and whether some facts should be stated across two sentences.
- Before a customer sees the made-up world: the insurer names, against a register.
- When a real customer's documents arrive: the limits of a section, and what a section's number may hold.
