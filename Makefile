# Every Python and Node command runs in a Compose service, never on the host.
.PHONY: build up down reset types test check

COMPOSE := docker compose
# Every command in the web container starts with ensure-deps.sh, so the
# node_modules volume can never be older than package-lock.json.
WEB_RUN := $(COMPOSE) run --rm web sh -c

build:
	$(COMPOSE) --profile tools --profile work build

# The work that starts by itself (docs/specs/s2-work-on-temporal.md). `make
# work-server` starts Temporal's server for development alone and waits
# until it is healthy: it is what `manage.py work --once` run by hand needs.
# `make work` starts the server and then the worker, `manage.py work` on
# the loaded world, with the stand-in unless WORK_ARGS says otherwise:
# `make work WORK_ARGS="--max-usd-a-day 5"` is each agent's own model with
# five dollars a day, for a checkout whose .env holds a key. WORK_ARGS is
# handed to Compose as it was given on make's own command line, and empty
# where it was not, so that a value in .env plays no part. SEED and SCALE,
# which name the world's folder, are handed on the same line as they were
# given, and Compose takes 1 and full where they are empty: this make does
# not put them into a recipe's environment by itself. `make work-stop`
# stops the worker before its server, so that the worker can end its
# schedule and its pass, and removes both containers.
#
# `make up`, `make down`, `make reset`, `make check` and every target that
# writes to the development database begin with the three lines of `make
# work-stop`: no migration, no reset, no gate and no load meets a worker
# that runs. Only `make work` and `make work-server` start either service.
.PHONY: work work-server work-stop
work-server:
	$(COMPOSE) --profile work up -d --wait temporal

work: build work-server
	SEED="$(SEED)" SCALE="$(SCALE)" WORK_ARGS="$(if $(filter command line,$(origin WORK_ARGS)),$(WORK_ARGS))" $(COMPOSE) --profile work up -d worker

work-stop:
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal

up: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) up -d --build --wait db
	$(COMPOSE) run --rm tools uv run manage.py migrate --database owner
	$(COMPOSE) up -d --build --wait server web

down:
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) down

# The volumes are discarded, Temporal's among them: `down -v` leaves the
# volume of a service whose profile is not named, so the profile is named.
reset:
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) --profile work down -v

types: build
	$(COMPOSE) run --rm server uv run manage.py export_openapi_schema --api homeagent.api.api --sorted --indent 2 --output /repo/web/openapi.json
	$(WEB_RUN) "./ensure-deps.sh && npx openapi-typescript openapi.json -o src/api/schema.d.ts"

# The server's tests run in JOBS workers side by side, each on its own copy
# of the test database (docs/specs/g1-server-tests-side-by-side.md):
# scripts/test_db.sh makes the copies and scripts/test_server.sh runs the
# tests and counts them. JOBS is one of 1 to 8, and scripts/test_db.sh
# refuses anything else before a database is changed. JOBS=1 runs the tests
# one after another, exactly as before that piece: pytest with no option, on
# homeagent_test. The default is for this target alone, and
# `make check JOBS=6` hands its own on.
test: JOBS ?= 4
test: build
	$(COMPOSE) up -d --wait db
	$(COMPOSE) run --rm tools /repo/scripts/test_db.sh "$(JOBS)"
	$(COMPOSE) run --rm -e HA_DB_NAME=homeagent_test -e HA_TESTING=1 tools sh -c "uv run ruff check . && uv run ruff format --check . && uv run mypy . && $(if $(filter 1,$(JOBS)),uv run pytest,/repo/scripts/test_server.sh $(JOBS))"
	$(WEB_RUN) "./ensure-deps.sh && npx biome check . && npx tsc --noEmit && npx vitest run"

check:
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(MAKE) types
	git ls-files --error-unmatch web/openapi.json web/src/api/schema.d.ts
	git diff --exit-code -- web/openapi.json web/src/api/schema.d.ts
	$(MAKE) test
	scripts/check_full_world.sh
	scripts/check_work.sh
	scripts/check_month_close.sh
	scripts/check_invoice_inbox.sh
	scripts/check_documents.sh
	scripts/check_lender_questionnaire.sh
	scripts/check_board_report.sh
	scripts/check_vendor_records.sh
	scripts/check_staff_names.sh
	scripts/check_inspections.sh
	$(COMPOSE) --profile e2e run --rm e2e
	scripts/check_close_desk.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.close.config.ts
	scripts/check_close_desk_closed.sh
	scripts/check_photograph_readings.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.inspections.config.ts
	scripts/check_owner_emails.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-emails.config.ts
	scripts/check_more_kinds.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.kinds.config.ts
	scripts/check_owner_reply_drafts.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-replies.config.ts
	scripts/check_violation_follow.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.violations.config.ts
	scripts/check_owner_questions.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-questions.config.ts
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.vendor-submissions.config.ts
	scripts/check_architectural_requests.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.architectural-requests.config.ts
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.insurance.config.ts
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.inbox.config.ts
	scripts/check_return_by.sh
	scripts/check_invoice_checks.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.invoice-checks.config.ts
	scripts/check_onboarding.sh
	$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.onboarding.config.ts

