#!/bin/sh
# Runs once, as the image's superuser, when the data volume is created.
# Creates the two roles and the development database, then applies the
# default privileges before any migration runs.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v owner_password="$HA_DB_OWNER_PASSWORD" -v app_password="$HA_DB_APP_PASSWORD" <<'EOSQL'
CREATE ROLE homeagent_owner LOGIN NOSUPERUSER NOBYPASSRLS CREATEDB PASSWORD :'owner_password';
CREATE ROLE homeagent_app LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD :'app_password';
CREATE DATABASE homeagent OWNER homeagent_owner;
EOSQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname homeagent -f /db/privileges.sql
