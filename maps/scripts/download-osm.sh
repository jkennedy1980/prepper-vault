#!/usr/bin/env bash
# Downloads raw OpenStreetMap data (.osm.pbf) from Geofabrik and verifies it.
# This is your "source of truth" archive: you can rebuild tiles, routing, and
# search from it later. Not needed just to view the map.
#
# Usage:
#   ./download-osm.sh                       # whole US (~12.3 GB)
#   ./download-osm.sh north-america/us/texas
#   ./download-osm.sh north-america/canada
# Region paths: browse https://download.geofabrik.de/
#
# Resumable: if interrupted, just run it again.
set -euo pipefail
source "$(dirname "$0")/../config.sh"

REGION="${1:-north-america/us}"
OUT_DIR="$MAPS_DATA/raw"
mkdir -p "$OUT_DIR"

LATEST_URL="https://download.geofabrik.de/$REGION-latest.osm.pbf"

# "latest" redirects to a dated file (e.g. us-261201.osm.pbf). Pin to that so a
# resumed download can't splice together two different days' files.
echo "Resolving $LATEST_URL"
DATED_URL="$(curl -fsIL -o /dev/null -w '%{url_effective}' "$LATEST_URL")"
SIZE_BYTES="$(curl -fsIL "$DATED_URL" | awk 'tolower($1)=="content-length:" {v=$2} END {gsub("\r","",v); print v}')"
FILE="$(basename "$DATED_URL")"
NEED_GB=$(( SIZE_BYTES / 1024 / 1024 / 1024 + 2 ))

echo "File:   $FILE  ($(( SIZE_BYTES / 1024 / 1024 )) MB)"
echo "Saving: $OUT_DIR/$FILE"

if [[ -f "$OUT_DIR/$FILE" ]]; then
  echo "Already downloaded."
else
  require_space "$OUT_DIR" "$NEED_GB"
  curl -fL --retry 5 --retry-delay 10 -C - -o "$OUT_DIR/$FILE.part" "$DATED_URL"
  mv "$OUT_DIR/$FILE.part" "$OUT_DIR/$FILE"
fi

echo "Verifying MD5..."
EXPECTED="$(curl -fsSL "$DATED_URL.md5" | awk '{print $1}')"
ACTUAL="$(md5 -q "$OUT_DIR/$FILE" 2>/dev/null || md5sum "$OUT_DIR/$FILE" | awk '{print $1}')"
if [[ "$EXPECTED" != "$ACTUAL" ]]; then
  echo "ERROR: checksum mismatch (expected $EXPECTED, got $ACTUAL). Delete the file and retry." >&2
  exit 1
fi
echo "$EXPECTED  $FILE" > "$OUT_DIR/$FILE.md5"

# Stable name for other tools to point at.
ln -sf "$FILE" "$OUT_DIR/$(basename "$REGION")-latest.osm.pbf"
echo "OK: $OUT_DIR/$FILE"