# The proof that every association of the world closes all 24 months and
# both fiscal years (docs/specs/m1-9-year-end.md). It is not part of
# `make check`: at full scale it issues some 250,000 commands. It wipes the
# development database of the project it runs in. SCALE is `full` or
# `small`, and JOBS the number of shards run side by side; the two defaults
# are for this target alone.
.PHONY: check-years
check-years: SCALE ?= full
check-years: JOBS ?= 4
check-years:
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	SCALE=$(SCALE) JOBS=$(JOBS) scripts/check_all_months.sh

.PHONY: world
world: build
	$(COMPOSE) run --rm server uv run manage.py generate_world --seed $(SEED) --scale $(SCALE) --out /repo/var/world/seed-$(SEED)-$(SCALE)

.PHONY: load-world
load-world: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py load_world --dir /repo/var/world/seed-$(SEED)-$(SCALE)

.PHONY: replay
replay: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py replay_events --dir /repo/var/world/seed-$(SEED)-$(SCALE) --association $(ASSOC) --through $(THROUGH)

# Calls the model and spends money: it needs ANTHROPIC_API_KEY in .env and a
# spend limit on the key's workspace at the provider. Nothing in `make check`
# runs it. The golden file is the one for seed 1 at full scale.
.PHONY: eval-invoice-agent
eval-invoice-agent: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py eval_invoice_agent --dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) $(if $(MODEL),--model $(MODEL))

# Calls the model and spends money, as eval-invoice-agent does, from the
# same key, the same spend ledger and under the same limit. It runs the
# lender questionnaire agent on one set of its golden file, against the
# books that `make prepare-lender-eval` has prepared. Nothing in `make
# check` runs it.
.PHONY: eval-lender-agent
eval-lender-agent: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py eval_lender_agent --dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) $(if $(MODEL),--model $(MODEL))

# Prepares the books for the lender questionnaire agent's eval
# (docs/specs/m4-6-lender-questionnaire.md). It is not part of `make
# check`. It wipes the development database of the project it runs in,
# loads the world for seed 1 at full scale and its documents, closes
# January to June 2025 of every association, and writes the golden set.
# JOBS is the number of shards run side by side; the default is for this
# target alone. It calls no model.
.PHONY: prepare-lender-eval
prepare-lender-eval: JOBS ?= 4
prepare-lender-eval:
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	JOBS=$(JOBS) scripts/prepare_lender_eval.sh

# Calls the model and spends money, as the two targets above do, from the
# same key, the same spend ledger and under the same limit. It runs the
# board report agent on one set of its golden file, against the books that
# `make prepare-report-eval` has prepared, and writes nothing to the
# database. Nothing in `make check` runs it.
.PHONY: eval-report-agent
eval-report-agent: build
	$(COMPOSE) run --rm server uv run manage.py eval_report_agent --dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) $(if $(MODEL),--model $(MODEL))

# Calls the model and spends money, as the three targets above do, from the
# same key, the same spend ledger and under the same limit. It runs the
# Inspection agent on one set of its golden file, which `make
# inspection-golden` writes beside the world: it draws each case's picture,
# sends it with the rules and the day, and grades the reply. It needs no
# database. LIMIT=1, for SET=dev alone, takes the first case of the set and
# no more: it is how the first live call is tried. SET=dev-2, test-2 or
# holdout-2 runs a set of the second golden file, which `make
# inspection-golden-2` writes, with both documents files and the rule
# lines of both inspections files; LIMIT=1 is taken for SET=dev-2 as it is
# for SET=dev. Nothing in `make check` runs it.
.PHONY: eval-inspection-agent
eval-inspection-agent: build
	$(COMPOSE) run --rm server uv run manage.py eval_inspection_agent --dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) $(if $(MODEL),--model $(MODEL)) $(if $(LIMIT),--limit $(LIMIT))

