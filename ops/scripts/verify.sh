#!/usr/bin/env bash
set -Eeuo pipefail

# 외부 Tunnel을 거치기 전 origin에서 생존·준비·첫 화면·배포 SHA를 확인한다.
base_url="${1:-http://127.0.0.1:18080}"
expected_version="${2:-}"

fetch() {
  # 컨테이너 시작 직후의 짧은 연결 실패는 재시도하되 각 요청의 최대시간은 제한한다.
  curl \
    --fail \
    --silent \
    --show-error \
    --retry 20 \
    --retry-delay 2 \
    --retry-all-errors \
    --connect-timeout 3 \
    --max-time 8 \
    "$1"
}

live="$(fetch "$base_url/health/live")"
ready="$(fetch "$base_url/health/ready")"

printf '%s\n' "$live"
printf '%s\n' "$ready"

if [[ -n "$expected_version" ]] && [[ "$live" != *"$expected_version"* ]]; then
  printf 'expected deployment version %s was not reported\n' "$expected_version" >&2
  exit 1
fi

curl \
  --fail \
  --silent \
  --show-error \
  --retry 10 \
  --retry-delay 1 \
  --retry-all-errors \
  --connect-timeout 3 \
  --max-time 8 \
  --head \
  "$base_url/" >/dev/null
printf 'kbreturn verification passed for %s\n' "$base_url"
