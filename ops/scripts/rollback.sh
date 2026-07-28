#!/usr/bin/env bash
set -Eeuo pipefail

service_root="/opt/services/30X_KB_Re-Turn_4_KB_AI_Challenge"
release_sha="${1:?previous release SHA is required}"
release_dir="$service_root/releases/$release_sha"

if [[ ! -d "$release_dir" ]]; then
  printf 'release does not exist: %s\n' "$release_dir" >&2
  exit 1
fi

cd "$release_dir"
docker compose -f docker-compose.yml -f docker-compose.production.yml up -d
./ops/scripts/verify.sh http://127.0.0.1:18080 "$release_sha"
ln -sfn "$release_dir" "$service_root/current.next"
mv -Tf "$service_root/current.next" "$service_root/current"
printf 'rolled back to %s\n' "$release_sha"