# Calls the model and spends money, as the four targets above do, from the
# same key, the same spend ledger and under the same limit. It runs the
# Owner reply agent on one set of its golden file, which `make
# owner-reply-golden` writes beside the world: for each case it sends the
# email, the sections in force of its association's documents and, where
# the case has them, the figures of a home's account, checks the reply as
# the runner checks one, and grades it. It needs no database. The emails
# and the documents are made up. LIMIT=1, for SET=dev alone, takes the
# first case of the set and no more: it is how the first live call is
# tried. The target sets no default for SET or MAX_USD. Nothing in `make
# check` runs it.
.PHONY: eval-owner-reply-agent
eval-owner-reply-agent: build
	$(COMPOSE) run --rm server uv run manage.py eval_owner_reply_agent --dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) $(if $(MODEL),--model $(MODEL)) $(if $(LIMIT),--limit $(LIMIT))

# Calls the model and spends money, as the target above does, from the same
# key, the same spend ledger and under the same limit. It runs the
# homeowner assistant on one set of its golden file (dev, test or
# holdout-a), which `make homeowner-assistant-golden` writes beside the
# world (docs/specs/m4-3-homeowner-assistant.md): for each case it sends
# the question, the sections in force of its association's documents and,
# where the case has them, the figures of a home's account, checks the
# reply as the runner checks one, and grades it. It needs no database. The
# questions and the documents are made up. It refuses every run while no
# hash is pinned for the golden file. LIMIT=1, for SET=dev alone, takes the
# first case of the set and no more: it is how the first live call is
# tried. The target sets no default for SET or MAX_USD. Nothing in `make
# check` runs it.
.PHONY: eval-homeowner-assistant
eval-homeowner-assistant: build
	$(COMPOSE) run --rm server uv run manage.py eval_homeowner_assistant --dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) $(if $(MODEL),--model $(MODEL)) $(if $(LIMIT),--limit $(LIMIT))

# Calls the model and spends money, as the target above does, from the same
# key, the same spend ledger and under the same limit. It runs the
# architectural request agent on one set of its golden file (dev, test or
# holdout-a), which `make architectural-request-golden` writes beside the
# world (docs/specs/m4-8-architectural-request-agent.md): for each case it
# sends the owner's request and the sections in force of its association's
# documents, with the case's own clauses in their places, checks the reply
# as the runner checks one, and grades what stood. It needs no database.
# The requests and the documents are made up. It refuses every run while no
# hash is pinned for the golden file. test and holdout-a are each run once,
# and holdout-a only after a measurement on test that failed, but for the one
# exception agreed on 2026-12-22, which is spent. LIMIT=1, for
# SET=dev alone, takes the first case of the set and no more: it is how the
# first live call is tried. The target sets no default for SET or MAX_USD.
# dev is run with MAX_USD=2. test is run with 180 times the dearest call of
# the completed run of dev, rounded up to a cent: that is what it asks room
# for, and with less it says the figure, marks nothing spent and stops.
# SET=dev-2, test-2 or compare-2 runs a set of the second golden file with the
# version of the instructions PROMPT names, v2, v3 or v4, which it needs and
# which no set of the first file takes
# (docs/specs/m4-8-4-instructions-after-the-trial.md). dev-2 is run with
# MAX_USD=2, first with v2 and then with a later one; it takes LIMIT=1 and is never
# traced. test-2 is run once, with v4, and is refused where v2 had 27 or more of
# the 30 cases of dev-2 right or a call of dev-2 cost more than 7 cents.
# compare-2, 68 cases, is run once, with v2, after a pass of test-2, with 102
# times the dearest call of the run of dev-2 with v2, rounded up to a cent: that
# is what it asks room for. Where less is left of this agent's 28 dollars it is
# not run. A failed attempt counts at its reservation, about 0.21.
# Nothing in `make check` runs it.
.PHONY: eval-architectural-request-agent
eval-architectural-request-agent: build
	$(COMPOSE) run --rm server uv run manage.py eval_architectural_request_agent --dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) $(if $(PROMPT),--prompt $(PROMPT)) $(if $(MODEL),--model $(MODEL)) $(if $(LIMIT),--limit $(LIMIT))

