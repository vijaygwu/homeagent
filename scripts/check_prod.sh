#!/bin/sh
# The production check (H1-8, H1-9; H2-1 to H2-3 of
# docs/specs/h2-demo-year-and-packet.md): `make check-prod`. Runs on the host,
# like the Makefile, and stops at the first failing command; on a failure
# the production stack is left up to be looked at. It is not part of
# `make check`: it builds two images and loads the world a second time, and
# the development gate proves the same code. It calls no model and needs no
# API key. Run it before anything that touches the images, the settings or
# the commands `wait_for_migrations`, `release` and `load_demo` is merged.
#
# It builds the production image and the database image and runs
# docker-compose.prod.yml under a project of its own, whose name ends in
# -prod: Compose takes a project's name from .env before it looks at a
# Compose file, so every call made with that file is given the name with
# -p, and the script refuses to start unless that name ends in -prod and is
# not the development project's own. Its calls without -p, two at the start
# and one at the end, read the development project on purpose: its name,
# and its containers and database volume before and after.
#
# In order: the image is looked at, before anything runs in it and from
# inside; the settings are loaded as a host's three services load them,
# under the image's own HA_HTTPS=1; the app is started before anything is
# migrated, and ten seconds later must be waiting and not serving; the
# first release migrates and loads the demo, and the app becomes healthy in
# the container it was started in; a second release, on a new disk, only
# migrates, the load after it must find everything there and add 28 audit
# entries, those of the matchings, and a third load must add none; the
# books, the statements and the documents are checked by the product's own
# commands, for the two closed months of assoc-001 and for December 2025
# and the year end of assoc-002, and the vendors' records by
# `verify_vendor_records`, which must find the last load a replay, and the
# staff's names by `verify_staff_names`, which must find the same; the
# demo's packet is made once more, which
# must be a replay; the database is read for the one packet of assoc-001,
# its open March, the 52 proposals that wait, the three lender
# questionnaires, one of them with a return-by day and a lender's contact,
# the two drafted board reports, the open January 2025
# of assoc-003 with its one preparation at the close desk, and as many rows
# of the three tables of the vendors' records as the file beside the world
# has lines of each kind, and the staff's names, which the demo's 63rd and
# 64th steps leave: the file of the names is written beside the world, which
# fails unless it is the pinned one, and each name is set as the system
# actor, so that nine of the ten staff members hold a name, as many as the
# file has lines, and the read-only member holds none; and the records of
# who checked and what was sent, which the demo's two last steps leave
# (docs/specs/r1-who-checked-and-what-was-sent.md): as the manager the
# world assigns assoc-001, and never as the system actor, the demo's
# packet is recorded as given to the board, by email, to "The board of
# directors", and its review as ratified, each on the UTC day the packet
# was made, and the earliest reconciliation of the operating account's
# statement of February 2025 of assoc-001 is recorded as reviewed, so that
# the company holds one delivery and one ratification of that packet, one
# review, and no delivery of an answer sheet; and the inspections, which
# the demo's 67th and 68th steps leave (docs/specs/m4-7-1-inspections.md):
# the file is written beside the world, which fails unless it is the
# pinned one, and each line is recorded as the system actor, each
# photograph's picture drawn as its command is carried out, so that
# `verify_inspections` finds every row as written and the last load a
# replay, and the company holds of that file as many rule lines as it
# has, 2 rounds, 200 photographs with their bytes, none withdrawn, 16
# findings, 14 violations, 15 notices and 2 closings, and no violation
# that waits for a notice; and what the Inspection agent made of the later
# of those rounds, which the demo's 69th step leaves
# (docs/specs/m4-7-2-photograph-reading.md): the photographs of the round
# of 2025-03-10 of assoc-001 are read with a stand-in for the model, which
# calls nothing, and code then proposes closings, so that the company
# holds one Inspection agent and of that round 98 readings, every
# photograph of it but the two that hold a finding: 88 with nothing found,
# 7 with a finding proposed and 3 that need a person; 7 proposals of a
# finding and 6 to close, each waiting; and nothing carried out for the
# agent: the 16 findings, the 14 violations and the 2 closings are as the
# 68th step left them; and the owners' emails, which the demo's 70th and
# 71st steps leave
# (docs/specs/m4-2-1-owner-emails.md): the file is written beside the
# world, which fails unless it is the pinned one, and each line is
# recorded, an email as the system actor and a reply and the setting aside
# as the staff member its line names, so that `verify_owner_emails` finds
# every row as written, each stored letter the one the file's parts give,
# and the last load a replay, and the company holds 17 emails, by the one
# rule of an email's status 4 replied, 1 set aside and 12 not finished;
# and the budgets, which the demo's 72nd step leaves
# (docs/specs/m3-4-where-the-assessments-go.md): the world's budget for
# 2026 is adopted for assoc-002, whose year 2025 is closed, so that the
# company holds exactly four budgets, each adopted by the system actor on
# the first day of its year: of 2025 and of 2026 for assoc-002, and of
# 2025 alone for assoc-001 and for assoc-003; and the three more kinds,
# which the demo's 73rd to 76th steps leave
# (docs/specs/m4-7-3-three-more-kinds.md): the world's two second files
# are written beside the world, which fails unless each is the pinned
# one, the standards of upkeep of the 35 associations whose owners keep
# their lots are recorded as the system actor, and then a rule line for
# weeds, mildew and mailboxes for each of them, 95 lines, and one more
# round of assoc-001, of 2025-05-12, with 50 photographs of the second
# drawing, each picture drawn as its command is carried out, so that
# `verify_documents` and `verify_inspections`, each with `--also`, find
# every row of both files as written and the last load a replay, and the
# company holds the rule lines of both files, 3 rounds and 250
# photographs with their bytes, none withdrawn, and still 16 findings, 14
# violations, 15 notices and 2 closings; and the Inspection agent has read
# that round too with the stand-in, against the six rules in force, so
# that the company holds 148 readings of the two rounds, 126 with nothing
# found, 18 with a finding proposed and 4 that need a person, and 19
# proposals of a finding and 6 to close, each waiting, and still nothing
# carried out for the agent; and the drafted replies, which the demo's
# 77th step leaves (docs/specs/m4-2-2-owner-reply-agent.md): the Owner
# reply agent has drafted, with a stand-in for the model, the world's
# owners' emails that nobody has finished, so that the company holds one
# agent of that name and its ten drafts by the stand-in, eight proposed
# and two that need a person, each with nothing to cite, eight proposals
# of `finalize_owner_reply` by that agent, each waiting, and the emails
# by the one rule of their status: 2 new, 8 drafted, 2 that need a
# person, 4 replied and 1 set aside, with no reply and no setting aside
# carried out for the agent;
# and the questions of an owner, which the demo's 78th step leaves
# (docs/specs/m4-3-homeowner-assistant.md): six of one login, each read by
# the homeowner assistant's stand-in, three answers waiting as proposals,
# one approved and one question replied to by the manager the world
# assigns, and one that needs a person;
# and two owners' requests to change their homes, which the demo's 79th
# step leaves (docs/specs/m4-8-architectural-request-agent.md): one of
# assoc-003, whose owner it gives a login, and one of assoc-001, each read
# by the architectural request agent's stand-in, with a day to decide by
# waiting as a proposal, and no day and no decision recorded;
# and one reserve plan, which the demo's 81st step leaves
# (docs/specs/f1-reserve-fund-planner.md): of assoc-002, from December
# 2025, by the manager the world assigns, with the closings the spec works
# out by hand;
# the settings a host's services load take in no photograph
# from a person; the probe asks the
# running app as a host's edge would; a person signs in through a real
# browser and opens one photograph; and the demo's admin sends eleven
# documents by hand, each refused with its text unread and logged without
# it. `KEEP=1` leaves the stack up at
# the end, at http://localhost:<HA_PROD_PORT>;
# `docker compose -p <name>-prod -f docker-compose.prod.yml --profile release --profile e2e down -v`
# removes it.
#
# protects=the image a host would run loads its settings as a host gives
# them, migrates, loads the demo once, with the closed year of a second
# association and one board packet that a later load does not make again,
# leaves the invoice in the inbox to be approved, one lender
# questionnaire drafted and one new, two board reports drafted, each
# with its packet proposed, and one month whose close is prepared and
# waits at the close desk with nothing of it carried out, and every
# vendor's records, once, and one lender questionnaire more, new, with
# the return-by day and the contact it was taken in with, and nine of its
# ten staff members named, once, and its packet recorded as given to the
# board and ratified and one reconciliation as reviewed, each once, by
# the manager the world assigns, and the world's inspections, once, each
# picture held to its SHA-256, with no photograph taken in from a person,
# and the Inspection agent's reading of one round, once, with seven
# findings and six closings proposed, each waiting, and none carried out,
# and the world's owners' emails, once, four of them replied to and one
# set aside by the staff member the world assigns, and twelve left for a
# person, and a second budget for the association whose year is closed,
# once, and the standards of upkeep with a rule line for weeds, mildew
# and mailboxes, and one more round of drawn photographs, once, with the
# agent's reading of it, once, twelve more findings proposed, each
# waiting, and none carried out,
# serves the
# screens, lets
# a person sign in through a browser, refuses a document sent by hand and
# keeps none of its text, lets a sign-in sent from a listed
# `https` origin past the forgery check and one from no other, and the
# check cannot touch the development stack;
# fails_when=any line of H1-8 or H1-9 fails, or of H2-1 to H2-3, or the
# lender questionnaires, the drafted board reports or the month at the
# close desk are not what the demo's 53rd to 59th steps leave, or the
# vendors' records are not what its 60th and 61st leave, once, or the
# questionnaire with a return-by day and a contact is not what its 62nd
# leaves, or a questionnaire of its 53rd holds one of the four, or the
# staff's names are not what its 63rd and 64th leave, once, or the records
# of who checked and what was sent are not what its 65th and 66th leave,
# once: another number of deliveries, ratifications or reviews than one
# each, one of another packet, another day, another way, another text of
# to whom or another reconciliation, one recorded by anyone but that
# manager, or a delivery of an answer sheet, or the inspections are not
# what its 67th and 68th leave, once: a row missing, altered or one too
# many, a letter that is not the one the file gives, a violation that
# waits for a notice, or settings of a host that take in a photograph
# from a person, or the agent's readings are not what its 69th leaves,
# once: another number of agents of that name than one, a reading of
# another round or by anything but the stand-in, another number of
# readings, of photographs with nothing found, with a finding proposed or
# that need a person, of proposals of a finding or to close, a proposal of
# the agent's that does not wait, a call of the agent's that ended other
# than `proposed`, a photograph a person marked, or a finding or a closing
# recorded as an agent's, or the owners' emails are not what its 70th and
# 71st leave, once: a row missing, altered or one too many, a stored
# letter that is not the one the file's parts give, or another number of
# emails than 17, of emails replied to than 4, of emails set aside than 1
# or of emails not finished than 12, or the budgets are not what its 72nd
# leaves, once: assoc-002 with another budget than those of 2025 and of
# 2026, assoc-001 or assoc-003 with another than that of 2025, a budget of
# any other association, one adopted on another day than the first of its
# year or by anyone but the system actor, or a later load that adopts,
# is refused or writes an audit entry for that step, or the three more
# kinds are not what its 73rd to 76th leave, once: a second file that is
# not the pinned one, a row of either file missing, altered or one too
# many, another number of rounds than 3 or of photographs than 250, a
# reading of another round than the two or by anything but the stand-in,
# another number of readings by outcome, of findings proposed than 19 or
# of closings proposed than 6, or one that does not wait, or the drafted
# replies are not what its 77th leaves, once: another number of agents
# named Owner reply agent than one, another number of drafts than ten,
# of drafts proposed than eight or of drafts that need a person than
# two, a draft by anything but the stand-in or with another disposition,
# a proposal of a draft that is not of `finalize_owner_reply`, not by
# that agent or does not wait, a call of the agent's that ended other
# than `proposed`, an email's status other than 2 new, 8 drafted, 2 that
# need a person, 4 replied and 1 set aside, or a reply or a setting
# aside carried out for an agent or the system, or the owner's questions
# are not what its 78th leaves, once: another number of questions or of
# readings than six, of logins than one, of answers or of replies than one,
# one by anyone but that manager, or a reading by anything but the
# stand-in, or the two requests to change a home are not what its 79th
# leaves, once: another number of agents named Architectural request agent
# than one, of requests or of the logins they are of than two, another
# number of readings than two or one by anything but the stand-in, a
# proposed day that is not that agent's or does not wait, or a day or a
# decision recorded; or the association of its 80th is not there once,
# with 82 homes, six documents and nothing asked for, read or recorded;
# or the reserve plans are not what its 81st leaves, once: another number
# of plans than one, or one of another association, month, version or
# maker, or whose 2029 or 2030 ends with another figure;
# or the bills picked for a blind check are not the three its 82nd leaves,
# or one is of another amount or does not wait;
# or another number of proposals that wait than 52; or a small document
# sent by hand is not answered 409 `document_entry_off`, a large one is
# answered anything else and its connection is not dropped, or one of them
# leaves no audit entry of its own, or one with a payload, or its marker
# stands in an answer;
# no_claim=how many large documents get an answer is printed and not held;
# the laptop's Docker, plain HTTP, one browser; nothing about
# Railway itself; every run starts from an empty volume, so a migration or
# a load on data an earlier commit wrote is not tried: the load of a
# database that holds the first twelve steps is
# server/world/tests/test_demo_year_and_packet.py's, on the small world,
# and that of one that holds the first 52, and of one whose questionnaires
# a visitor has finalized, changed or rejected, is
# server/agents/tests/test_lender_demo.py's; that of one that holds the
# first 53, and of one where a visitor made a packet of one of the two
# months or decided one of the two drafts, is
# server/agents/tests/test_report_demo.py's; that of one that holds the
# first 55, and of one where a visitor approved or rejected the steps of
# the close, is server/agents/tests/test_close_demo.py's; that of one that
# holds the first 59, and of one where a visitor recorded something for a
# vendor, is server/world/tests/test_vendor_records_demo.py's; that of one
# that holds the first 61, and of one where a visitor drafted or finalized
# the questionnaire of the 62nd, is
# server/agents/tests/test_return_by_demo.py's; that of one that holds the
# first 62, and of one where a visitor changed a name, removed one or
# named the member who had none, is
# server/world/tests/test_staff_names_demo.py's; that of one that holds
# the first 64, and of one where a visitor recorded a delivery, a
# ratification or a review of their own, reconciled the account again or
# made a second version of the packet, is
# server/signoffs/tests/test_demo.py's; that of one that holds the first
# 66, and of one where a visitor recorded a finding, made a notice, closed
# a violation or recorded a rule line again, is
# server/world/tests/test_inspections_demo.py's; that of one that holds
# the first 68, and of one where a visitor approved, rejected or marked
# what the agent left, started a round since or recorded a rule line
# again, is server/agents/tests/test_photograph_readings_demo.py's, which
# also holds which homes the readings and the proposals are of; that of
# one that holds the first 69, and of one where a visitor replied to an
# owner's email, set one aside, recorded an amendment that replaces a
# section a reply cites or took an email in under a key of the world's, is
# server/world/tests/test_owner_emails_demo.py's; that of one that holds
# the first 72, of one where a visitor started a round for the day of the
# world's third round or recorded a document under the standards' title
# before the four last steps first ran, where the load passes the line
# over with what rests on it, and of one where a visitor approved or
# rejected a proposal of the new round, is
# server/world/tests/test_more_kinds_demo.py's, at the small scale; the
# stand-in is no model, and what a model makes of a picture is `make
# eval-inspection-agent`'s; that of one that holds the first 76, of one
# where a visitor replied to a drafted email, rejected a drafted reply's
# proposal or recorded an amendment before the last step first ran, and
# which email holds which answer, is
# server/agents/tests/test_owner_reply_seed.py's and
# server/world/tests/test_owner_reply_demo.py's, at the small scale, and
# what a model makes of an email is `make eval-owner-reply-agent`'s;
# that of one that holds the first 78, of one where a visitor approved or
# dismissed a proposed day or decided a request, and which day each
# request's reading proposes, is
# server/world/tests/test_architectural_requests_demo.py's, at the small
# scale; that of one that holds the first 79, and of one where a visitor
# used the name of the 80th step's association, is
# server/world/tests/test_onboarding_demo.py's; that of one that holds
# the first 80, and of one where a visitor saved a plan of their own,
# recorded an amendment of a section the plan cites or took its maker's
# role away, is server/world/tests/test_reserve_plan_demo.py's;
# the 52 proposals that wait are not decided here, since that would use up
# what a visitor is to find, and those tests decide them; each run needs
# the npm registry, for the browser test's packages; the image is built and run
# for the laptop's processor; gunicorn takes the body off a `HEAD` answer
# itself, so the probe's `HEAD` check holds the server, and the view's own
# answer is H1-3's.
set -eu
cd "$(dirname "$0")/.."

