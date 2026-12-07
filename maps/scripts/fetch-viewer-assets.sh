#!/usr/bin/env bash
# Downloads everything the viewer needs to run with NO internet:
#   - MapLibre GL JS (map renderer)
#   - pmtiles.js (reads the .pmtiles tile archive)
#   - @protomaps/basemaps (map style)
#   - fonts + sprites (labels and icons)
# Small: ~10 MB total. Run once while online.
set -euo pipefail
source "$(dirname "$0")/../config.sh"

VENDOR="$MAPS_ROOT/viewer/vendor"
MAPLIBRE_VER="${MAPLIBRE_VER:-5.24.1}"
PMTILES_VER="${PMTILES_VER:-4.5.0}"
BASEMAPS_VER="${BASEMAPS_VER:-5.7.2}"

mkdir -p "$VENDOR"
fetch() { echo "  $2"; curl -fsSL --retry 3 -o "$VENDOR/$2" "$1"; }

echo "Fetching JS/CSS into $VENDOR"
fetch "https://unpkg.com/maplibre-gl@$MAPLIBRE_VER/dist/maplibre-gl.js"  maplibre-gl.js
fetch "https://unpkg.com/maplibre-gl@$MAPLIBRE_VER/dist/maplibre-gl.css" maplibre-gl.css
fetch "https://unpkg.com/pmtiles@$PMTILES_VER/dist/pmtiles.js"            pmtiles.js
fetch "https://unpkg.com/@protomaps/basemaps@$BASEMAPS_VER/dist/basemaps.js" basemaps.js

echo "Fetching fonts + sprites"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
curl -fsSL --retry 3 -o "$TMP/assets.zip" \
  "https://github.com/protomaps/basemaps-assets/archive/refs/heads/main.zip"
unzip -q "$TMP/assets.zip" -d "$TMP"
rm -rf "$VENDOR/fonts" "$VENDOR/sprites"
mv "$TMP/basemaps-assets-main/fonts"   "$VENDOR/fonts"
mv "$TMP/basemaps-assets-main/sprites" "$VENDOR/sprites"

cat > "$VENDOR/VERSIONS.txt" <<EOF
maplibre-gl $MAPLIBRE_VER
pmtiles $PMTILES_VER
@protomaps/basemaps $BASEMAPS_VER
basemaps-assets main @ $(date +%Y-%m-%d)
EOF

echo "Done. Viewer assets are in $VENDOR ($(du -sh "$VENDOR" | cut -f1))."
