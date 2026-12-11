# Applications for the Offline Vault

Every program needed to open what's on this drive is **stored on the drive itself**,
for Mac, Windows, Linux, Raspberry Pi and Android. Nothing needs to be downloaded
when the internet is gone.

> **Do this while you still have internet:**
> 1. Run `tools/download-apps.sh` (about 2 GB, a few minutes).
> 2. On each **iPhone**, install the App Store apps in [iPhone](#iphone). iPhones can't install apps from a drive.
> 3. Test it: double-click the start script for your computer and open the map.

---

## Quick start (offline)

| Computer | Do this |
|---|---|
| **Mac** | Double-click `tools/start-mac-linux.command` |
| **Windows** | Double-click `tools/start-windows.bat` |
| **Linux / Raspberry Pi** | Run `tools/start-mac-linux.command` in a terminal |

Then open in any web browser on that computer:

| Address | What |
|---|---|
| `http://localhost:47080/maps/viewer/` | Offline US map |
| `http://localhost:47080/` | Browse every file on the drive (manuals, PDFs) |
| `http://localhost:47081/` | Wikipedia (once `.zim` files are in `wikipedia/`) |

**Phones and other computers:** connect them to the same Wi-Fi or hotspot and use
the address the script prints, such as `http://192.168.1.20:47080/maps/viewer/`. No
apps are needed. Safari or Chrome is enough.

---

## What reads what

| Content | Mac | Windows | Linux / Pi | Android | iPhone |
|---|---|---|---|---|---|
| **PDF manuals** | Preview (built in) | SumatraPDF *(on drive)* or Edge (built in) | KOReader *(on drive)* or browser | KOReader *(on drive)* or browser | Files app (built in) |
| **EPUB manuals** | Books (built in) | SumatraPDF *(on drive)* | KOReader *(on drive)* | KOReader *(on drive)* | Books (built in) |
| **Markdown manuals** | Any text editor | Notepad | Any text editor | Browser | Files app |
| **`.zip` archives** | Built in | Built in | `unzip` (built in) | Files app | Files app |
| **Check / repair `.par2`** | `par2` *(on drive)* | MultiPar or `par2.exe` *(on drive)* | `par2` *(on drive)* | not possible | not possible |
| **Wikipedia `.zim`** | Kiwix *(on drive)* | Kiwix *(on drive)* | Kiwix *(on drive, x64)*; Pi: browser + start script | Kiwix *(on drive)* | Browser over Wi-Fi from a computer |
| **Offline map** | Browser + start script | Browser + start script | Browser + start script | Browser over Wi-Fi, or Organic Maps *(on drive)* | Browser over Wi-Fi from a computer |

---

## The applications

All are free. Versions are pinned in `tools/download-apps.sh`.

| App | What it's for | Platforms stored | Website |
|---|---|---|---|
| **Caddy** 2.11.9 | Single-file web server. Serves the map and drive files to browsers, with no install | Mac, Windows, Linux, Pi | caddyserver.com |
| **kiwix-serve** 3.8.x | Serves Wikipedia `.zim` files to any browser | Mac, Windows, Linux, Pi | kiwix.org |
| **Kiwix** (desktop / Android) | Reads `.zim` files directly, without a server | Mac, Windows, Linux, Android | kiwix.org |
| **par2** (par2cmdline 2.0.0) | Verifies and **repairs** damaged files using `.par2` recovery files | Mac, Windows, Linux, Pi | github.com/Parchive/par2cmdline |
| **rclone** (current) | Opens the encrypted Google Drive backup (`gdrive/open-documents`), and makes the backup on the Mac | Mac, Windows, Linux, Pi | rclone.org |
| **CHIRP** (next) | Programs ham radios (Baofeng and hundreds more): channels, repeaters, backups. Files in `ham/` | Mac, Windows (Linux needs Python) | chirpmyradio.com |
| **MultiPar** 1.3.3.6 | Point-and-click PAR2 verify/repair for Windows | Windows | github.com/Yutaka-Sawada/MultiPar |
| **SumatraPDF** 3.6.1 | Small PDF + EPUB reader that runs without installing | Windows | sumatrapdfreader.org |
| **KOReader** 2026.07.1 | PDF + EPUB reader | Linux, Pi, Android | koreader.rocks |
| **Organic Maps** | Phone maps with GPS turn-by-turn navigation | Android | organicmaps.app |
| **pmtiles** 1.31.2 | Inspects, verifies and re-cuts the map tile file | Mac, Windows, Linux, Pi | protomaps.com |

### Where they are on the drive

```
tools/
├── download-apps.sh        downloads everything below (run while online)
├── start-mac-linux.command starts the servers on Mac / Linux / Pi
├── start-windows.bat       starts the servers on Windows
├── downloads/              original files exactly as published, plus SHA256SUMS
└── apps/
    ├── mac-arm64/   (Apple silicon: M1 and newer)   caddy, kiwix-serve, par2, pmtiles, Kiwix .dmg   117 MB
    ├── mac-intel/   (Intel Macs)                     same                                            124 MB
    ├── windows-x64/                                  caddy.exe, kiwix-serve.exe, par2.exe, pmtiles.exe,
    │                                                 Kiwix\, MultiPar\, SumatraPDF\                  454 MB
    ├── linux-x64/                                    caddy, kiwix-serve, par2, pmtiles,
    │                                                 Kiwix + KOReader AppImages                      324 MB
    ├── linux-arm64/ (Raspberry Pi 4/5, 64-bit OS)    caddy, kiwix-serve, par2, pmtiles, KOReader     154 MB
    └── android/                                      Kiwix, KOReader, Organic Maps .apk              186 MB
```

Total ≈ 2.2 GB (≈ 1.3 GB of ready-to-run apps + ≈ 0.9 GB of original downloads).

---

## Checking and repairing files with PAR2

The Field Manual Vault ships recovery files next to each archive:

```
Army Regulations.zip                    ← the data
Army Regulations.zip.par2               ← index: open/point at this one
Army Regulations.zip.vol000+25.par2     ← recovery blocks
Army Regulations.zip.vol025+25.par2       (more vol files = more damage
Army Regulations.zip.vol050+25.par2        that can be repaired)
Army Regulations.zip.vol075+25.par2
```

**Mac** (in Terminal, from the folder with the zips; use `mac-intel` on Intel Macs):

```bash
P=/Volumes/YourDrive/tools/apps/mac-arm64/par2

"$P" verify "Army Regulations.zip.par2"      # check one archive
"$P" repair "Army Regulations.zip.par2"      # fix it if verify reports damage

for f in *.zip.par2; do "$P" verify "$f"; done   # check every archive
```

**Linux / Raspberry Pi:** the same commands, with `tools/apps/linux-x64/par2` or `tools/apps/linux-arm64/par2`.

**Windows:**
- **Easiest:** open `tools\apps\windows-x64\MultiPar\MultiPar.exe`, then drag in the `.zip.par2` file.
  It verifies automatically and offers to repair.
- **Command line:**
  ```bat
  set P=E:\tools\apps\windows-x64\par2.exe
  "%P%" verify "Army Regulations.zip.par2"
  "%P%" repair "Army Regulations.zip.par2"
  for %f in (*.zip.par2) do "%P%" verify "%f"
  ```

What the results mean:
- `All files are correct, repair is not required`: the file is fine.
- `Repair is possible`: run `repair`. The original is kept as `*.1` until you delete it.
- `Repair is not possible`: too much damage. Restore that file from a second copy.

Tip: check everything once right after downloading, then every few months.
Drives can fail silently.

---

## iPhone

iOS only installs apps from the App Store, so **install these now while you have internet**:

| App | Why |
|---|---|
| **Kiwix** | Read a smaller Wikipedia copied onto the phone (top articles 6.5 GB, medicine 1.7 GB) |
| **Organic Maps** or **OsmAnd** | GPS maps and navigation on the phone. Download your state(s) inside the app now |
| **Books** (built in) | Read EPUB manuals. Open one from Files, then Share → Books |

Without those apps, an iPhone can still:
- Open **PDFs straight from the SSD** in the Files app (USB-C iPhones, or Lightning with Apple's camera adapter).
- Use the **map, Wikipedia and all files over Wi-Fi** in Safari, from a computer running the start script.

---

## Checking the app downloads are intact

```bash
cd tools/downloads && shasum -a 256 -c SHA256SUMS        # Mac / Linux
```
```bat
certutil -hashfile "tools\downloads\caddy_2.11.9_windows_amd64.zip" SHA256
```
The Windows command checks one file at a time. Compare the result with the matching line in `SHA256SUMS`.

## Troubleshooting

- **Mac: "cannot be opened because the developer cannot be verified":** right-click the
  program, choose Open, then Open again. For command-line tools that were copied via AirDrop or a browser, run
  `xattr -dr com.apple.quarantine tools/apps/mac-*` once.
- **Windows: "Windows protected your PC":** click More info, then Run anyway.
- **Windows Firewall prompt:** allow on **Private networks**, so phones can connect.
- **Phone can't reach the map:** make sure both devices are on the same Wi-Fi, and use the
  computer's IP address rather than `localhost`.
- **Linux: "permission denied":** run `chmod +x tools/apps/linux-*/* tools/*.command`.
- **Drive format:** use **exFAT** (works on Mac, Windows and Linux). FAT32 can't hold files over 4 GB.

## Updating the apps (while online)

1. Edit the version numbers in the `MANIFEST` section of `tools/download-apps.sh`.
   Kiwix links update automatically.
2. Run `tools/download-apps.sh` again. Existing files are kept and new versions are added.
3. Delete old versions from `tools/downloads/` if you want the space back.

## Not included yet

- **Immich**: photo backup from phones (needs Docker).
- **Routing / address search** for the map (GraphHopper, Photon).
- **Internet-in-a-Box**: a Raspberry Pi image that serves all of this as a Wi-Fi hotspot.
