#!/bin/sh
# Runs in the tools container. Rebuilds the test database from nothing as the
# owner role, so every test run starts from the migrations alone, and then
# makes one copy of it for each worker that runs the server's tests side by
# side (docs/specs/g1-server-tests-side-by-side.md).
#
# Its one argument is the number of workers, one of the eight strings 1 to
# 8. With no argument at all it is 1, for a call by hand. Anything else is
# refused before a database is changed. With 1 no copy is made, and the
# tests run on homeagent_test, as they always have.
#
# In order: every copy an earlier run left is dropped, whatever number that
# run had; homeagent_test is built from the migrations, with autovacuum off;
# with more than one worker, homeagent_test_gw0 to homeagent_test_gw<N-1>
# are made from it with CREATE DATABASE ... TEMPLATE, which copies what the
# template's own catalogs hold: the tables with their owner and their
# storage parameters, the grants, the policies and the triggers; and each
# database is checked and must have the template's figures. The databases
# are left in place at the end, as homeagent_test always was.
#
# The script ends no session of another process. Postgres refuses to drop a
# database, and to copy one, while a session is in it.
set -eu

if [ "$#" -gt 1 ]; then
  echo "test_db: one argument at most, the number of workers; nothing was changed" >&2
  exit 2
fi
if [ "$#" -eq 0 ]; then
  JOBS=1
else
  JOBS="$1"
fi
case "$JOBS" in
  1|2|3|4|5|6|7|8) ;;
  *)
    echo "test_db: the number of workers must be one of 1 to 8, not '$JOBS'; nothing was changed" >&2
    exit 2
    ;;
esac

export PGPASSWORD="$HA_DB_OWNER_PASSWORD"
PSQL="psql -v ON_ERROR_STOP=1 -h db -U homeagent_owner"

# One statement that drops or copies a test database, sent to the cluster as
# the owner role. Where Postgres refuses it, its message is printed as it
# came, and where the message says that a session is in the database, one
# line more says what to do. The words looked for are the server's, in the
# language of the cluster, which the database image sets up in English.
drop_or_copy() {
  if answer="$($PSQL -d postgres -c "$1" 2>&1)"; then
    printf '%s\n' "$answer"
    return 0
  fi
  printf '%s\n' "$answer" >&2
  case "$answer" in
    *"is being accessed by other users"*)
      echo "test_db: a session is still in that database. Stop the tools container an earlier run left (\`docker compose ps -a\` names it, \`docker stop <its name>\` ends it), and run again. This script ends no session itself." >&2
      ;;
  esac
  exit 1
}

# 1. The copies an earlier run left, whatever its number of workers.
left="$($PSQL -d postgres -At -c "SELECT datname FROM pg_database WHERE datname ~ '^homeagent_test_gw[0-9]+\$' ORDER BY datname")"
for copy in $left; do
  drop_or_copy "DROP DATABASE $copy"
done

# 2. The test database, from the migrations.
$PSQL -d postgres -c "DROP DATABASE IF EXISTS homeagent_test"
$PSQL -d postgres -c "CREATE DATABASE homeagent_test"
$PSQL -d homeagent_test -f /repo/db/privileges.sql

cd /repo/server
HA_DB_NAME=homeagent_test uv run manage.py migrate --database owner

# Autovacuum is switched off for every table of this database, and of no
# other. Most tests fill the tables inside a transaction that is rolled back,
# and autovacuum, coming by in the middle of a run, was seen to leave the
# planner statistics of empty tables, after which the long tests' statements
# were planned badly. Without it the planner has no statistics for these
# tables and uses its defaults, which serve the tests better. Decision log
# 0034 has the measurements.
$PSQL -d homeagent_test <<'SQL'
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT schemaname, tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE %I.%I SET (autovacuum_enabled = false)', t.schemaname, t.tablename);
  END LOOP;
END $$;
SQL

# 3. One copy for each worker, one after another. This script's own sessions
# in the template have ended, and nothing else connects to it.
started="$(date +%s)"
databases="homeagent_test"
if [ "$JOBS" -gt 1 ]; then
  worker=0
  while [ "$worker" -lt "$JOBS" ]; do
    drop_or_copy "CREATE DATABASE homeagent_test_gw$worker TEMPLATE homeagent_test"
    databases="$databases homeagent_test_gw$worker"
    worker=$((worker + 1))
  done
fi

# 4. The check. Six figures of each database, read in its own catalogs: the
# tables of public; those without autovacuum_enabled=false; those with
# forced row-level security; the policies; the triggers that are not the
# system's own; and the table grants to homeagent_app. Every copy must have
# the template's six, and the template at least one table and none with
# autovacuum on.
figures() {
  $PSQL -d "$1" -At -F ' ' <<'SQL'
WITH t AS (
  SELECT c.oid, c.reloptions, c.relforcerowsecurity, c.relacl
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
)
SELECT
  (SELECT count(*) FROM t),
  (SELECT count(*) FROM t
    WHERE NOT coalesce(t.reloptions @> ARRAY['autovacuum_enabled=false'], false)),
  (SELECT count(*) FROM t WHERE t.relforcerowsecurity),
  (SELECT count(*) FROM pg_policy p JOIN t ON t.oid = p.polrelid),
  (SELECT count(*) FROM pg_trigger g JOIN t ON t.oid = g.tgrelid WHERE NOT g.tgisinternal),
  (SELECT count(*) FROM t, aclexplode(t.relacl) a WHERE a.grantee = 'homeagent_app'::regrole);
SQL
}

template="$(figures homeagent_test)"
failed=0
for database in $databases; do
  found="$(figures "$database")"
  # Six words, in the order above.
  set -- $found
  if [ "$#" -ne 6 ]; then
    echo "test_db: $database: the check read '$found', which is not six figures" >&2
    exit 1
  fi
  echo "test_db: $database: $1 tables, $2 with autovacuum on, $3 with forced row-level security, $4 policies, $5 triggers, $6 table grants to homeagent_app"
  if [ "$found" != "$template" ]; then
    echo "test_db: $database does not have the figures of homeagent_test" >&2
    failed=1
  fi
done
set -- $template
if [ "$1" -lt 1 ] || [ "$2" -ne 0 ]; then
  echo "test_db: homeagent_test must have at least one table and none with autovacuum on" >&2
  failed=1
fi
echo "test_db: the copies and the check took $(($(date +%s) - started)) seconds"
exit "$failed"
