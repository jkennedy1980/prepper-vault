#!/usr/bin/env bash
# Cuts a US-only basemap out of Protomaps' daily planet build (~140 GB) without
# downloading the whole planet: only the tiles inside us-region.geojson are fetched.
#
# Usage:
#   ./extract-us-pmtiles.sh                 # full detail (zoom 0-15)
#   ./extract-us-pmtiles.sh --maxzoom=13    # much smaller, less street detail
#   ./extract-us-pmtiles.sh --dry-run       # just print the estimated size
#   BUILD=20261201 ./extract-us-pmtiles.sh  # pin a specific build date
#
# Needs the pmtiles CLI:  brew install pmtiles
set -euo pipefail
source "$(dirname "$0")/../config.sh"

if ! command -v pmtiles >/dev/null; then
  echo "pmtiles CLI not found. Install with:  brew install pmtiles" >&2
  exit 1
fi

REGION_FILE="$(cd "$(dirname "$0")" && pwd)/us-region.geojson"
OUT_DIR="$MAPS_DATA/tiles"
OUT="${OUT:-$OUT_DIR/us.pmtiles}"
mkdir -p "$OUT_DIR"

if [[ -z "${BUILD:-}" ]]; then
  BUILD="$(curl -fsSL https://build-metadata.protomaps.dev/builds.json \
    | python3 -I -c 'import json,sys; print(json.load(sys.stdin)[-1]["key"].removesuffix(".pmtiles"))')"
fi
SRC="https://build.protomaps.com/$BUILD.pmtiles"

echo "Source build: $SRC"
echo "Region:       $REGION_FILE"
echo "Output:       $OUT"

DRY=0
for a in "$@"; do [[ "$a" == "--dry-run" ]] && DRY=1; done
if (( DRY == 0 )); then
  # Full-detail US was ~20 GB as of Dec 2026 (z13 ~5 GB); leave headroom.
  require_space "$OUT_DIR" 25
fi

pmtiles extract "$SRC" "$OUT" --region="$REGION_FILE" "$@"

if (( DRY == 0 )); then
  echo "Verifying archive..."
  pmtiles verify "$OUT"
  echo "$BUILD" > "$OUT.build"
  ls -lh "$OUT"
fi
