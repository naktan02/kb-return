#!/usr/bin/env bash
set -Eeuo pipefail

service_root="/opt/services/30X_KB_Re-Turn_4_KB_AI_Challenge"
release_sha="${1:?release SHA is required}"
archive_path="${2:?release archive path is required}"
release_dir="$service_root/releases/$release_sha"

case "$release_sha" in
  *[!0-9a-f]*|"")
    printf 'invalid release SHA: %s\n' "$release_sha" >&2
    exit 1
    ;;
esac

resolved_root="$(readlink -f "$service_root")"
mkdir -p "$service_root/releases"
resolved_releases="$(readlink -f "$service_root/releases")"
if [[ "$resolved_releases" != "$resolved_root/releases" ]]; then
  printf 'release path escaped service root\n' >&2
  exit 1
fi

if [[ -e "$release_dir" ]]; then
  printf 'release already exists: %s\n' "$release_dir" >&2
  exit 1
fi

mkdir "$release_dir"
tar -xzf "$archive_path" -C "$release_dir"
ln -sfn /mnt/server_storage/kbreturn/fonts "$release_dir/runtime-fonts"
ln -sfn /mnt/server_storage/kbreturn/.env "$release_dir/.env"

cd "$release_dir"
# Shell variables override the persistent .env value so every container reports
# the immutable Git revision that supplied its source and image.
export APP_VERSION="$release_sha"
docker compose -f docker-compose.yml -f docker-compose.production.yml config --quiet
ionice -c2 -n7 nice -n 10 env COMPOSE_PARALLEL_LIMIT=1 \
  docker compose -f docker-compose.yml -f docker-compose.production.yml build --pull
docker compose -f docker-compose.yml -f docker-compose.production.yml up -d --remove-orphans
public_port="$(sed -n 's/^PUBLIC_PORT=//p' .env | tail -n 1)"
./ops/scripts/verify.sh "http://127.0.0.1:${public_port:-18080}" "$release_sha"

ln -sfn "$release_dir" "$service_root/current.next"
mv -Tf "$service_root/current.next" "$service_root/current"

# Retain recent layers for fast rollback builds while preventing unbounded
# BuildKit growth on the shared VM. Runtime images and volumes are unaffected.
docker builder prune --force --filter until=24h >/dev/null || true

printf 'deployed %s\n' "$release_sha"
