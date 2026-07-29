#!/usr/bin/env bash
set -Eeuo pipefail

# PostgreSQL 최초 초기화 때 애플리케이션 전용 최소권한 역할을 만든다.
# 비밀번호는 psql 변수로 전달해 SQL 문자열이나 셸 출력에 직접 노출하지 않는다.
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