W=/repo/var/world/seed-1-full
NAME="$(docker compose config | sed -n 's/^name: //p')"
[ -n "$NAME" ]
P="${CHECK_PROD_PROJECT:-$NAME-prod}"
C="docker compose -p $P -f docker-compose.prod.yml"
if [ "$P" = "$NAME" ]; then
  echo "check_prod: the project name '$P' is the development project's own; nothing was run" >&2; exit 1
fi
case "$($C config | sed -n 's/^name: //p')" in
  *-prod) ;;
  *) echo "check_prod: the project name '$P' does not end in -prod, or docker-compose.prod.yml did not load; nothing was run" >&2; exit 1 ;;
esac

dev_containers="$(docker compose ps -aq | sort)"
dev_volume="$(docker volume ls -q --filter "name=^${NAME}_dbdata$")"

# `down` and `build` alone leave out what is under a profile: a service's
# image, and a volume only such a service uses.
$C --profile release --profile e2e down -v
$C --profile release build
# The release runs an image of its own name: it must be this run's build too.
[ "$(docker image inspect -f '{{json .RootFS.Layers}}' "$P-prod-release")" = "$(docker image inspect -f '{{json .RootFS.Layers}}' "$P-prod-app")" ]

# The image, before anything runs in it.
[ "$(docker image inspect -f '{{json .Config.Entrypoint}}' "$P-prod-app")" = "null" ]
docker image inspect -f '{{json .Config.Cmd}}' "$P-prod-app" | grep -q '^\["/bin/sh","-c","python manage.py wait_for_migrations && exec gunicorn '
if docker image inspect -f '{{json .Config.Cmd}}' "$P-prod-app" | grep -q -- '--reload'; then
  echo "check_prod: the image's command holds --reload" >&2; exit 1
