# Ham radio

Manuals, programming files and frequency references for the family radios.

| Where | What |
|---|---|
| **[FREQUENCIES.md](FREQUENCIES.md)** | **Start here.** Calling, weather, FRS/GMRS, MURS, marine and CB frequencies, and how to call for help |
| `chirp/` | Channel lists (`.csv`) for CHIRP, with a readable table (`.md`) of each. `lajolla_bf-f8hp-pro` holds the San Diego ARES/RACES/SKYWARN repeaters, weather, fire, air and local channels |
| `radios/baofeng-bf-f8hp-pro/` | Manual, and `chirp/`: images of the radio's memory (`.img`) saved by CHIRP each time it was read or programmed. The newest `_upload_` file is what's in the radio now; `_download_` files are what was read from it |
| `radios/baofeng-5rm/` | Manual (save it here; see below) |
| `radios/quansheng-uv-k6/` | Manual (save it here; see below). In CHIRP choose Quansheng **UV-K5**: one driver covers the UV-K5, K5(8) and K6 |
| `reference/` | ARRL US band chart, and the 2026–2030 Technician license question pool |
| `scripts/` | `update_ham.py` keeps this folder up to date; `sources.txt` lists the documents |

## Programming a radio with CHIRP (offline)

CHIRP is free radio programming software. It's on the drive in `tools/apps/`:
- **Mac:** `tools/apps/mac-arm64/CHIRP-next-*-mac.app.zip` (`mac-intel/` on Intel Macs). Double-click
  the zip, then open `CHIRP.app` (right-click → Open the first time).
- **Windows:** `tools/apps/windows-x64/chirp-next-*-win32.zip`. Unzip it, then run `chirpwx.exe`.
  Programming cables may need a driver; Windows usually finds it.
- **Linux:** CHIRP needs Python and wxPython installed (see chirpmyradio.com), so it can't run straight from the drive.

To program a radio:
1. Connect the programming cable to the computer and the radio, and turn the radio on.
2. **Radio → Download from radio.** Choose the port, then vendor/model (Baofeng **BF-F8HP-PRO**,
   Baofeng **5RM**, or Quansheng **UV-K5** for the UV-K6). This reads what's in the radio. Save it (`File → Save`) as a backup first.
3. **Open a channel list:** `File → Open` a `.csv` from `chirp/` and copy channels across, or open a
   saved `.img` from `radios/<radio>/chirp/` to restore a radio exactly.
4. **Radio → Upload to radio.**

**Restoring a radio:** open the newest `_upload_` `.img` for that model and upload it.

## Updating (on the Mac, with internet and the drive plugged in)

```bash
python3 ham/scripts/update_ham.py
```

This:
- saves every radio image CHIRP has made (it keeps a backup each time you read or program a radio),
- saves the channel lists you opened recently in CHIRP,
- downloads the PDFs in `scripts/sources.txt`,
- copies the CHIRP app from `~/Downloads`.

It also runs as part of `python3 tools/sync-to-drive.py fetch`.

To add other files, use `--add`. For an `.img` from a different radio, also give `--radio <folder>`:

```bash
python3 ham/scripts/update_ham.py --add ~/Downloads/new-repeaters.csv
python3 ham/scripts/update_ham.py --add ~/Downloads/radio.img --radio baofeng-5rm
```

**Things the script can't download** (the sites block scripts):
- **The 5RM and UV-K6 manuals:** open the links in `scripts/sources.txt` in a browser and save the
  PDFs as `ham/radios/baofeng-5rm/5RM-manual.pdf` and `ham/radios/quansheng-uv-k6/UV-K6-manual.pdf` on
  the drive. Check that the model on the cover matches.
- **New CHIRP versions:** CHIRP gets frequent updates for new radios. Download the macOS
  `.app.zip` and the Windows `-win32.zip` from https://archive.chirpmyradio.com/download?stream=next
  into `~/Downloads`, then run the script.
- **Repeater lists:** in CHIRP, **Radio → Query Source → RepeaterBook**, pick your area, and save the
  result as a `.csv`. Then run the script with `--add`.

**A new radio:**
1. Add its manual to `scripts/sources.txt`.
2. Read it once with CHIRP. Its backups are then filed under `radios/<vendor>-<model>/` automatically.
