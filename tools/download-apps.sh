#!/usr/bin/env bash
# Downloads every application the vault needs, for every platform, so nothing
# has to be fetched from the internet later. See ../APPLICATIONS.md.
#
# Usage:
#   ./download-apps.sh                         # all platforms (~1 GB)
#   ./download-apps.sh --only mac-arm64,android
#   ./download-apps.sh --list                  # show what would be downloaded
#
# Layout it produces, on the prepper drive named in ../drive.conf (PREPPER_DRIVE=local: here):
#   tools/downloads/           original files exactly as published + SHA256SUMS
#   tools/apps/<platform>/     ready-to-run programs and installers
#
# Safe to re-run: files already downloaded are skipped.
# To update a pinned version, edit the MANIFEST below.
set -euo pipefail

TOOLS="$(cd "$(dirname "$0")" && pwd)"
source "$TOOLS/drive.sh"
DL="$PREPPER_ROOT/tools/downloads"
APPS="$PREPPER_ROOT/tools/apps"
echo "Saving to $PREPPER_ROOT/tools"
ONLY=""
LIST=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --only) ONLY=",$2,"; shift 2 ;;
    --list) LIST=1; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

KIWIX=https://download.kiwix.org/release
GH=https://github.com

# platforms (comma list) | action | url
#   action:  app          copy the file as-is into apps/<platform>/
#            bin:NAME     extract the program NAME from the archive into apps/<platform>/
#            unzip:DIR    extract the whole archive into apps/<platform>/DIR/
# Kiwix URLs without a version number always point at the newest release.
MANIFEST='
# --- Wikipedia / Kiwix: reader apps and kiwix-serve (serves .zim files to any browser) ---
mac-arm64,mac-intel | app            | '$KIWIX'/kiwix-macos/kiwix-macos.dmg
windows-x64         | unzip:Kiwix    | '$KIWIX'/kiwix-desktop/kiwix-desktop_windows_x64.zip
linux-x64           | app            | '$KIWIX'/kiwix-desktop/kiwix-desktop_x86_64.appimage
android             | app            | '$KIWIX'/kiwix-android/kiwix.apk
mac-arm64           | bin:kiwix-serve     | '$KIWIX'/kiwix-tools/kiwix-tools_macos-arm64.tar.gz
mac-intel           | bin:kiwix-serve     | '$KIWIX'/kiwix-tools/kiwix-tools_macos-x86_64.tar.gz
linux-x64           | bin:kiwix-serve     | '$KIWIX'/kiwix-tools/kiwix-tools_linux-x86_64.tar.gz
linux-arm64         | bin:kiwix-serve     | '$KIWIX'/kiwix-tools/kiwix-tools_linux-aarch64.tar.gz
windows-x64         | bin:kiwix-serve.exe | '$KIWIX'/kiwix-tools/kiwix-tools_win-x86_64-3.8.1.zip

# --- Caddy: no-install web server for the offline map, manuals and files ---
mac-arm64   | bin:caddy     | '$GH'/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_mac_arm64.tar.gz
mac-intel   | bin:caddy     | '$GH'/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_mac_amd64.tar.gz
linux-x64   | bin:caddy     | '$GH'/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_amd64.tar.gz
linux-arm64 | bin:caddy     | '$GH'/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_arm64.tar.gz
windows-x64 | bin:caddy.exe | '$GH'/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_windows_amd64.zip

# --- PAR2: verify and repair the vault .zip files (and any other .par2 sets) ---
mac-arm64,mac-intel | bin:par2      | '$GH'/Parchive/par2cmdline/releases/download/v2.0.0/par2cmdline-2.0.0-macos-universal.zip
linux-x64           | bin:par2      | '$GH'/Parchive/par2cmdline/releases/download/v2.0.0/par2cmdline-2.0.0-linux-amd64.zip
linux-arm64         | bin:par2      | '$GH'/Parchive/par2cmdline/releases/download/v2.0.0/par2cmdline-2.0.0-linux-arm64.zip
windows-x64         | bin:par2.exe  | '$GH'/Parchive/par2cmdline/releases/download/v2.0.0/par2cmdline-2.0.0-win-x64.zip
windows-x64         | unzip:MultiPar | '$GH'/Yutaka-Sawada/MultiPar/releases/download/v1.3.3.6/MultiPar1336.zip

# --- pmtiles: inspect, verify and re-cut map tile files ---
mac-arm64   | bin:pmtiles     | '$GH'/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles-1.31.2_Darwin_arm64.zip
mac-intel   | bin:pmtiles     | '$GH'/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles-1.31.2_Darwin_x86_64.zip
linux-x64   | bin:pmtiles     | '$GH'/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles_1.31.2_Linux_x86_64.tar.gz
linux-arm64 | bin:pmtiles     | '$GH'/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles_1.31.2_Linux_arm64.tar.gz
windows-x64 | bin:pmtiles.exe | '$GH'/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles_1.31.2_Windows_x86_64.zip