fi
docker image inspect -f '{{json .Config.Cmd}}' "$P-prod-app" | grep -q -- '--forwarded-allow-ips \\"\\""\]$'
docker image inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$P-prod-app" | grep -qx 'HA_HTTPS=1'
docker image inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$P-prod-app" | grep -qx 'PYTHONUNBUFFERED=1'
docker image inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$P-prod-app" | grep -qx 'PGCONNECT_TIMEOUT=5'
$C run --rm --no-deps prod-app sh -c 'test -f /repo/web/dist/index.html && ls /repo/web/dist/assets | grep -q . && [ "$(ls -A /repo | tr "\n" " ")" = "server var web " ] && [ "$(ls -A /repo/web)" = "dist" ] && test -z "$(find /repo -name node_modules -o -name ".env*" -o -name __pycache__ -o -name .mypy_cache -o -name .pytest_cache -o -name .ruff_cache -o -name .hypothesis -o -name test-results -o -name tests -o -name conftest.py | head -n 1)" && test -z "$(ls -A /repo/var)" && find /opt/venv -name "*.pyc" | head -n 1 | grep -q . && test -w "$HOME" && ! test -w /repo/server && ! test -w /repo/web/dist && ! python -c "import pytest" 2>/dev/null && ! python -c "import ruff" 2>/dev/null && [ "$(id -u)" = 10001 ]'
$C run --rm --no-deps prod-app python -c 'import importlib.util, sys; sys.exit(0 if all(importlib.util.find_spec(name) is None for name in ("langgraph", "langchain_core", "langsmith")) else 1)'

# The settings load as a host's service loads them: with the image's own
# HA_HTTPS=1, which this Compose file turns off, and the variables a host
# gives each service: the app, the app at its first deploy, before its
# address exists, and the release. The values are made up and protect
# nothing: `check` opens no connection. Each service's settings, loaded
# so, take in no photograph from a person
# (docs/specs/m4-7-1-inspections.md): a host is given no
# HA_PHOTOGRAPH_UPLOADS, and the settings refuse to load with it set. Nor
# a document (docs/specs/m5-1-association-onboarding.md): a host is given
# no HA_DOCUMENT_ENTRY, and the settings refuse that one too.
UPLOADS_OFF='import sys; from django.conf import settings; sys.exit(0 if settings.PHOTOGRAPH_UPLOADS is False and settings.DOCUMENT_ENTRY is False else 1)'
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_PUBLIC_HOSTS=demo.example.com,healthcheck.railway.app -e HA_PUBLIC_ORIGINS=https://demo.example.com prod-app python manage.py check
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_PUBLIC_HOSTS=demo.example.com,healthcheck.railway.app -e HA_PUBLIC_ORIGINS=https://demo.example.com prod-app python manage.py shell -c "$UPLOADS_OFF"
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_PUBLIC_HOSTS=healthcheck.railway.app -e HA_PUBLIC_ORIGINS= prod-app python manage.py check
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_PUBLIC_HOSTS=healthcheck.railway.app -e HA_PUBLIC_ORIGINS= prod-app python manage.py shell -c "$UPLOADS_OFF"
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_DB_OWNER_PASSWORD=check-prod-owner -e HA_STAFF_PASSWORD=check-prod-staff -e HA_DEMO_DATA=1 prod-release python manage.py check
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_DB_OWNER_PASSWORD=check-prod-owner -e HA_STAFF_PASSWORD=check-prod-staff -e HA_DEMO_DATA=1 prod-release python manage.py shell -c "$UPLOADS_OFF"
# A hosted copy runs no work by itself (docs/specs/s2-work-on-temporal.md):
# under the image's own HA_HTTPS=1 `manage.py work` exits 1 with the line of
# its refusal, in a container that has no database and no Temporal server
# to ask.
WORK_REFUSED='python manage.py work --company 00000000-0000-4000-8000-000000000000 --once 2>&1; echo "exit $?"'
[ "$($C run --rm --no-deps -T -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_PUBLIC_HOSTS=demo.example.com,healthcheck.railway.app -e HA_PUBLIC_ORIGINS=https://demo.example.com prod-app sh -c "$WORK_REFUSED" | tr '\n' '|')" = "CommandError: work: a hosted copy runs no work by itself|exit 1|" ]

# The app is started before anything is migrated, and must wait.
$C up -d --wait prod-db
$C up -d prod-app
app="$($C ps -q prod-app)"
started="$(docker inspect -f '{{.State.StartedAt}}' "$app")"
# The database publishes no port, and the app its own on this machine only.
[ "$(docker inspect -f '{{json .HostConfig.PortBindings}}' "$($C ps -q prod-db)")" = "{}" ]
docker inspect -f '{{json .HostConfig.PortBindings}}' "$app" | grep -q '^{"8080/tcp":\[{"HostIp":"127\.0\.0\.1","HostPort":"[0-9][0-9]*"}\]}$'
sleep 10
$C exec -T prod-app python -m homeagent.probe --closed-port 8080
# Not only is the port closed: the app has said that it is waiting.
$C logs prod-app 2>&1 | grep -q 'wait_for_migrations: waiting'
$C run --rm prod-release
$C up -d --wait prod-app
[ "$($C ps -q prod-app)" = "$app" ]
[ "$(docker inspect -f '{{.State.StartedAt}}' "$app")" = "$started" ]

