#!/usr/bin/env bash
# Download an EVE SDE release (manifest, JSONL data, record schemas).
# Usage: sde-download.sh <parent-directory>
set -euo pipefail

BASE_URL="https://sde.evetech.net/tranquility/latest/"
PARALLEL=8
MIN_CURL="7.66.0"   # first release with --parallel

die() { echo "error: $*" >&2; exit 1; }

[[ $# -eq 1 ]] || { echo "Usage: $0 <parent-directory>" >&2; exit 2; }
parent=$1

for cmd in curl jq sort; do
  command -v "$cmd" >/dev/null || die "required command not found: $cmd"
done

curl_ver=$(curl --version | awk 'NR==1 {print $2}')
[[ $(printf '%s\n%s\n' "$MIN_CURL" "$curl_ver" | sort -V | head -n1) == "$MIN_CURL" ]] \
  || die "curl $MIN_CURL or newer required (found $curl_ver)"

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
# A failed or interrupted run never leaves a half-populated release directory
# that would block the next attempt.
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

# Show curl's combined progress table on a terminal; stay quiet (but still
# report errors) when output is redirected to a log or pipe.
if [[ -t 2 ]]; then
  progress_opts=()
else
  progress_opts=(-s -S)
fi

# download <jq-filter> <target-dir>
download() {
  local filter=$1 dir=$2 urls count got rc=0
  urls=$(jq -r "$filter" <<<"$manifest")
  [[ -n $urls ]] || die "no URLs found for filter: $filter"

  # URLs are fed to curl as config lines, so refuse anything that could
  # break out of the quoted value.
  if grep -qE '["\\]' <<<"$urls"; then
    die "manifest contains a URL with unsupported characters"
  fi

  count=$(wc -l <<<"$urls" | tr -d ' ')
  echo "Downloading $count files to $dir ..." >&2

  # Each URL becomes a `url = "..."` line read by curl from stdin (-K -).
  # --remote-name-all saves each file under its remote filename.
  sed 's/^/url = "/; s/$/"/' <<<"$urls" \
    | (cd "$dir" && curl --parallel --parallel-max "$PARALLEL" \
         --remote-name-all -fL --compressed --retry 3 \
         "${progress_opts[@]}" -K -) || rc=$?

  # Belt and braces: exit codes in parallel mode have varied between curl
  # versions, so also verify that every expected file actually arrived.
  got=$(find "$dir" -maxdepth 1 -type f | wc -l | tr -d ' ')
  if [[ $rc -ne 0 || $got -ne $count ]]; then
    die "download problem in $dir (curl exit $rc, expected $count files, found $got)"
  fi
}

download '.tables[].jsonl.url // empty'             "$stage/data"
download '.tables[].jsonl.recordSchemaUrl // empty' "$stage/schemas"

# Re-check right before the rename in case something created it meanwhile.
[[ ! -e "$dest" ]] || die "release directory appeared during download: $dest"
mv "$stage" "$dest"

echo "Done: $dest (release $release)"