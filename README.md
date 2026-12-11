# Prepper Vault

An offline library for when the internet is gone: Wikipedia, medical and how-to libraries,
military field manuals, a street map of the US, and the apps to open all of it on Mac,
Windows, Linux, Raspberry Pi and Android.

## Start here (offline)

| Computer | Do this |
|---|---|
| **Mac** | Double-click `tools/start-mac-linux.command` |
| **Windows** | Double-click `tools/start-windows.bat` |
| **Linux / Raspberry Pi** | Run `tools/start-mac-linux.command` in a terminal |

Then open a web browser:
- `http://localhost:47081/`: Wikipedia and the other libraries (search box at the top).
- `http://localhost:47080/maps/viewer/`: the US map.
- `http://localhost:47080/`: every file on the drive.

Phones on the same Wi-Fi or hotspot can use the address the start script prints. Details for
each kind of device, including iPhone, are in [APPLICATIONS.md](APPLICATIONS.md).

## What's where

| Folder | What's in it |
|---|---|
| `wikipedia/` | Wikipedia without sports, celebrities and pop culture (`.zim`, open with Kiwix). [README](wikipedia/README.md) |
| `kiwix/` | Other offline libraries: medicine, water, food, repair, Q&A sites, books (`.zim`) |
| `torrents/trex/T.Rex Arms Field Manual Vault - Readable/` | About 1,000 field manuals as PDF and text. Start with `CATALOG.md`. [README](torrents/trex/README.md) |
| `gdrive/` | **Encrypted** backup of important documents from Google Drive. Open with `gdrive/open-documents` (asks for the password). [README](gdrive/README.md) |
| `ham/` | Ham radio: frequency card, radio manuals, CHIRP channel lists and radio backups. Start with `FREQUENCIES.md`. [README](ham/README.md) |
| `maps/` | Offline map viewer, with the US map in `maps/data/tiles/`. [README](maps/README.md) |
| `tools/` | Start scripts, and the apps for every platform in `tools/apps/` |
| [SOURCES.md](SOURCES.md) | Where everything came from and how to get it again |

## Keeping it up to date (needs internet and the Mac with the scripts)

The scripts on the Mac write all big downloads straight to this drive. The drive's location is
set in `drive.conf` on the Mac. To bring the drive up to date:

```bash
python3 tools/sync-to-drive.py            # what would change (changes nothing)
python3 tools/sync-to-drive.py copy       # after editing scripts or docs on the Mac
python3 tools/sync-to-drive.py fetch      # download new versions of libraries, map, apps
python3 tools/sync-to-drive.py verify     # check every file's checksum
```

Updating Wikipedia is a longer, separate process: see [wikipedia/README.md](wikipedia/README.md).
