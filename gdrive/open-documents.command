#!/bin/bash
# Opens the encrypted Google Drive backup in a web browser. Mac: double-click. Linux: ./open-documents.command
# Asks for the backup password. Nothing decrypted is written to disk; it's shown at http://127.0.0.1:47082/
# (only on this computer, not to the network). Close this window or press Ctrl+C to stop.
#
# To copy everything out decrypted (e.g. onto a new computer), answer "c" when asked.
cd "$(dirname "$0")/.." || exit 1
VAULT="$(pwd)"
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64)  P=mac-arm64 ;;
  Darwin-x86_64) P=mac-intel ;;
  Linux-x86_64)  P=linux-x64 ;;
  Linux-aarch64) P=linux-arm64 ;;
  *) echo "Unsupported system: $(uname -s) $(uname -m)"; exit 1 ;;
esac
RCLONE="$VAULT/tools/apps/$P/rclone"
[[ -x "$RCLONE" ]] || RCLONE="$(command -v rclone)"
[[ -n "$RCLONE" ]] || { echo "rclone not found in tools/apps/$P/. Run tools/download-apps.sh while online."; read -r; exit 1; }
[[ -d "$VAULT/gdrive/encrypted" ]] || { echo "No backup found at $VAULT/gdrive/encrypted"; read -r; exit 1; }

read -r -s -p "Backup password: " PW; echo
export RCLONE_CRYPT_REMOTE="$VAULT/gdrive/encrypted"
export RCLONE_CRYPT_PASSWORD="$(printf '%s' "$PW" | "$RCLONE" obscure -)"
unset PW
if [[ -z "$("$RCLONE" lsf :crypt: --max-depth 1 2>/dev/null)" ]]; then
  echo "Wrong password (nothing could be decrypted)."; read -r; exit 1
fi

read -r -p "Press Enter to browse, or type c to copy everything out decrypted: " ans
if [[ "$ans" == c ]]; then
  read -r -p "Copy to which folder? " out
  [[ -n "$out" ]] || exit 1
  "$RCLONE" copy :crypt: "$out" --exclude "/.old/**" -P && echo "Copied to $out (old versions in .old/ left out)."
  read -r -p "Press Enter to close."; exit 0
fi

"$RCLONE" serve http :crypt: --addr 127.0.0.1:47082 --read-only &
pid=$!
trap 'kill $pid 2>/dev/null' EXIT INT TERM
sleep 2
if command -v open >/dev/null; then open http://127.0.0.1:47082/; else xdg-open http://127.0.0.1:47082/ 2>/dev/null; fi
echo
echo "Documents: http://127.0.0.1:47082/   (older versions are under .old/)"
echo "Leave this window open. Press Ctrl+C (or close it) to stop."
wait $pid
