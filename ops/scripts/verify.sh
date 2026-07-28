#!/usr/bin/env bash
set -Eeuo pipefail

base_url="${1:-http://127.0.0.1:18080}"
expected_version="${2:-}"

live="$(curl --fail --silent --show-error "$base_url/health/live")"
ready="$(curl --fail --silent --show-error "$base_url/health/ready")"

printf '%s\n' "$live"
printf '%s\n' "$ready"

if [[ -n "$expected_version" ]] && [[ "$live" != *"$expected_version"* ]]; then
  printf 'expected deployment version %s was not reported\n' "$expected_version" >&2
  exit 1
fi

curl --fail --silent --show-error --head "$base_url/" >/dev/null
printf 'kbreturn verification passed for %s\n' "$base_url"
