#!/bin/sh
# Runs in the tools container. Rebuilds the test database from nothing as the
# owner role, so every test run starts from the migrations alone.
set -eu

export PGPASSWORD="$HA_DB_OWNER_PASSWORD"
PSQL="psql -v ON_ERROR_STOP=1 -h db -U homeagent_owner"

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