# A second release, on a new disk: it only migrates. The load that follows
# must find everything there and add 28 audit entries and no more. They are
# the matchings: a month's reconciliation matches each of its two bank
# statements under a key that holds the state of the books, so the two
# matchings of a month execute once more at the load after the one that
# reconciled it, match no line, and are replays from then on. Fourteen
# months are reconciled, two of assoc-001 and twelve of assoc-002. A third
# load after it must execute nothing at all. On a database that an earlier
# list of twelve steps loaded the numbers are others: the first whole load
# executes the four matchings of assoc-001, the commands of the forty new
# steps and the packet, the second the 24 matchings of assoc-002, the third
# nothing. The numbers were measured by a run of this script
# (docs/progress/h2-demo.md). The step of the lender questionnaires
# executes five commands at the first load and none after it, so the 28 and
# the 0 are what they were (docs/progress/m4-agent-6.md); and so do the two
# steps of the drafted board reports, five between them
# (docs/progress/m4-agent-4.md), and the four of the close desk, which at
# a later load find the replay, the budget and the two statements as
# replays and the month's steps waiting (docs/progress/m4-agent-5.md). And
# so do the two steps of who checked and what was sent, which execute
# three commands at the first load and at a later one find a delivery and
# a ratification of the packet and a review of the reconciliation there,
# and send nothing: not a replay either, so they add no entry
# (docs/progress/r1-who-checked-and-what-was-sent.md). And so does the
# step of the agent that reads the photographs, which makes 118 calls at
# the first load, each with its audit entry, 13 of them ending `proposed`,
# and none at a later one: it takes up the photographs that have neither
# a reading nor a finding, of which there are none then, and proposes no
# closing where one waits (docs/specs/m4-7-2-photograph-reading.md). And
# so do the two steps of the owners' emails, which execute 22 commands at
# the first load, one for each line of the file the first of them writes,
# 17 as the system actor and 5 as a staff member, and at a later one issue
# the 17 emails again as replays and send nothing for the five other
# lines, whose own rows are there: a replay writes no entry
# (docs/specs/m4-2-1-owner-emails.md). And so does the step of the second
# budget, which executes one command at the first load, the adoption of
# the world's budget for 2026 for assoc-002, and at a later one finds that
# budget there and sends nothing: not a replay either, so it adds no entry
# (docs/specs/m3-4-where-the-assessments-go.md). So the 28 and the 0 are
# what they were.
#
# Then, in the same container: the books and the statements of the two
# closed months of assoc-001, the documents, the books and the statements
# of December 2025 of assoc-002 and its year end; the demo's packet made
# once more, which must say that it was a replay; and the database, read
# with the company set, which must hold exactly one packet, that of
# assoc-001 for 2025-02, version 1, with no note, made by the staff member
# the world assigns that association, an open March 2025 of assoc-001, and
# exactly 52 proposals that wait: the four of invoices, the draft of a lender
# questionnaire, the packets of the two drafted board reports, the
# seven steps of the close of January 2025 of assoc-003, the nineteen
# findings and the six closings the Inspection agent proposed, the
# eight replies the Owner reply agent drafted, the three answers the
# homeowner assistant proposed and the two days the architectural request
# agent proposed. None is
# decided here: they are what a visitor is to find. And the two lender
# questionnaires of the demo's fifty-third step, each
# from the same lender, received on 2025-03-10, with five questions, taken
# in by the system, for the first home of assoc-001 and of assoc-002: the
# first has one draft, by the stand-in, as of February 2025, whose proposal
# to finalize it waits; the second has no draft, although its association
# has closed months; and there is no answer sheet. Neither holds a
# return-by day or a contact. And the one of the demo's sixty-second step
# (docs/specs/w1-when-it-is-due.md): from the world's second lender,
# received on 2025-03-12, to be returned by 2025-03-26, with its made-up
# contact, a name, an address at example.com and a phone number, with
# five questions, taken in by the system, for the second home of
# assoc-002 in key order, with no draft: it is new, so it adds none to the
# proposals that wait. And the two drafts of
# the demo's fifty-fourth and fifty-fifth steps and no other: January 2025
# of assoc-001 and December 2025 of assoc-002, each drafted by the
# stand-in, each with a pending proposal of make_board_packet. And what
# the demo's 56th to 59th steps leave at the close desk: January 2025 of
# assoc-003 is open, the company holds one preparation, of that month,
# `prepared`, number 1, whose seven proposals are pending in the order of
# the steps, and nothing of the close is carried out: the association has
# no match, no reconciliation and no bank's item in its journal. And what
# the demo's 60th and 61st steps leave: the vendors' records, which
# `verify_vendor_records` holds to the file row by row, and of which the
# company holds as many tax forms, certificates and licenses as the file
# has lines of each kind, and no more. And what the demo's 63rd and 64th
# steps leave: the staff's names, which `verify_staff_names` holds to the
# file, staff member by staff member, and of which the company holds nine,
# as many as the file has lines, with the read-only member, whom the file
# gives none, holding none. And what the demo's 65th and 66th steps leave
# (docs/specs/r1-who-checked-and-what-was-sent.md, part 10), each recorded
# by the staff member the world assigns assoc-001: exactly one delivery,
# of the demo's packet, by `email`, to "The board of directors", on the
# UTC day that packet was made, read from the packet's own row; exactly
# one ratification, of that packet, on that day; exactly one review, of
# the earliest reconciliation, by id, of the statement of February 2025 of
# the bank account of assoc-001 named "Operating account", so the reserve
# account's has none; and no delivery of an answer sheet, since the demo
# holds no answer sheet. And what the demo's 67th and 68th steps leave
# (docs/specs/m4-7-1-inspections.md): the inspections, which
# `verify_inspections` holds to the file row by row, each letter by its
# SHA-256, and of which the company holds as many rule lines as the file
# has, 2 rounds, 200 photographs, each with its bytes and none withdrawn,
# 16 findings, 14 violations, 15 notices and 2 closings; and no violation
# waits for a notice, by the one rule of a violation's status. Those two
# steps execute 370 commands at the first load and none after it, and a
# replay writes no entry, so the 28 and the 0 are what they were. And what
# the demo's 69th step leaves (docs/specs/m4-7-2-photograph-reading.md):
# one agent named "Inspection agent"; 98 readings, each of the round of
# assoc-001 walked on 2025-03-10 and by the stand-in: 88 with nothing
# found, 7 with a finding proposed and 3 that need a person; 7 proposals
# of `record_inspection_finding` and 6 of `close_violation`, each pending;
# the agent's own calls, 7 and 6, each ended `proposed` and no other; no
# photograph a person marked as looked at; and nothing carried out for the
# agent: no finding and no closing is recorded as an agent's, and the 16
# findings, the 14 violations and the 2 closings above are the world's.
# The database is read once, after every step, so what it must hold of the
# inspections and of the agent is what those three steps leave with what
# the 73rd to the 76th add, below.
# And what the demo's 70th and 71st steps leave
# (docs/specs/m4-2-1-owner-emails.md): the owners' emails, which
# `verify_owner_emails` holds to the file row by row, each stored letter
# to the one the file's parts and the sections of documents.jsonl give,
# and of which the company holds 17: by the one rule of an email's status
# (server/correspondence/status.py) 4 replied, 1 set aside and 12 not
# finished. None is a proposal, so the proposals that wait are what they
# were.
# And what the demo's 72nd step leaves
# (docs/specs/m3-4-where-the-assessments-go.md): the budgets of the
# company, every one, each with its association, the first month of its
# year, the day it was adopted and who adopted it: assoc-002 holds exactly
# two, of 2025 and of 2026, and assoc-001 and assoc-003 one each, of 2025,
# each adopted on the first day of its year by the system actor, and no
# other association holds one. A budget posts nothing, so the books and
# the statements checked above are what they were, and no month of 2026
# is closed.
# And what the demo's 73rd to 76th steps leave
# (docs/specs/m4-7-3-three-more-kinds.md): the standards of upkeep, which
# `verify_documents` with `--also documents-2.jsonl` holds to both
# documents files together, and the rule lines of the three new kinds and
# the round of 2025-05-12 of assoc-001 with its 50 photographs, which
# `verify_inspections` with `--also inspections-2.jsonl` holds to both
# inspections files row by row; so the company holds the rule lines of
# both files, 95 of them of the second, 3 rounds and 250 photographs, each
# with its bytes and none withdrawn, and the findings, the violations, the
# notices and the closings it held. And the agent's reading of that round,
# by the stand-in, against the six rules in force: 50 readings more, 38
# with nothing found, 11 with a finding proposed and 1 that needs a
# person, and 12 proposals of `record_inspection_finding` more, each
# pending, and no proposal to close more; so with the 69th step's the
# readings are of the two rounds, 126 with nothing found, 18 with a
# finding proposed and 4 that need a person, the agent's proposals are 19
# of a finding and 6 to close, its own calls 19 and 6, each ended
# `proposed`, and 36 proposals waited with them. Those four steps execute
# 243 commands at the first load, 181 of the two loads and 62 of the seed,
# and none after it, and a replay writes no entry, so the 28 and the 0 are
# what they were.
# And what the demo's 77th step leaves
# (docs/specs/m4-2-2-owner-reply-agent.md): the Owner reply agent's drafts
# of the world's owners' emails that nobody has finished, by the stand-in,
# which is handed what the world's own file says each email asks. Of the
# twelve, the two from an address on no owner's record of a home are
# passed over and stay new; ten are drafted: eight wait as a proposal of
# `finalize_owner_reply`, the five questions on a fact that the world did
# not reply to, the question on what is owed, the question on a payment
# and the email of the owner of two homes, and two need a person, the
# broken light and the complaint, each with nothing to cite. So the
# company holds one agent named Owner reply agent, those ten drafts, each
# by the stand-in, eight proposals by that agent, each pending, eight
# calls of the agent's, each ended `proposed`, and the emails by the one
# rule of their status: 2 new, 8 drafted, 2 that need a person, 4 replied
# and 1 set aside, twelve of them still not finished, as
# `verify_owner_emails` and the count above have it; and no reply and no
# setting aside was carried out for an agent or the system. With the
# eight, 44 proposals wait. The step executes 19 commands at the first
# load, one that makes the agent, eight that propose and ten that record
# a draft, and none after it, so the 28 and the 0 are what they were.
# And the questions of an owner, as the 78th step leaves them
# (docs/specs/m4-3-homeowner-assistant.md): one owner of one home of
# assoc-001 holds a login and asked six questions, each read once by the
# stand-in; what is owed, the last payment and the pets wait as proposals
# of `post_assistant_answer`, which makes the 44 proposals 47; the roof was
# approved, and the road replied to, by the manager the world assigns; and
# the key needs a person. The step leaves 22
# audit entries at the first load, one for the invite, one for the login,
# one for the agent, six questions, four proposals, six readings, two for
# the approval and one for the reply, and none after it, so the 28 and the
# 0 are what they were.
# And the two requests to change a home, as the 79th step leaves them
# (docs/specs/m4-8-architectural-request-agent.md): one of the owner of one
# home of assoc-003, whom the step gives a login, the second there is, for a
# metal roof, and one of the owner of assoc-001 of the 78th step, for a
# pergola. Each is read once by the stand-in, by the one agent named
# Architectural request agent, and each reading holds a day to decide by
# that waits as a proposal of `record_architectural_decide_by_day`, which
# makes the 47 49; no day and no decision is recorded.
# The step leaves 9 audit entries at the first load, one for the invite, one
# for the login, one for the agent, two requests, two proposals and two
# readings, and none after it, so the 28 and the 0 are what they were.
# And one association more, as the 80th step leaves it
# (docs/specs/m5-1-association-onboarding.md): Quillmere Commons, with 82
# homes, five documents and an amendment, and nothing asked for, read or
# recorded, so the 49 stay 49. Of all associations none holds a rule. The
# step leaves 89 audit entries at the first load, one for the association,
# one for each home and one for each document, and none after it, so the 28
# and the 0 are what they were.
# And the reserve plan, as the 81st step leaves it
# (docs/specs/f1-reserve-fund-planner.md): one plan of assoc-002, its first
# version, from December 2025, saved by the manager the world assigns that
# association. As it is, 2029 ends with 9,451.85 and 2030 with 4,503.56
# below zero. No proposal waits for it. The step leaves 1 audit entry at the
# first load and none after it, so the 28 and the 0 are what they were.
# And the
# inbox, as the demo's steps
# leave it (docs/specs/i2-a-next-step-in-the-inbox.md, part 10, and
# docs/specs/a1-agent-track-record.md): its six emails read by the one rule
# of a status, `demo:1` proposed, `demo:2` and `demo:3` needing a person, and
# the three of the 82nd step proposed, which makes the 49 the 52 that wait in
# all, each picked for a blind check and each of 1,250.00: the step itself
# ends well where it did not get them, so it is held here;
# by the one rule of the mark exactly one pair of
# one sender and one invoice number, `demo:1` and `demo:2`; and nothing a
# person did: no row of `email_handling` and no row of `different_invoices`.
#
# A step stood here until the due days came: as the owner it took the
# agents' app back to `0005_close_desk` and forward again, to show that the
# inbox's migration left the emails, the codings and the proposals as they
# were on a database that holds data. It was for the one release that
# carried that migration, which the hosted copy now holds. Taking one
# migration of an app back takes every later one back with it, so with a
# later migration the step dropped what the demo's later steps stored. It
# was taken out (docs/specs/w1-when-it-is-due.md, "Amended at the merge").
$C run --rm -e HA_DEMO_DATA=0 prod-release sh -c "python manage.py release \
  && python manage.py load_demo --expect-replay --expect-entries 28 \
  && python manage.py load_demo --expect-replay --expect-entries 0 \
  && python manage.py verify_ledger --dir $W --association assoc-001 --period 2025-01 --expect-replay \
  && python manage.py verify_statements --dir $W --association assoc-001 --period 2025-01 \
  && python manage.py verify_ledger --dir $W --association assoc-001 --period 2025-02 --expect-replay \
  && python manage.py verify_statements --dir $W --association assoc-001 --period 2025-02 \
  && python manage.py verify_documents --dir $W --expect-replay --also documents-2.jsonl \
  && python manage.py verify_vendor_records --dir $W --expect-replay \
  && python manage.py verify_staff_names --dir $W --expect-replay \
  && python manage.py verify_inspections --dir $W --expect-replay --also inspections-2.jsonl \
  && python manage.py verify_owner_emails --dir $W --expect-replay \
  && python manage.py verify_ledger --dir $W --association assoc-002 --period 2025-12 --expect-replay \
  && python manage.py verify_statements --dir $W --association assoc-002 --period 2025-12 \
  && python manage.py verify_year_end --dir $W --association assoc-002 --year 2025 \
  && made=\$(python manage.py make_packet --dir $W --association assoc-001 --period 2025-02) \
  && echo \"\$made\" \
  && [ \"\$made\" = 'assoc-001 2025-02: make_board_packet ended executed (replayed)' ] \
  && python manage.py shell -c \"
