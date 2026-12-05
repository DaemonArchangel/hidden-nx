#!/usr/bin/env bash
# Authorized private reference URLs supplied only through runner secrets.
# No APKs or URLs are printed or uploaded. Python verifies exact fingerprints.
set -euo pipefail
: "${ENGINE_REFERENCE_URL:?configure authorized engine reference URL secret}"
: "${GAME_REFERENCE_URL:?configure authorized game reference URL secret}"
out="${1:?private destination required}"
umask 077
mkdir "$out"
for role in engine game; do
  if [[ "$role" == engine ]]; then url="$ENGINE_REFERENCE_URL"; else url="$GAME_REFERENCE_URL"; fi
  if ! curl --disable --fail --silent --location --globoff --proto '=https' --proto-redir '=https' --max-time 300 --max-filesize 1073741824 --output "$out/$role.apk" --url "$url"; then
    echo "Authorized $role reference download failed" >&2
    exit 1
  fi
done
