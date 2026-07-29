#!/usr/bin/env bash
set -Eeuo pipefail

base_url="${1:-http://127.0.0.1:18080}"
expected_version="${2:-}"

fetch() {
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
