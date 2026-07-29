#!/usr/bin/env bash
set -Eeuo pipefail

# 이미 검증·보존된 release SHA만 다시 기동한다. 새 이미지를 빌드하거나 DB 스키마를
# 역변경하지 않아 장애 시 복구 시간을 짧게 유지한다.
service_root="/opt/services/30X_KB_Re-Turn_4_KB_AI_Challenge"
release_sha="${1:?previous release SHA is required}"
release_dir="$service_root/releases/$release_sha"

if [[ ! -d "$release_dir" ]]; then
  printf 'release does not exist: %s\n' "$release_dir" >&2
  exit 1
fi

cd "$release_dir"
docker compose -f docker-compose.yml -f docker-compose.production.yml up -d
# 이전 SHA가 실제 health 응답에 나타난 뒤 current 링크를 교체한다.
./ops/scripts/verify.sh http://127.0.0.1:18080 "$release_sha"
ln -sfn "$release_dir" "$service_root/current.next"
mv -Tf "$service_root/current.next" "$service_root/current"
printf 'rolled back to %s\n' "$release_sha"
