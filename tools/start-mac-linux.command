#!/bin/bash
# Starts the offline servers from the drive. Mac: double-click. Linux: ./start-mac-linux.command
#   http://localhost:8080/maps/viewer/   offline map
#   http://localhost:8080/               browse every file on the drive (manuals, PDFs...)
#   http://localhost:8081/               Wikipedia and other .zim files (if any are present)
# Phones and laptops on the same Wi-Fi/hotspot use the LAN address printed below.
cd "$(dirname "$0")/.." || exit 1
VAULT="$(pwd)"

case "$(uname -s)-$(uname -m)" in
  Darwin-arm64)  P=mac-arm64 ;;
  Darwin-x86_64) P=mac-intel ;;
  Linux-x86_64)  P=linux-x64 ;;
  Linux-aarch64) P=linux-arm64 ;;
  *) echo "Unsupported system: $(uname -s) $(uname -m)"; exit 1 ;;
esac
BIN="$VAULT/tools/apps/$P"
[[ -x "$BIN/caddy" ]] || { echo "Missing $BIN/caddy. Run tools/download-apps.sh while online."; exit 1; }

pids=()
trap 'kill "${pids[@]}" 2>/dev/null' EXIT INT TERM

"$BIN/caddy" file-server --root "$VAULT" --listen :8080 --browse &
pids+=($!)

shopt -s nullglob
zims=("$VAULT"/wikipedia/*.zim "$VAULT"/kiwix/*.zim)
if (( ${#zims[@]} )); then
  "$BIN/kiwix-serve" --port 8081 "${zims[@]}" &
  pids+=($!)
fi

if [[ "$P" == mac-* ]]; then ip="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null)"
else ip="$(hostname -I 2>/dev/null | awk '{print $1}')"; fi

echo
echo "Map:        http://localhost:8080/maps/viewer/"
echo "Files:      http://localhost:8080/"
(( ${#zims[@]} )) && echo "Wikipedia:  http://localhost:8081/   (${#zims[@]} .zim file(s))"
[[ -n "$ip" ]] && echo "Other devices on this network: replace localhost with $ip"
echo
echo "Leave this window open. Press Ctrl+C (or close it) to stop."
wait
