#!/usr/bin/env bash
set -Eeuo pipefail

# 정확한 Git SHA 아카이브를 불변 release 디렉터리에 풀고 검증 후 current를
# 원자적으로 교체한다. 실행 중인 DB 볼륨과 런타임 폰트는 release 밖에 유지한다.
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

# 계산된 경로가 서비스 releases 밖으로 벗어나지 않는지 확인한 뒤에만 디렉터리를 만든다.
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
# 라이선스상 Git에 넣지 않는 WOFF와 비밀 환경설정은 영속 저장소를 읽기 전용
# 원천으로 삼는다. release를 삭제해도 운영 데이터와 비밀값은 남는다.
ln -sfn /mnt/server_storage/kbreturn/fonts "$release_dir/runtime-fonts"
ln -sfn /mnt/server_storage/kbreturn/.env "$release_dir/.env"

cd "$release_dir"
# 셸 변수가 영속 .env보다 우선하므로 모든 컨테이너가 실제 소스 Git SHA를 보고한다.
export APP_VERSION="$release_sha"
docker compose -f docker-compose.yml -f docker-compose.production.yml config --quiet
ionice -c2 -n7 nice -n 10 env COMPOSE_PARALLEL_LIMIT=1 \
  docker compose -f docker-compose.yml -f docker-compose.production.yml build --pull
docker compose -f docker-compose.yml -f docker-compose.production.yml up -d --remove-orphans
public_port="$(sed -n 's/^PUBLIC_PORT=//p' .env | tail -n 1)"
./ops/scripts/verify.sh "http://127.0.0.1:${public_port:-18080}" "$release_sha"

# 새 컨테이너의 준비상태와 버전을 확인한 뒤에만 current 링크를 원자 교체한다.
ln -sfn "$release_dir" "$service_root/current.next"
mv -Tf "$service_root/current.next" "$service_root/current"

# 빠른 롤백용 최근 레이어는 남기고 24시간 지난 BuildKit 캐시만 정리한다.
# 실행 이미지·컨테이너·볼륨에는 영향을 주지 않는다.
docker builder prune --force --filter until=24h >/dev/null || true

printf 'deployed %s\n' "$release_sha"
