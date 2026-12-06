#!/usr/bin/env bash
# Download an EVE SDE release (manifest, JSONL data, record schemas).
# Usage: sde-download.sh <parent-directory>
set -euo pipefail

BASE_URL="https://sde.evetech.net/tranquility/latest/"
PARALLEL=8

die() { echo "error: $*" >&2; exit 1; }

[[ $# -eq 1 ]] || { echo "Usage: $0 <parent-directory>" >&2; exit 2; }
parent=$1

for cmd in curl jq xargs; do
  command -v "$cmd" >/dev/null || die "required command not found: $cmd"
done

# Fetch the manifest once; everything below is driven from this copy.
manifest=$(curl -fsSL --compressed --retry 3 "$BASE_URL") \
  || die "failed to download manifest from $BASE_URL"

release=$(jq -er '.release' <<<"$manifest") \
  || die "manifest has no usable .release field"

# The release string becomes a path component, so keep it to safe characters.
[[ $release =~ ^[A-Za-z0-9._-]+$ ]] || die "unexpected release value: $release"

dest="$parent/$release"
[[ ! -e "$dest" ]] || die "release directory already exists: $dest"

# Download into a hidden staging directory, then rename into place at the end.
# A failed or interrupted run therefore never leaves a half-populated release
# directory that would block the next attempt.
mkdir -p "$parent"
stage="$parent/.$release.partial"
mkdir "$stage" || die "staging directory already exists (stale run?): $stage"

cleanup() {
  if [[ -n "${stage:-}" && -d "$stage" ]]; then
    rm -rf -- "$stage"
  fi
}
trap cleanup EXIT

mkdir "$stage/data" "$stage/schemas"

# Save the manifest exactly as served.
printf '%s\n' "$manifest" > "$stage/$release-manifest.json"

# download <jq-filter> <target-dir>
download() {
  local filter=$1 dir=$2 urls count
  urls=$(jq -r "$filter" <<<"$manifest")
  [[ -n $urls ]] || die "no URLs found for filter: $filter"
  count=$(wc -l <<<"$urls" | tr -d ' ')
  echo "Downloading $count files to $dir ..."
  printf '%s\n' "$urls" \
    | (cd "$dir" && xargs -n1 -P"$PARALLEL" curl -fsSLO --compressed --retry 3)
}

download '.tables[].jsonl.url // empty'             "$stage/data"
download '.tables[].jsonl.recordSchemaUrl // empty' "$stage/schemas"

# Re-check right before the rename in case something created it meanwhile.
[[ ! -e "$dest" ]] || die "release directory appeared during download: $dest"
mv "$stage" "$dest"

echo "Done: $dest (release $release)"