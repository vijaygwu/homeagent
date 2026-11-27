# The database image for a host: Postgres 18 with the two set-up files of
# the laptop's stack inside, at the places the laptop's stack mounts them
# (docs/specs/h1-demo-hosting.md). On an empty volume it creates the two
# roles and the database and applies the default privileges, from the three
# passwords it is given then: POSTGRES_PASSWORD, HA_DB_OWNER_PASSWORD and
# HA_DB_APP_PASSWORD. Its volume is mounted at /var/lib/postgresql.
FROM postgres:18-alpine

COPY init/00-roles.sh /docker-entrypoint-initdb.d/00-roles.sh
COPY privileges.sql /db/privileges.sql
