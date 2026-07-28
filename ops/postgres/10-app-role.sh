#!/usr/bin/env bash
set -Eeuo pipefail

psql \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=app_password="$APP_DB_PASSWORD" \
  --set=ON_ERROR_STOP=1 <<'EOSQL'
SELECT format(
  'CREATE ROLE kbreturn_app LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT',
  :'app_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kbreturn_app')
\gexec

GRANT CONNECT ON DATABASE kbreturn TO kbreturn_app;
EOSQL