# Calls the model and spends money, as the five targets above do, from the
# same key, the same spend ledger and under the same limit. It runs the
# repair of the Owner reply agent on one set of the repair file
# (repair-dev, repair-test or repair-holdout), which `make
# owner-reply-repair-golden` writes beside the world
# (docs/specs/m4-2-3-owner-reply-repair.md): for each case it runs the
# steps of a draft as the runner runs them, with the case's first reply,
# which this project wrote with one answer broken, stood in for the
# draft's call, so that one call is made for a case, the repair's; checks
# what comes back as the runner checks an answer; and grades it. It needs
# no database. The emails, the documents and the first replies are made
# up. REPAIR names the repair under test, the last unless given. LIMIT=1,
# for SET=repair-dev alone, takes the first case of the set and no more:
# it is how the first live call is tried. MODEL=stand-in, for
# SET=repair-dev alone, answers each repair with the case's right answer
# at no cost. The target sets no default for SET or MAX_USD. Nothing in
# `make check` runs it.
.PHONY: eval-owner-reply-repair
eval-owner-reply-repair: build
	$(COMPOSE) run --rm server uv run manage.py eval_owner_reply_repair --dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) $(if $(REPAIR),--repair $(REPAIR)) $(if $(MODEL),--model $(MODEL)) $(if $(LIMIT),--limit $(LIMIT))

# Calls the model and spends money, from the same key, the same spend
# ledger and under the same limit as the six targets above
# (docs/specs/t2-a-tuning-harness.md). It searches, with DSPy's GEPA, for a
# candidate text for the Inspection agent's fixed text: FROM names the
# version to start from, v1, v2 or v3, whose kinds say which sets are
# read, the tuning sets `make inspection-tune` or `make inspection-tune-2`
# wrote; BUDGET is the number of rollouts and MAX_USD the most the run may
# reserve. Every call is made by the project's own model class, one at a
# time. What comes out is a text in a file under var/tune/, for a person
# to read: it changes no fixed text and nothing the product runs. A live
# run appends to docs/evals/tuning-runs.jsonl; with MODEL=stand-in nothing
# is spent and no line is written. It runs in `tools`, the one image that
# holds DSPy, and is not handed the owner role's database password. The
# target sets no default for FROM, BUDGET or MAX_USD. Nothing in `make
# check` runs it.
.PHONY: tune-inspection-agent
tune-inspection-agent: build
	$(COMPOSE) run --rm -e HA_DB_OWNER_PASSWORD= tools uv run manage.py tune_inspection_agent --dir /repo/var/world/seed-1-full --from $(FROM) --budget $(BUDGET) --max-usd $(MAX_USD) $(if $(MODEL),--model $(MODEL)) $(if $(REFLECTION_MODEL),--reflection-model $(REFLECTION_MODEL))

# Calls the model and spends money, as the target above does. It asks the
# starting text and the candidate of one tuning run, RUN, each once for
# every case of the set that was held back, check or check-2, under the
# run's own model, and prints each text's counts. Each text is asked once
# for a case, so a difference of a few cases may be chance. It appends to
# docs/evals/tuning-runs.jsonl and changes nothing else. The target sets
# no default for RUN or MAX_USD. Nothing in `make check` runs it.
.PHONY: tune-check-inspection-agent
tune-check-inspection-agent: build
	$(COMPOSE) run --rm -e HA_DB_OWNER_PASSWORD= tools uv run manage.py tune_check_inspection_agent --dir /repo/var/world/seed-1-full --run $(RUN) --max-usd $(MAX_USD)

# Prepares the books for the board report agent's eval
# (docs/specs/m4-4-board-report-agent.md). It is not part of `make check`.
# It runs what `make prepare-lender-eval` runs, which wipes the development
# database of the project it runs in and closes January to June 2025 of
# every association, and then writes this agent's golden file. JOBS is the
# number of shards run side by side; the default is for this target alone.
# It calls no model.
.PHONY: prepare-report-eval
prepare-report-eval: JOBS ?= 4
prepare-report-eval:
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	JOBS=$(JOBS) scripts/prepare_report_eval.sh

# Writes the governing documents of every association of the world, and
# their answer key, beside world.json. Calls no model.
.PHONY: documents
documents: build
	$(COMPOSE) run --rm server uv run manage.py build_documents --dir /repo/var/world/seed-$(SEED)-$(SCALE)

.PHONY: load-documents
load-documents: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py load_documents --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Writes what is on file for every vendor of the world, a tax form,
# insurance certificates and licenses, beside world.json
# (docs/specs/v2-vendor-records.md). Calls no model.
.PHONY: vendor-records
vendor-records: build
	$(COMPOSE) run --rm server uv run manage.py build_vendor_records --dir /repo/var/world/seed-$(SEED)-$(SCALE)

