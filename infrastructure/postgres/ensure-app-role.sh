#!/bin/sh
set -eu

: "${POSTGRES_HOST:=db}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${POSTGRES_USER:?POSTGRES_USER administrative role is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${POSTGRES_APP_USER:?POSTGRES_APP_USER is required}"
: "${POSTGRES_APP_PASSWORD:?POSTGRES_APP_PASSWORD is required}"
: "${POSTGRES_MIGRATION_USER:?POSTGRES_MIGRATION_USER is required}"
: "${POSTGRES_MIGRATION_PASSWORD:?POSTGRES_MIGRATION_PASSWORD is required}"

if [ "$POSTGRES_USER" = "$POSTGRES_APP_USER" ] || [ "$POSTGRES_USER" = "$POSTGRES_MIGRATION_USER" ] || [ "$POSTGRES_APP_USER" = "$POSTGRES_MIGRATION_USER" ]; then
  echo "Bootstrap, runtime and migration database roles must be different." >&2
  exit 1
fi

export PGPASSWORD="$POSTGRES_PASSWORD"
psql -v ON_ERROR_STOP=1 \
  -h "$POSTGRES_HOST" -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
\getenv app_user POSTGRES_APP_USER
\getenv app_password POSTGRES_APP_PASSWORD
\getenv migration_user POSTGRES_MIGRATION_USER
\getenv migration_password POSTGRES_MIGRATION_PASSWORD
\getenv admin_user POSTGRES_USER

SELECT format(
  'CREATE ROLE %I WITH LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT',
  :'app_user', :'app_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'app_user')
\gexec

SELECT format(
  'ALTER ROLE %I WITH LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT',
  :'app_user', :'app_password'
)
\gexec

SELECT format(
  'CREATE ROLE %I WITH LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT',
  :'migration_user', :'migration_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'migration_user')
\gexec

SELECT format(
  'ALTER ROLE %I WITH LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT',
  :'migration_user', :'migration_password'
)
\gexec

-- IMPORTANT: Do not use the broad ownership reassignment command here. PostgreSQL applies it
-- to shared objects too (including databases and tablespaces), not just to
-- application tables. The bootstrap role owns the current database, so a broad
-- reassignment can fail on protected/system-owned objects and stop startup.
-- Move only application objects in the public schema to the migration role.
-- Extension-owned objects are intentionally excluded.

SELECT format('ALTER SCHEMA %I OWNER TO %I', 'public', :'migration_user')
\gexec

-- Tables, partitioned tables, views, materialized views and foreign tables.
SELECT format('ALTER TABLE %I.%I OWNER TO %I', namespace.nspname, relation.relname, :'migration_user')
FROM pg_class AS relation
JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
WHERE namespace.nspname = 'public'
  AND relation.relkind IN ('r', 'p', 'v', 'm', 'f')
  AND relation.relowner IN (
    SELECT oid FROM pg_roles WHERE rolname IN (:'admin_user', :'app_user')
  )
  AND NOT EXISTS (
    SELECT 1 FROM pg_depend AS dependency
    WHERE dependency.classid = 'pg_class'::regclass
      AND dependency.objid = relation.oid
      AND dependency.deptype = 'e'
  )
\gexec

-- Serial/identity sequences are handled separately for compatibility with
-- databases where sequence ownership did not follow a legacy table transfer.
SELECT format('ALTER SEQUENCE %I.%I OWNER TO %I', namespace.nspname, relation.relname, :'migration_user')
FROM pg_class AS relation
JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
WHERE namespace.nspname = 'public'
  AND relation.relkind = 'S'
  AND relation.relowner IN (
    SELECT oid FROM pg_roles WHERE rolname IN (:'admin_user', :'app_user')
  )
  AND NOT EXISTS (
    SELECT 1 FROM pg_depend AS dependency
    WHERE dependency.classid = 'pg_class'::regclass
      AND dependency.objid = relation.oid
      AND dependency.deptype = 'e'
  )
\gexec

-- User-defined enum, domain, range, multirange, base and standalone composite
-- types. Skip implicit array types and table row types (which follow the table).
SELECT format('ALTER TYPE %I.%I OWNER TO %I', namespace.nspname, datatype.typname, :'migration_user')
FROM pg_type AS datatype
JOIN pg_namespace AS namespace ON namespace.oid = datatype.typnamespace
WHERE namespace.nspname = 'public'
  AND datatype.typtype IN ('b', 'c', 'd', 'e', 'r', 'm')
  AND datatype.typisdefined
  AND datatype.typelem = 0
  AND datatype.typowner IN (
    SELECT oid FROM pg_roles WHERE rolname IN (:'admin_user', :'app_user')
  )
  AND NOT EXISTS (
    SELECT 1
    FROM pg_class AS row_relation
    WHERE row_relation.oid = datatype.typrelid
      AND row_relation.relkind IN ('r', 'p', 'v', 'm', 'f')
  )
  AND NOT EXISTS (
    SELECT 1 FROM pg_depend AS dependency
    WHERE dependency.classid = 'pg_type'::regclass
      AND dependency.objid = datatype.oid
      AND dependency.deptype = 'e'
  )
\gexec

-- Application functions and procedures in public. Aggregate and extension
-- routines are left untouched; this store does not define custom aggregates.
SELECT format(
  CASE routine.prokind
    WHEN 'p' THEN 'ALTER PROCEDURE %I.%I(%s) OWNER TO %I'
    ELSE 'ALTER FUNCTION %I.%I(%s) OWNER TO %I'
  END,
  namespace.nspname,
  routine.proname,
  pg_get_function_identity_arguments(routine.oid),
  :'migration_user'
)
FROM pg_proc AS routine
JOIN pg_namespace AS namespace ON namespace.oid = routine.pronamespace
WHERE namespace.nspname = 'public'
  AND routine.prokind IN ('f', 'p', 'w')
  AND routine.proowner IN (
    SELECT oid FROM pg_roles WHERE rolname IN (:'admin_user', :'app_user')
  )
  AND NOT EXISTS (
    SELECT 1 FROM pg_depend AS dependency
    WHERE dependency.classid = 'pg_proc'::regclass
      AND dependency.objid = routine.oid
      AND dependency.deptype = 'e'
  )
\gexec

-- Remove any legacy role memberships from both non-administrative roles.
SELECT format('REVOKE %I FROM %I', parent.rolname, member.rolname)
FROM pg_auth_members AS membership
JOIN pg_roles AS parent ON parent.oid = membership.roleid
JOIN pg_roles AS member ON member.oid = membership.member
WHERE member.rolname IN (:'app_user', :'migration_user')
\gexec

SELECT format('REVOKE CONNECT ON DATABASE %I FROM PUBLIC', current_database())
\gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'admin_user')
\gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'migration_user')
\gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'app_user')
\gexec
SELECT 'REVOKE CREATE ON SCHEMA public FROM PUBLIC'
\gexec
SELECT format('REVOKE ALL PRIVILEGES ON SCHEMA public FROM %I', :'app_user')
\gexec
SELECT format('GRANT USAGE ON SCHEMA public TO %I', :'app_user')
\gexec
SELECT 'REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM PUBLIC'
\gexec
SELECT 'REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC'
\gexec
SELECT format('REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM %I', :'app_user')
\gexec
SELECT format('REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM %I', :'app_user')
\gexec
SELECT format('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO %I', :'app_user')
\gexec
SELECT format('GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO %I', :'app_user')
\gexec
SELECT format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO %I', :'migration_user', :'app_user')
\gexec
SELECT format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO %I', :'migration_user', :'app_user')
\gexec
SQL
