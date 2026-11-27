#!/bin/sh
# The production check (H1-8, H1-9): `make check-prod`. Runs on the host,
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
# migrates, the load after it must find everything there and add four audit
# entries, those of the matchings, and a third load must add none; the
# books, the statements and the documents are checked by the product's own
# commands; the probe asks the running app as a host's edge would; and a
# person signs in through a real browser. `KEEP=1` leaves the stack up at
# the end, at http://localhost:<HA_PROD_PORT>;
# `docker compose -p <name>-prod -f docker-compose.prod.yml --profile release --profile e2e down -v`
# removes it.
#
# protects=the image a host would run loads its settings as a host gives
# them, migrates, loads the demo once, serves the screens, lets a person
# sign in through a browser, lets a sign-in sent from a listed `https`
# origin past the forgery check and one from no other, and the check cannot
# touch the development stack;
# fails_when=any line of H1-8 or H1-9 fails;
# no_claim=the laptop's Docker, plain HTTP, one browser; nothing about
# Railway itself; every run starts from an empty volume, so a migration or
# a load on data an earlier commit wrote is not tried; each run needs the
# npm registry, for the browser test's packages; the image is built and run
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

# The settings load as a host's service loads them: with the image's own
# HA_HTTPS=1, which this Compose file turns off, and the variables a host
# gives each service: the app, the app at its first deploy, before its
# address exists, and the release. The values are made up and protect
# nothing: `check` opens no connection.
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_PUBLIC_HOSTS=demo.example.com,healthcheck.railway.app -e HA_PUBLIC_ORIGINS=https://demo.example.com prod-app python manage.py check
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_PUBLIC_HOSTS=healthcheck.railway.app -e HA_PUBLIC_ORIGINS= prod-app python manage.py check
$C run --rm --no-deps -e HA_HTTPS=1 -e HA_SECRET_KEY=check-prod-not-a-secret -e HA_DB_APP_PASSWORD=check-prod-app -e HA_DB_OWNER_PASSWORD=check-prod-owner -e HA_STAFF_PASSWORD=check-prod-staff -e HA_DEMO_DATA=1 prod-release python manage.py check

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
# must find everything there and execute the four matchings and nothing
# else; a third load after it must execute nothing at all.
$C run --rm -e HA_DEMO_DATA=0 prod-release sh -c "python manage.py release && python manage.py load_demo --expect-replay --expect-entries 4 && python manage.py load_demo --expect-replay --expect-entries 0 && python manage.py verify_ledger --dir $W --association assoc-001 --period 2025-01 --expect-replay && python manage.py verify_statements --dir $W --association assoc-001 --period 2025-01 && python manage.py verify_ledger --dir $W --association assoc-001 --period 2025-02 --expect-replay && python manage.py verify_statements --dir $W --association assoc-001 --period 2025-02 && python manage.py verify_documents --dir $W --expect-replay"

# Inside the running app.
$C exec -T prod-app sh -c '[ "$(id -u)" = 10001 ] && [ -z "${HA_DB_OWNER_PASSWORD:-}" ] && [ -z "${HA_STAFF_PASSWORD:-}" ] && [ -z "${ANTHROPIC_API_KEY:-}" ] && python manage.py shell -c "from django.conf import settings; import sys; sys.exit(0 if \"owner\" not in settings.DATABASES and settings.DEBUG is False and settings.TESTING is False else 1)" && python -m homeagent.probe --port 8080 --closed-port 8000 --host prod-app --origin https://prod-app'

# A person signs in through a real browser.
$C --profile e2e run --rm prod-e2e

# The development project was not touched.
[ "$(docker compose ps -aq | sort)" = "$dev_containers" ]
[ "$(docker volume ls -q --filter "name=^${NAME}_dbdata$")" = "$dev_volume" ]
[ "${KEEP:-}" = 1 ] || $C --profile release --profile e2e down -v
