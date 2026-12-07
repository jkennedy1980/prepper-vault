# Sourced by shell scripts: sets PREPPER_ROOT to the prepper drive named in drive.conf
# (or PREPPER_DRIVE), or this prepper-vault folder. Same rules as tools/prepper_drive.py.
_PV="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
_drive="${PREPPER_DRIVE:-}"
if [[ -z "$_drive" && -f "$_PV/drive.conf" ]]; then
  _drive="$(sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' "$_PV/drive.conf" | grep -v -e '^#' -e '^$' | head -n 1)"
fi
if [[ -z "$_drive" || "$_drive" == local || "$_PV" == "$_drive" || "$_PV" == "$_drive"/* ]]; then
  PREPPER_ROOT="$_PV"
elif [[ -d "$_drive" ]] && { [[ "$(dirname "$_drive")" != /Volumes ]] || mount | grep -qF " on $_drive ("; }; then
  PREPPER_ROOT="$_drive"
else
  echo "The prepper drive isn't available: $_drive (set in drive.conf or PREPPER_DRIVE)." >&2
  echo "Plug it in, or for one run use this Mac's folder:  PREPPER_DRIVE=local $0 $*" >&2
  exit 1
fi
unset _PV _drive