import datetime, json, sys
from collections import Counter
from uuid import UUID
from django.db import connection, transaction
from accounts.models import StaffUser
from actions.models import Agent, Proposal
from agents import duplicates
from agents.api import email_status
from agents.models import BoardReportDraft, ClosePreparation, DifferentInvoices, EmailHandling, InboundEmail, InvoiceCoding, LenderQuestionnaire, QuestionnaireAnswerSheet, QuestionnaireDraft
from architectural.models import ArchitecturalDecideBy, ArchitecturalDecision, ArchitecturalReading, ArchitecturalRequest
from architectural.status import requests_with_status
from assistant.models import AssistantAnswer, AssistantReading, OwnerQuestion, OwnerQuestionHandling, PersonAsked
from assistant.status import OWNER_QUESTION_STATUSES, owner_questions_with_status
from audit.models import AuditEntry
from correspondence.models import OwnerEmail, OwnerReplyDraft
from correspondence.status import OWNER_EMAIL_STATUSES, owner_emails_not_finished, owner_emails_with_status
from inspections.models import InspectionFinding, InspectionPhotograph, InspectionPhotographImage, InspectionPhotographWithdrawal, InspectionRound, InspectionRule, PhotographLook, PhotographReading, PhotographReadingProposal, Violation, ViolationClosing, ViolationClosingProposal, ViolationNotice
from inspections.status import VIOLATION_STATUS_JOINS, VIOLATION_WAITING_SQL
from ledger.models import BankMatch, BankReconciliation, Budget, JournalEntry, Period
from documents.models import Document
from onboarding.models import AssociationRule, SheetReading, SheetRequest
from tenancy.models import Association, Unit
from packets.models import BoardPacket
from portal.models import PortalUser
from reserves.models import ReservePlan
from signoffs.models import AnswerSheetDelivery, PacketDelivery, PacketRatification, ReconciliationReview
from tenancy.context import set_company
from vendors.models import VendorInsuranceCertificate, VendorLicense, VendorTaxForm

