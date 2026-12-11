#!/bin/bash
# Starts the offline servers from the drive. Mac: double-click. Linux: ./start-mac-linux.command
#   http://localhost:47080/maps/viewer/   offline map
#   http://localhost:47080/               browse every file on the drive (manuals, PDFs...)
#   http://localhost:47081/               Wikipedia and other .zim files (if any are present)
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

# Stop if another program already listens on a port, so it can't answer in place of ours.
port_busy() {
  if command -v lsof >/dev/null; then lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
  elif command -v ss >/dev/null; then ss -ltnH "sport = :$1" 2>/dev/null | grep -q .
  else return 1; fi
}
for port in 47080 47081; do
  if port_busy "$port"; then
    echo "Port $port is already in use by another program:"
    command -v lsof >/dev/null && lsof -nP -iTCP:"$port" -sTCP:LISTEN | awk 'NR>1 {print "  " $1 " (pid " $2 ")"}' | sort -u
    echo "Close that program (or an earlier copy of this window), then run this again."
    exit 1
  fi
done

pids=()
trap 'kill "${pids[@]}" 2>/dev/null' EXIT INT TERM

"$BIN/caddy" file-server --root "$VAULT" --listen :47080 --browse &
pids+=($!)

shopt -s nullglob
zims=("$VAULT"/wikipedia/*.zim "$VAULT"/kiwix/*.zim)
if (( ${#zims[@]} )); then
  "$BIN/kiwix-serve" --port 47081 "${zims[@]}" &
  pids+=($!)
fi

if [[ "$P" == mac-* ]]; then ip="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null)"
else ip="$(hostname -I 2>/dev/null | awk '{print $1}')"; fi

echo
echo "Map:        http://localhost:47080/maps/viewer/"
echo "Files:      http://localhost:47080/"
(( ${#zims[@]} )) && echo "Wikipedia:  http://localhost:47081/   (${#zims[@]} .zim file(s))"
if [[ -n "$ip" ]]; then
  echo
  echo "On a phone or another computer on the same Wi-Fi or hotspot, open:"
  echo "  Map:        http://$ip:47080/maps/viewer/"
  echo "  Files:      http://$ip:47080/"
  (( ${#zims[@]} )) && echo "  Wikipedia:  http://$ip:47081/"
else
  echo
  echo "Not connected to a network, so phones can't reach this computer yet."
  echo "Join a Wi-Fi network or a phone's hotspot, then run this again."
fi
echo
echo "Leave this window open. Press Ctrl+C (or close it) to stop."
wait