# --- rclone: syncs Google Drive, and opens the encrypted documents backup (gdrive/) ---
mac-arm64   | bin:rclone     | https://downloads.rclone.org/rclone-current-osx-arm64.zip
mac-intel   | bin:rclone     | https://downloads.rclone.org/rclone-current-osx-amd64.zip
linux-x64   | bin:rclone     | https://downloads.rclone.org/rclone-current-linux-amd64.zip
linux-arm64 | bin:rclone     | https://downloads.rclone.org/rclone-current-linux-arm64.zip
windows-x64 | bin:rclone.exe | https://downloads.rclone.org/rclone-current-windows-amd64.zip

# --- CHIRP (radio programming) is not listed here: its download site blocks scripts.
#     ham/scripts/update_ham.py copies it from ~/Downloads instead (see ham/README.md).

# --- PDF / EPUB readers (Mac and phones read PDF built in) ---
windows-x64 | unzip:SumatraPDF | https://www.sumatrapdfreader.org/dl/rel/3.6.1/SumatraPDF-3.6.1-64.zip
linux-x64   | app | '$GH'/koreader/koreader/releases/download/v2026.07.1/koreader-v2026.07.1-x86_64.AppImage
linux-arm64 | app | '$GH'/koreader/koreader/releases/download/v2026.07.1/koreader-v2026.07.1-aarch64.AppImage
android     | app | '$GH'/koreader/koreader/releases/download/v2026.07.1/koreader-android-arm64-v2026.07.1.apk

# --- Phone maps with GPS navigation ---
android     | app | '$GH'/organicmaps/organicmaps/releases/download/2026.11.11-39-android/OrganicMaps-26111139-web-release.apk
'

mkdir -p "$DL" "$APPS"
fail=0

while IFS='|' read -r plats action url; do
  plats="$(echo "$plats" | xargs)"; action="$(echo "$action" | xargs)"; url="$(echo "$url" | xargs)"
  [[ -z "$plats" || "$plats" == \#* ]] && continue

  # Skip entries not matching --only.
  wanted=()
  IFS=',' read -ra ps <<< "$plats"
  for p in "${ps[@]}"; do
    [[ -z "$ONLY" || "$ONLY" == *",$p,"* ]] && wanted+=("$p")
  done
  [[ ${#wanted[@]} -eq 0 ]] && continue

  if (( LIST )); then printf "%-22s %-20s %s\n" "${wanted[*]}" "$action" "$url"; continue; fi

  # Kiwix "latest" links redirect to the real versioned filename; use that name.
  # Other hosts (GitHub) redirect to storage URLs with random names; keep the URL's name.
  real="$url"
  if [[ "$url" == "$KIWIX"/* ]]; then
    real="$(curl -fsIL -o /dev/null -w '%{url_effective}' "$url" 2>/dev/null || true)"
    if [[ -z "$real" ]]; then echo "FAIL  cannot reach $url" >&2; fail=1; continue; fi
  fi
  file="$(basename "${real%%\?*}")"

  if [[ -f "$DL/$file" ]]; then
    echo "have  $file"
  else
    echo "get   $file"
    if ! curl -fL --retry 3 --retry-delay 5 -C - -s -S -o "$DL/$file.part" "$real"; then
      echo "FAIL  $file" >&2; fail=1; continue
    fi
    mv "$DL/$file.part" "$DL/$file"
  fi

  for p in "${wanted[@]}"; do
    dest="$APPS/$p"; mkdir -p "$dest"
    case "$action" in
      app)
        cp -p "$DL/$file" "$dest/$file"
        [[ "$file" == *.AppImage || "$file" == *.appimage ]] && chmod +x "$dest/$file"
        ;;
      bin:*|unzip:*)
        tmp="$(mktemp -d)"
        case "$file" in
          *.zip)    unzip -q -o "$DL/$file" -d "$tmp" ;;
          *.tar.gz) tar -xzf "$DL/$file" -C "$tmp" ;;
          *) echo "FAIL  don't know how to unpack $file" >&2; fail=1; rm -rf "$tmp"; continue ;;
        esac
        if [[ "$action" == bin:* ]]; then
          name="${action#bin:}"
          found="$(find "$tmp" -type f -name "$name" | head -1)"
          if [[ -z "$found" ]]; then echo "FAIL  $name not found in $file" >&2; fail=1
          else cp "$found" "$dest/$name"; chmod +x "$dest/$name"; fi
        else
          dir="$dest/${action#unzip:}"
          rm -rf "$dir"; mkdir -p "$dir"; cp -R "$tmp"/. "$dir"/
        fi
        rm -rf "$tmp"
        ;;
    esac
  done
done <<< "$MANIFEST"

(( LIST )) && exit 0

# Checksums of everything downloaded, for checking the copies later with no internet:
#   cd tools/downloads && shasum -a 256 -c SHA256SUMS
( cd "$DL" && ls | grep -vE '^SHA256SUMS$|\.part$' | while read -r f; do shasum -a 256 "$f"; done > SHA256SUMS )

echo
du -sh "$DL" "$APPS" 2>/dev/null
if (( fail )); then echo "Some downloads failed (see FAIL lines). Re-run to retry." >&2; exit 1; fi
echo "All applications downloaded."