world = json.load(open('$W/world.json'))
ids = json.load(open('$W/id-map.json'))
records = [json.loads(line)['record'] for line in open('$W/vendor-records.jsonl')]
staff_names = [json.loads(line)['key'] for line in open('$W/staff-names.jsonl')]
inspection_lines = [json.loads(line)['type'] for line in open('$W/inspections.jsonl')]
inspection_lines_2 = [json.loads(line)['type'] for line in open('$W/inspections-2.jsonl')]
association = ids['associations']['assoc-001']
second = ids['associations']['assoc-002']
third = ids['associations']['assoc-003']
seven = ['match_bank_statement', 'record_bank_item', 'reconcile_bank_account', 'match_bank_statement', 'record_bank_item', 'reconcile_bank_account', 'close_period']
homes = [ids['units'][min(unit['key'] for unit in world['units'] if unit['association'] == key)] for key in ('assoc-001', 'assoc-002')] + [ids['units'][sorted(unit['key'] for unit in world['units'] if unit['association'] == 'assoc-002')[1]]]
assigned = [row['staff'] for row in world['staff_assignments'] if row['association'] == 'assoc-001']
assigned_second = [row['staff'] for row in world['staff_assignments'] if row['association'] == 'assoc-002']
with transaction.atomic():
    set_company(UUID(ids['company']))
    packets = [
        (str(packet.association_id), str(packet.period.first_day), packet.version, packet.note, packet.made_by_type, str(packet.made_by_id))
        for packet in BoardPacket.objects.select_related('period')
    ]
    march = list(Period.objects.filter(association_id=association, first_day='2025-03-01').values_list('status', flat=True))
    pending = Proposal.objects.filter(status='pending').count()
    questionnaires = [
        (str(one.association_id), str(one.unit_id), one.lender_name, str(one.received_date), len(one.questions), one.received_by_type, str(one.return_by) if one.return_by else None, one.contact_name, one.contact_email, one.contact_phone)
        for one in LenderQuestionnaire.objects.order_by('created_at', 'id')
    ]
    drafts = [
        (str(draft.questionnaire.association_id), draft.outcome, str(draft.as_of_period.first_day), draft.model, draft.proposal.command_name, draft.proposal.status)
        for draft in QuestionnaireDraft.objects.select_related('questionnaire', 'as_of_period', 'proposal')
    ]
    sheets = QuestionnaireAnswerSheet.objects.count()
    reports = [
        (str(report.association_id), str(report.period.first_day), report.outcome, report.model, report.proposal.command_name if report.proposal else None, report.proposal.status if report.proposal else None)
        for report in BoardReportDraft.objects.select_related('period', 'proposal').order_by('period__first_day')
    ]
    january = list(Period.objects.filter(association_id=third, first_day='2025-01-01').values_list('status', flat=True))
    proposals = {str(proposal.id): proposal for proposal in Proposal.objects.filter(association_id=third)}
    preparations = [
        (str(one.association_id), str(one.period.first_day), one.number, one.outcome, one.reason, [(step['command'], proposals[step['proposal_id']].command_name, proposals[step['proposal_id']].status) for step in one.steps])
        for one in ClosePreparation.objects.select_related('period')
    ]
    carried_out = (BankMatch.objects.filter(association_id=third).count(), BankReconciliation.objects.filter(association_id=third).count(), JournalEntry.objects.filter(association_id=third, kind='bank_item').count())
    vendor_records = (VendorTaxForm.objects.count(), VendorInsuranceCertificate.objects.count(), VendorLicense.objects.count())
    staff_named = (StaffUser.objects.count(), StaffUser.objects.filter(name__isnull=False).count())
    read_only = list(StaffUser.objects.filter(role='read_only').values_list('email', 'name'))
    emails = list(InboundEmail.objects.order_by('source_key'))
    codings = {coding.email_id: coding for coding in InvoiceCoding.objects.select_related('proposal')}
    to_check = [
        (coding.email.source_key, coding.model, coding.proposal.status, coding.proposal.payload['invoice_number'], coding.proposal.payload['amount_cents'])
        for coding in InvoiceCoding.objects.filter(drawn=True).select_related('email', 'proposal').order_by('email__source_key')
    ]
    handled = {handling.email_id: handling.kind for handling in EmailHandling.objects.all()}
    inbox = [
        (email.source_key, email_status(handled.get(email.id), codings[email.id].outcome if email.id in codings else None, codings[email.id].proposal.status if email.id in codings and codings[email.id].proposal else None))
        for email in emails
    ]
    named = [(email.source_key, duplicates.names(email.from_address, email.body)) for email in emails]
    marked = [(first, second) for first, one in named for second, other in named if first < second and duplicates.is_pair(one, other)]
    finished = EmailHandling.objects.count()
    different = DifferentInvoices.objects.count()
    made_on = [str(packet.created_at.astimezone(datetime.UTC).date()) for packet in BoardPacket.objects.all()]
    deliveries = [
        (str(one.packet.association_id), str(one.packet.period.first_day), one.packet.version, str(one.given_on), one.method, one.given_to, str(one.recorded_by_id))
        for one in PacketDelivery.objects.select_related('packet__period')
    ]
    ratifications = [
        (str(one.packet.association_id), str(one.packet.period.first_day), one.packet.version, str(one.ratified_on), str(one.recorded_by_id))
        for one in PacketRatification.objects.select_related('packet__period')
    ]
    operating = [str(one) for one in BankReconciliation.objects.filter(association_id=association, statement__bank_account__name='Operating account', statement__period__first_day='2025-02-01').order_by('id').values_list('id', flat=True)]
    reviews = [(str(one.reconciliation_id), str(one.reviewed_by_id)) for one in ReconciliationReview.objects.all()]
    sheets_sent = AnswerSheetDelivery.objects.count()
    inspections = (InspectionRule.objects.count(), InspectionRound.objects.count(), InspectionPhotograph.objects.count(), InspectionPhotographImage.objects.count(), InspectionPhotographWithdrawal.objects.count(), InspectionFinding.objects.count(), Violation.objects.count(), ViolationNotice.objects.count(), ViolationClosing.objects.count())
    with connection.cursor() as cursor:
        cursor.execute('SELECT count(*) FROM violation v ' + VIOLATION_STATUS_JOINS + ' WHERE TRUE' + VIOLATION_WAITING_SQL)
        to_notice = cursor.fetchone()[0]
    inspection_agents = list(Agent.objects.filter(name='Inspection agent').values_list('id', flat=True))
    read_of = sorted({(str(of), str(day), model) for of, day, model in PhotographReading.objects.values_list('photograph__round__association_id', 'photograph__round__walked_on', 'model')})
    readings = sorted(Counter(PhotographReading.objects.values_list('outcome', flat=True)).items())
    proposed_findings = sorted(Counter(PhotographReadingProposal.objects.values_list('proposal__command_name', 'proposal__status')).items())
    proposed_closings = sorted(Counter(ViolationClosingProposal.objects.values_list('proposal__command_name', 'proposal__status')).items())
    of_the_agent = Proposal.objects.filter(proposed_by_agent_id__in=inspection_agents).count()
    agent_calls = sorted(Counter(AuditEntry.objects.filter(actor_type='agent', actor_id__in=inspection_agents).values_list('command_name', 'outcome')).items())
    looked_at = PhotographLook.objects.count()
    by_an_agent = (InspectionFinding.objects.filter(recorded_by_type='agent').count(), ViolationClosing.objects.filter(closed_by_type='agent').count())
    owner_emails = (OwnerEmail.objects.count(), OwnerEmail.objects.filter(owner_emails_with_status('replied')).count(), OwnerEmail.objects.filter(owner_emails_with_status('set_aside')).count(), OwnerEmail.objects.filter(owner_emails_not_finished()).count())
    reply_agents = list(Agent.objects.filter(name='Owner reply agent').values_list('id', flat=True))
    reply_drafts = sorted(Counter(OwnerReplyDraft.objects.values_list('outcome', 'disposition', 'model')).items())
    drafted_replies = sorted(Counter((command, status, by in reply_agents) for command, status, by in OwnerReplyDraft.objects.filter(proposal__isnull=False).values_list('proposal__command_name', 'proposal__status', 'proposal__proposed_by_agent_id')).items())
    of_the_reply_agent = Proposal.objects.filter(proposed_by_agent_id__in=reply_agents).count()
    reply_agent_calls = sorted(Counter(AuditEntry.objects.filter(actor_type='agent', actor_id__in=reply_agents).values_list('command_name', 'outcome')).items())
    owner_email_statuses = [(status, OwnerEmail.objects.filter(owner_emails_with_status(status)).count()) for status in OWNER_EMAIL_STATUSES]
    replies_not_a_persons = AuditEntry.objects.filter(actor_type__in=['agent', 'system'], command_name__in=['finalize_owner_reply', 'set_owner_email_aside'], outcome='executed').count()
    assistants = list(Agent.objects.filter(name='Homeowner assistant').values_list('id', flat=True))
    questions = (OwnerQuestion.objects.count(), OwnerQuestion.objects.values('portal_user_id').distinct().count(), PortalUser.objects.count(), PersonAsked.objects.count())
    question_readings = sorted(Counter(AssistantReading.objects.values_list('outcome', 'disposition', 'model')).items())
    question_proposals = sorted(Counter((status, by in assistants) for status, by in Proposal.objects.filter(command_name='post_assistant_answer').values_list('status', 'proposed_by_agent_id')).items())
    question_answers = [(one.question.text, str(one.staff_user_id)) for one in AssistantAnswer.objects.select_related('question')]
    question_replies = [(one.question.text, one.kind, str(one.staff_user_id)) for one in OwnerQuestionHandling.objects.select_related('question')]
    question_statuses = [(status, OwnerQuestion.objects.filter(owner_questions_with_status(status)).count()) for status in OWNER_QUESTION_STATUSES]
    request_agents = list(Agent.objects.filter(name='Architectural request agent').values_list('id', flat=True))
    requests = [(str(one.association_id), one.kind, one.text) for one in ArchitecturalRequest.objects.order_by('created_at', 'id')]
    requests_of = (ArchitecturalRequest.objects.values('portal_user_id').distinct().count(), ArchitecturalRequest.objects.filter(requests_with_status('waiting')).count())
    request_readings = sorted(Counter(ArchitecturalReading.objects.values_list('outcome', 'disposition', 'model')).items())
    request_days = sorted(Counter((status, by in request_agents) for status, by in Proposal.objects.filter(command_name='record_architectural_decide_by_day').values_list('status', 'proposed_by_agent_id')).items())
    requests_handled = (ArchitecturalDecideBy.objects.count(), ArchitecturalDecision.objects.count())
    budgets = sorted((str(of), str(first_month), str(adopted_on), by) for of, first_month, adopted_on, by in Budget.objects.values_list('association_id', 'first_month', 'adopted_on', 'adopted_by_type'))
    added = [(Unit.objects.filter(association_id=one).count(), Document.objects.filter(association_id=one).count()) for one in Association.objects.filter(name='Quillmere Commons').values_list('id', flat=True)]
    rule_sheets = (Association.objects.count(), SheetRequest.objects.count(), SheetReading.objects.count(), AssociationRule.objects.count())
    reserve_plans = [
        (str(plan.association_id), str(plan.period.first_day), plan.version, plan.name, plan.made_by_type, str(plan.made_by_id), [(year['year'], year['closing_cents']) for year in plan.content['as_it_is']['years'] if year['year'] in (2029, 2030)])
        for plan in ReservePlan.objects.select_related('period')
    ]