.PHONY: load-vendor-records
load-vendor-records: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py load_vendor_records --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Writes the names of the world's staff, a made-up name for each staff
# member but one, beside world.json (docs/specs/n1-names-and-records.md).
# Calls no model.
.PHONY: staff-names
staff-names: build
	$(COMPOSE) run --rm server uv run manage.py build_staff_names --dir /repo/var/world/seed-$(SEED)-$(SCALE)

.PHONY: load-staff-names
load-staff-names: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py load_staff_names --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Writes the inspections of the world beside world.json: a rule line of
# each kind for every association, two rounds of drawn photographs of
# assoc-001, and the findings, notices and closings of the made-up company
# (docs/specs/m4-7-1-inspections.md). It reads documents.jsonl and
# document-facts.jsonl there as well. Calls no model.
.PHONY: inspections
inspections: build
	$(COMPOSE) run --rm server uv run manage.py build_inspections --dir /repo/var/world/seed-$(SEED)-$(SCALE)

.PHONY: load-inspections
load-inspections: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py load_inspections --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Writes the world's second files beside world.json
# (docs/specs/m4-7-3-three-more-kinds.md): documents-2.jsonl, the
# standards of upkeep of every association whose owners keep their lots,
# and inspections-2.jsonl, a rule line for weeds, mildew and mailboxes for
# each of them and one more round of drawn photographs of assoc-001, of
# its homes after the first hundred. It reads documents.jsonl,
# document-facts.jsonl and inspections.jsonl there as well and changes
# none. Calls no model.
.PHONY: upkeep
upkeep: build
	$(COMPOSE) run --rm server uv run manage.py build_upkeep --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Records the world's second files in the development database, with the
# loaders of the first files: the standards as the system actor, and then
# the rule lines, the round and its photographs. Running it again executes
# nothing and draws nothing.
.PHONY: load-upkeep
load-upkeep: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py load_documents --dir /repo/var/world/seed-$(SEED)-$(SCALE) --file documents-2.jsonl
	$(COMPOSE) run --rm server uv run manage.py load_inspections --dir /repo/var/world/seed-$(SEED)-$(SCALE) --file inspections-2.jsonl

# Writes the golden file of the agent that reads the photographs beside
# world.json: 660 cases, each a scene, a home and a day with what is right
# for them (docs/specs/m4-7-2-photograph-reading.md). It reads
# documents.jsonl and the rule lines of inspections.jsonl there as well,
# draws no picture, and calls no model.
.PHONY: inspection-golden
inspection-golden: build
	$(COMPOSE) run --rm server uv run manage.py build_inspection_golden_set --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Writes the second golden file of that agent beside world.json: 460 cases
# of the second drawing and the six kinds, in the sets test-2, dev-2 and
# holdout-2 (docs/specs/m4-7-3-three-more-kinds.md). It reads both
# documents files and the rule lines of both inspections files there,
# draws no picture, and calls no model. The first golden file is written
# as it was, by the target above.
.PHONY: inspection-golden-2
inspection-golden-2: build
	$(COMPOSE) run --rm server uv run manage.py build_inspection_golden_set --dir /repo/var/world/seed-$(SEED)-$(SCALE) --second

# Writes the tuning sets of that agent beside world.json, as
# inspection-tune.jsonl: 120 cases in the sets tune and check, 60 each,
# drawn as dev of the first golden file is drawn, from a stream of their
# own, with no case that file holds (docs/specs/t2-a-tuning-harness.md). A
# tuning run scores its texts on tune and a check compares on check. It
# reads what the target of the first golden file reads, changes none of
# it, draws no picture, and calls no model.
.PHONY: inspection-tune
inspection-tune: build
	$(COMPOSE) run --rm server uv run manage.py build_inspection_tune_sets --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Writes the tuning sets of the second golden file beside world.json, as
# inspection-tune-2.jsonl: 120 cases in the sets tune-2 and check-2, 60
# each, drawn as dev-2 is drawn, of the second drawing and the six kinds.
# It reads what the target of the second golden file reads, changes none
# of it, draws no picture, and calls no model.
.PHONY: inspection-tune-2
inspection-tune-2: build
	$(COMPOSE) run --rm server uv run manage.py build_inspection_tune_sets --dir /repo/var/world/seed-$(SEED)-$(SCALE) --second

