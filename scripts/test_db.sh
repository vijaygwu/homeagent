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