made = made_on[0] if len(made_on) == 1 else None
manager = ids['staff'][assigned[0]] if assigned else None
found = {'the homes and the documents of the association added last': added, 'associations, and what of their documents was asked for, read and recorded': rule_sheets, 'emails of the inbox': inbox, 'bills picked for a blind check': to_check, 'possible duplicates': marked, 'emails a person finished': finished, 'pairs a person called different': different, 'tax forms, certificates and licenses of the vendors': vendor_records, 'staff members, and those of them with a name': staff_named, 'the read-only member': read_only, 'packets': packets, 'march of assoc-001': march, 'pending proposals': pending, 'lender questionnaires': questionnaires, 'their drafts': drafts, 'answer sheets': sheets, 'drafted board reports': reports, 'january of assoc-003': january, 'preparations of a close': preparations, 'matches, reconciliations and bank items of assoc-003': carried_out, 'deliveries of a packet': deliveries, 'ratifications of a packet': ratifications, 'reviews of a reconciliation': reviews, 'answer sheets sent': sheets_sent, 'rule lines, rounds, photographs, pictures, withdrawals, findings, violations, notices and closings': inspections, 'violations that wait for a notice': to_notice, 'agents named Inspection agent': len(inspection_agents), 'the rounds its readings are of, and the model': read_of, 'its readings by outcome': readings, 'the findings it proposed': proposed_findings, 'the closings it proposed': proposed_closings, 'its proposals': of_the_agent, 'its own calls': agent_calls, 'photographs a person marked as looked at': looked_at, 'findings and closings recorded as of an agent': by_an_agent, 'emails of owners, and those of them replied to, set aside and not finished': owner_emails, 'agents named Owner reply agent': len(reply_agents), 'its drafts by outcome, disposition and model': reply_drafts, 'the replies it proposed, each with its state and whether it is that agent own': drafted_replies, 'the proposals of the Owner reply agent': of_the_reply_agent, 'the calls of the Owner reply agent': reply_agent_calls, 'emails of owners by status': owner_email_statuses, 'replies and settings aside carried out for an agent or the system': replies_not_a_persons, 'agents named Homeowner assistant': len(assistants), 'questions of owners, the logins they are of, the logins there are and the owners who asked for a person': questions, 'its readings of them by outcome, disposition and model': question_readings, 'the answers it proposed, by state and whether they are that agent own': question_proposals, 'answers posted, and by whom': question_answers, 'what a person did with a question': question_replies, 'questions of owners by status': question_statuses, 'agents named Architectural request agent': len(request_agents), 'requests to change a home': requests, 'the logins they are of, and those of them that wait': requests_of, 'the readings of them by outcome, disposition and model': request_readings, 'the days proposed, by state and whether they are that agent own': request_days, 'days and decisions recorded for them': requests_handled, 'budgets, each with its association, its first month, the day it was adopted and who adopted it': budgets, 'reserve plans, each with who saved it and what 2029 and 2030 end with': reserve_plans}
wanted = {
    'emails of the inbox': [('check:1', 'proposed'), ('check:2', 'proposed'), ('check:3', 'proposed'), ('demo:1', 'proposed'), ('demo:2', 'needs_person'), ('demo:3', 'needs_person')],
    'bills picked for a blind check': [('check:1', 'stand-in', 'pending', 'CHECK-0001', 125000), ('check:2', 'stand-in', 'pending', 'CHECK-0002', 125000), ('check:3', 'stand-in', 'pending', 'CHECK-0003', 125000)],
    'possible duplicates': [('demo:1', 'demo:2')],
    'emails a person finished': 0,
    'pairs a person called different': 0,
    'tax forms, certificates and licenses of the vendors': tuple(records.count(kind) for kind in ('tax_form', 'insurance', 'license')),
    'staff members, and those of them with a name': (10, 9),
    'the read-only member': [('readonly@example.com', None)],
    'packets': [(association, '2025-02-01', 1, None, 'staff', ids['staff'][assigned[0]])],
    'march of assoc-001': ['open'],
    'pending proposals': 52,
    'the homes and the documents of the association added last': [(82, 6)],
    'associations, and what of their documents was asked for, read and recorded': (51, 0, 0, 0),
    'lender questionnaires': [
        (association, homes[0], 'Larkmoor Home Loans', '2025-03-10', 5, 'system', None, None, None, None),
        (second, homes[1], 'Larkmoor Home Loans', '2025-03-10', 5, 'system', None, None, None, None),
        (second, homes[2], 'Tessway Mortgage', '2025-03-12', 5, 'system', '2025-03-26', 'Marlow Quince', 'marlow.quince@example.com', '555-0147'),
    ],
    'their drafts': [(association, 'proposed', '2025-02-01', 'stand-in', 'finalize_lender_questionnaire', 'pending')],
    'answer sheets': 0,
    'drafted board reports': [
        (association, '2025-01-01', 'drafted', 'stand-in', 'make_board_packet', 'pending'),
        (second, '2025-12-01', 'drafted', 'stand-in', 'make_board_packet', 'pending'),
    ],
    'january of assoc-003': ['open'],
    'preparations of a close': [(third, '2025-01-01', 1, 'prepared', None, [(command, command, 'pending') for command in seven])],
    'matches, reconciliations and bank items of assoc-003': (0, 0, 0),
    'deliveries of a packet': [(association, '2025-02-01', 1, made, 'email', 'The board of directors', manager)],
    'ratifications of a packet': [(association, '2025-02-01', 1, made, manager)],
    'reviews of a reconciliation': [(operating[0] if operating else None, manager)],
    'answer sheets sent': 0,
    'rule lines, rounds, photographs, pictures, withdrawals, findings, violations, notices and closings': (inspection_lines.count('rule') + inspection_lines_2.count('rule'), 3, 250, 250, 0, 16, 14, 15, 2),
    'violations that wait for a notice': 0,
    'agents named Inspection agent': 1,
    'the rounds its readings are of, and the model': [(association, '2025-03-10', 'stand-in'), (association, '2025-05-12', 'stand-in')],
    'its readings by outcome': [('needs_person', 4), ('nothing_found', 126), ('proposed', 18)],
    'the findings it proposed': [(('record_inspection_finding', 'pending'), 19)],
    'the closings it proposed': [(('close_violation', 'pending'), 6)],
    'its proposals': 25,
    'its own calls': [(('close_violation', 'proposed'), 6), (('record_inspection_finding', 'proposed'), 19)],
    'photographs a person marked as looked at': 0,
    'findings and closings recorded as of an agent': (0, 0),
    'emails of owners, and those of them replied to, set aside and not finished': (17, 4, 1, 12),
    'agents named Owner reply agent': 1,
    'its drafts by outcome, disposition and model': [(('needs_person', 'nothing_to_cite', 'stand-in'), 2), (('proposed', 'drafted', 'stand-in'), 8)],
    'the replies it proposed, each with its state and whether it is that agent own': [(('finalize_owner_reply', 'pending', True), 8)],
    'the proposals of the Owner reply agent': 8,
    'the calls of the Owner reply agent': [(('finalize_owner_reply', 'proposed'), 8)],
    'emails of owners by status': [('new', 2), ('drafted', 8), ('needs_person', 2), ('replied', 4), ('set_aside', 1)],
    'replies and settings aside carried out for an agent or the system': 0,
    'agents named Homeowner assistant': 1,
    'questions of owners, the logins they are of, the logins there are and the owners who asked for a person': (6, 1, 2, 0),
    'its readings of them by outcome, disposition and model': [(('needs_person', 'nothing_picked', 'stand-in'), 2), (('proposed', 'usable', 'stand-in'), 4)],
    'the answers it proposed, by state and whether they are that agent own': [(('approved', True), 1), (('pending', True), 3)],
    'answers posted, and by whom': [('Who repairs my roof?', manager)],
    'what a person did with a question': [('When will the road be repaved?', 'replied', manager)],
    'questions of owners by status': [('new', 0), ('to_approve', 3), ('needs_person', 1), ('answered', 1), ('replied', 1), ('closed', 0)],
    'agents named Architectural request agent': 1,
    'requests to change a home': [(third, 'roof', 'Replace the roof with standing seam metal in dark bronze.'), (association, 'addition', 'Add a pergola over the back patio.')],
    'the logins they are of, and those of them that wait': (2, 2),
    'the readings of them by outcome, disposition and model': [(('read', 'usable', 'stand-in'), 2)],
    'the days proposed, by state and whether they are that agent own': [(('pending', True), 2)],
    'days and decisions recorded for them': (0, 0),
    'budgets, each with its association, its first month, the day it was adopted and who adopted it': sorted([
        (association, '2025-01-01', '2025-01-01', 'system'),
        (second, '2025-01-01', '2025-01-01', 'system'),
        (second, '2026-01-01', '2026-01-01', 'system'),
        (third, '2025-01-01', '2025-01-01', 'system'),
    ]),
    'reserve plans, each with who saved it and what 2029 and 2030 end with': [(second, '2025-12-01', 1, 'The roof in 2029', 'staff', ids['staff'][assigned_second[0]], [(2029, 945185), (2030, -450356)])],
}
print('check_prod: the database holds', found)
print('check_prod: it must hold     ', wanted)
sys.exit(0 if len(assigned) == 1 and made is not None and len(operating) > 0 and len(records) > 600 and len(staff_names) == 9 and 'staff-readonly' not in staff_names and inspection_lines.count('rule') > 100 and inspection_lines_2.count('rule') == 95 and found == wanted else 1)
\""