# Writes the golden file of the agent that drafts replies to owners'
# emails beside world.json: 400 made-up emails in the sets test, dev,
# holdout-a and holdout-b, each with its association, the figures of a
# home's account where it is sent with them, and what is right for it
# (docs/specs/m4-2-2-owner-reply-agent.md). It reads documents.jsonl,
# document-facts.jsonl and documents-2.jsonl there as well and changes
# none. Calls no model.
.PHONY: owner-reply-golden
owner-reply-golden: build
	$(COMPOSE) run --rm server uv run manage.py build_owner_reply_golden_set --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Writes the golden file of the homeowner assistant beside world.json: 440
# made-up questions in the sets test, dev and holdout-a, each with its
# association, the figures of a home's account where it is sent with them,
# and what is right for it (docs/specs/m4-3-homeowner-assistant.md). It
# reads what the target above reads and changes none of it. For seed 1 at
# full scale it also writes the page of the wordings and the cases of dev,
# docs/evals/homeowner-assistant-wordings.md. Calls no model.
.PHONY: homeowner-assistant-golden
homeowner-assistant-golden: build
	$(COMPOSE) run --rm server uv run manage.py build_homeowner_assistant_golden_set --dir /repo/var/world/seed-$(SEED)-$(SCALE) $(if $(filter 1-full,$(SEED)-$(SCALE)),--page /repo/docs/evals/homeowner-assistant-wordings.md)

# Writes the golden file of the architectural request agent beside
# world.json: 270 made-up requests in the sets test, dev and holdout-a, each
# with its association, what is changed in its documents, and what is right
# for it (docs/specs/m4-8-architectural-request-agent.md). It reads what the
# target above reads and changes none of it. For seed 1 at full scale it
# also writes the page of the wordings and the cases of dev,
# docs/evals/architectural-request-wordings.md. Calls no model.
.PHONY: architectural-request-golden
architectural-request-golden: build
	$(COMPOSE) run --rm server uv run manage.py build_architectural_request_golden_set --dir /repo/var/world/seed-$(SEED)-$(SCALE) $(if $(filter 1-full,$(SEED)-$(SCALE)),--page /repo/docs/evals/architectural-request-wordings.md)

# Writes the repair file of the agent that drafts replies to owners'
# emails beside world.json: 299 made-up first replies to made-up emails in
# the sets repair-test, repair-dev and repair-holdout, each the right
# reply to its email with one answer that breaks one rule of the checks,
# or one answer that should not be there, with what is right for it
# (docs/specs/m4-2-3-owner-reply-repair.md). The emails are drawn afresh
# by the golden file's own writer from a stream of their own. It reads
# documents.jsonl, document-facts.jsonl and documents-2.jsonl there as
# well and changes none, and never reads owner-reply-golden.jsonl. Calls
# no model.
.PHONY: owner-reply-repair-golden
owner-reply-repair-golden: build
	$(COMPOSE) run --rm server uv run manage.py build_owner_reply_repair_set --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# Writes a picture for each named scene of the world's drawing, a sheet
# for each of its two versions that sets that version's scenes side by
# side, and what each scene holds, to var/pictures/, for a person to look
# at (docs/specs/m4-7-1-inspections.md,
# docs/specs/m4-7-3-three-more-kinds.md). It reads no world and no
# database, and calls no model.
.PHONY: picture-samples
picture-samples: build
	$(COMPOSE) run --rm server uv run manage.py draw_picture_samples --out /repo/var/pictures

# Writes the owners' emails of the world beside world.json: seventeen
# emails of owners and residents, four replies of the made-up company and
# the one email it set aside (docs/specs/m4-2-1-owner-emails.md). It reads
# documents.jsonl and document-facts.jsonl there as well. Calls no model.
.PHONY: owner-emails
owner-emails: build
	$(COMPOSE) run --rm server uv run manage.py build_owner_emails --dir /repo/var/world/seed-$(SEED)-$(SCALE)

.PHONY: load-owner-emails
load-owner-emails: build
	$(COMPOSE) --profile work stop worker
	$(COMPOSE) --profile work stop temporal
	$(COMPOSE) --profile work rm -f worker temporal
	$(COMPOSE) run --rm server uv run manage.py load_owner_emails --dir /repo/var/world/seed-$(SEED)-$(SCALE)

# The proof of the production image and of the commands a host runs
# (docs/specs/h1-demo-hosting.md). It is not part of `make check`: it builds
# two images and loads the world a second time. It runs under a Compose
# project of its own, whose name ends in -prod, and leaves the development
# project as it was. KEEP=1 leaves the production stack up at the end.
.PHONY: check-prod
check-prod:
	scripts/check_prod.sh
