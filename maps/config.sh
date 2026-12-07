# Shared settings, sourced by the scripts in ./scripts.
#
# MAPS_DATA is where the big files go (raw OSM data + map tiles).
# Point it at your external drive, e.g.:
#   export MAPS_DATA=/Volumes/PrepperDrive/maps-data
# Default: ./data next to this file (fine if this whole folder lives on the drive).

MAPS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MAPS_DATA="${MAPS_DATA:-$MAPS_ROOT/data}"

# Print free space (GB) on the volume holding $1.
free_gb() {
  df -k "$1" | awk 'NR==2 {printf "%d", $4/1024/1024}'
}

# Abort unless the volume holding $1 has at least $2 GB free.
require_space() {
  local dir="$1" need="$2" have
  have="$(free_gb "$dir")"
  if (( have < need )); then
    echo "ERROR: need ~${need} GB free at $dir, only ${have} GB available." >&2
    echo "       Set MAPS_DATA to a path on a bigger drive." >&2
    exit 1
  fi
}