# Inside the running app.
$C exec -T prod-app sh -c '[ "$(id -u)" = 10001 ] && [ -z "${HA_DB_OWNER_PASSWORD:-}" ] && [ -z "${HA_STAFF_PASSWORD:-}" ] && [ -z "${ANTHROPIC_API_KEY:-}" ] && python manage.py shell -c "from django.conf import settings; import sys; sys.exit(0 if \"owner\" not in settings.DATABASES and settings.DEBUG is False and settings.TESTING is False and settings.PHOTOGRAPH_UPLOADS is False else 1)" && python -m homeagent.probe --port 8080 --closed-port 8000 --host prod-app --origin https://prod-app'

# The process that reads a PDF can lock itself in here, as the app's own user
# (docs/specs/m5-2-a-pdf-that-holds-text.md): there is no reading without the
# lock, so a page that is read says that it holds. This copy refuses every PDF
# that is sent to it, which is asked further down.
READS_LOCKED='
import io

from pdfreading.report import Reading
from pdfreading.run import read_pdf

drawn = b"BT /F1 11 Tf 72 700 Td (A made-up boat is green.) Tj ET"
made = b"%PDF-1.7\n"
places = []
for number, one in enumerate(
    (
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Count 1/Kids[3 0 R]>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length %d>>stream\n%s\nendstream" % (len(drawn), drawn),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ),
    1,
):
    places.append(b"%010d 00000 n \n" % len(made))
    made += b"%d 0 obj%s\nendobj\n" % (number, one)
start = len(made)
made += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(places)
made += b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % start
found = read_pdf(io.BytesIO(made), len(made))
if not isinstance(found, Reading) or found.pages[0].lines[0].text != "A made-up boat is green.":
    raise SystemExit(f"check_prod: FAILED: a PDF is not read behind the lock: {found}")
print("check_prod: a made-up PDF was read by a process that locked itself in")
'
$C exec -T prod-app python manage.py shell -c "$READS_LOCKED"

# A person signs in through a real browser.
$C --profile e2e run --rm -e E2E_ASSOCIATIONS=51 prod-e2e

# A document sent by hand is refused before its text is read
# (docs/specs/m5-1-association-onboarding.md, criterion 6), asked of the
# running server, since a test inside the app has no web server before it. As
# the demo's admin, from inside the app's container: a small document must get
# the 409; ten of about 1 MB get the 409 or a dropped connection, since the
# server closes with the text unread, and how many of each is printed. After
# each the newest audit entry is a new one, with the payload {}, and the
# marker stands in no answer. The app is not given the staff password: the
# release's container hands it over a pipe, so that it stands in no command
# line and in no output.
#
# A PDF that is sent is refused in the same way, small or near the limit, and
# leaves no audit entry (docs/specs/m5-2-a-pdf-that-holds-text.md, decision 3).
REFUSED_UNREAD='
import http.client
import json
import sys
from http.cookies import SimpleCookie
from uuid import uuid4

ADMIN = "admin@example.com"
password = sys.stdin.read()
cookies = {}


def ask(method, path, body=None, kind="application/json"):
    connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=30)
    headers = {
        "Host": "prod-app",
        "Cookie": "; ".join(f"{name}={value}" for name, value in cookies.items()),
        "X-CSRFToken": cookies.get("csrftoken", ""),
        "Content-Type": kind,
    }
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        answer = response.read()
        for line in response.headers.get_all("Set-Cookie") or []:
            for name, one in SimpleCookie(line).items():
                cookies[name] = one.value
        return response.status, answer
    finally:
        connection.close()


def hold(true, text):
    if not true:
        sys.exit(f"check_prod: FAILED: a document sent by hand: {text}")


def newest():
    status, answer = ask("GET", "/api/audit?limit=1")
    hold(status == 200, f"the audit log answered {status}")
    return json.loads(answer)["items"][0], answer


hold(password != "", "no password came over the pipe")
ask("GET", "/api/auth/csrf")
status, _ = ask("POST", "/api/auth/login", json.dumps({"email": ADMIN, "password": password}).encode())
hold(status == 200, f"the sign-in answered {status}")
marker = "marigold" + uuid4().hex
seen = {newest()[0]["id"]}
refused = dropped = 0
for size in [100] + [1_000_000] * 10:
    body = json.dumps({
        "idempotency_key": uuid4().hex,
        "payload": {
            "association_id": str(uuid4()),
            "kind": "rules",
            "title": marker,
            "effective_date": "2024-01-01",
            "amends_document_id": None,
            "sections": [{"number": "1", "heading": marker, "body": (marker + " ") * (size // (len(marker) + 1))}],
        },
    }).encode()
    try:
        status, answer = ask("POST", "/api/commands/record_document", body)
    except (ConnectionError, http.client.IncompleteRead) as exc:
        hold(size > 100, f"the small one got no answer: {type(exc).__name__}")
        dropped += 1
    else:
        hold(status == 409, f"answered {status}, not 409")
        hold(marker.encode() not in answer, "the answer holds the text")
        hold(json.loads(answer)["error_code"] == "document_entry_off", "409 with another code")
        refused += size > 100
    entry, page = newest()
    hold(entry["id"] not in seen, "no audit entry was added")
    seen.add(entry["id"])
    found = [entry[name] for name in ("command_name", "error_code", "payload", "association_id", "actor_email")]
    hold(found == ["record_document", "document_entry_off", {}, None, ADMIN], "the newest audit entry is another")
    hold(marker.encode() not in page, "the audit log holds the text")
print(f"check_prod: a small document got the 409; of ten of about 1 MB {refused} got the 409 and {dropped} a dropped connection; each left one audit entry with nothing of its text")

status, answer = ask("GET", "/api/associations")
hold(status == 200, f"the associations answered {status}")
address = "/api/associations/" + json.loads(answer)["items"][0]["id"] + "/document-pdf"
for size in (100, 19_000_000):
    body = (b"%PDF-1.7\n" + marker.encode()).ljust(size)
    try:
        status, answer = ask("POST", address, body, "application/pdf")
    except (ConnectionError, http.client.IncompleteRead) as exc:
        hold(size > 100, f"the small PDF got no answer: {type(exc).__name__}")
        said = "a dropped connection"
    else:
        hold(status == 403, f"a PDF was answered {status}, not 403")
        hold(json.loads(answer) == {"detail": "document_entry_off"}, "a PDF got a 403 with another code")
        said = "the 403"
    entry, page = newest()
    hold(entry["id"] in seen, "a PDF that was refused left an audit entry")
    hold(marker.encode() not in page, "the audit log holds the PDF")
    print(f"check_prod: a PDF of {size} bytes got {said} and left no audit entry")
'
$C run --rm --no-deps -T prod-release sh -c 'printf %s "$HA_STAFF_PASSWORD"' </dev/null | $C exec -T prod-app python -c "$REFUSED_UNREAD"

# The development project was not touched.
[ "$(docker compose ps -aq | sort)" = "$dev_containers" ]
[ "$(docker volume ls -q --filter "name=^${NAME}_dbdata$")" = "$dev_volume" ]
[ "${KEEP:-}" = 1 ] || $C --profile release --profile e2e down -v
