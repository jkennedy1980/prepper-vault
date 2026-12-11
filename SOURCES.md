# Sources

Where each piece of content on this drive came from, and how to get it again.
Each torrent's `.torrent` file, data and scripts are in their own folder under [`torrents/`](torrents/).

---

## T.Rex Arms Field Manual Vault (2026-11)

| | |
|---|---|
| **Stored at** | [`torrents/trex/`](torrents/trex/) (see its [README](torrents/trex/README.md)) |
| **Torrent file** | [`torrents/trex/FieldManualVault_2026-11.torrent`](torrents/trex/FieldManualVault_2026-11.torrent) |
| **Download page** | https://www.trex-arms.com/field-manual-vault/download |
| **Size** | 107.98 GB, 927 files (PDF 65.8 GB, EPUB 41.5 GB, MD 0.8 GB, plus index and checksums) |
| **Torrent type** | Hybrid BitTorrent v1 + v2 |
| **Infohash (v1)** | `89249ed754c03e24ed35eedf82c1204a4b90a7c5` |
| **Infohash (v2)** | `1215126e9ba02dab3b7f69ff5cb09ade414e6dbe2bcd29d279ad1c9c61a7cc58` |
| **Downloaded** | 2026-12-02 with BiglyBT. All 927 files present with correct sizes |

**Magnet link** (paste into any torrent client):

```
magnet:?xt=urn:btih:89249ed754c03e24ed35eedf82c1204a4b90a7c5&dn=T.Rex%20Arms%20Field%20Manual%20Vault&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337%2Fannounce&tr=udp%3A%2F%2Fopen.demonii.com%3A1337%2Fannounce&tr=udp%3A%2F%2Fopen.stealth.si%3A80%2Fannounce&tr=udp%3A%2F%2Ftracker.torrent.eu.org%3A451%2Fannounce&tr=udp%3A%2F%2Fexodus.desync.com%3A6969%2Fannounce&tr=udp%3A%2F%2Fexplodie.org%3A6969%2Fannounce
```

Trackers: `tracker.opentrackr.org:1337`, `open.demonii.com:1337`, `open.stealth.si:80`,
`tracker.torrent.eu.org:451`, `exodus.desync.com:6969`, `explodie.org:6969` (all UDP).

**About the `.torrent` file's checksum:** the download page lists the `.torrent` file's SHA-256 as
`e3bd94f1e1d2f0ba40007718fdb52a863379f8333f74a2007c7caaf381204bb9`. The copy here hashes
differently (`53e2a5ca…2601`) because it came from BiglyBT's library, and BiglyBT adds its own
`torrent filename` field to `.torrent` files it stores. The torrent's identity (the infohash above)
and its file list are unchanged, so it works the same in any client.

**Preparing it for the drive:** [`torrents/trex/scripts/trex_vault.py`](torrents/trex/scripts/trex_vault.py) runs
the whole process:

```bash
brew install aria2 par2                       # one-time; needs internet
python3 torrents/trex/scripts/trex_vault.py         # download → verify/repair → extract PDF + Markdown
```

1. **download**: gets or completes the archive from the torrent with aria2. Skipped when all
   927 files are already present at the correct size. `download --recheck` re-hashes everything
   and re-fetches bad pieces.
2. **verify**: checks all 155 zips against `SHA256SUMS`, and repairs damaged ones with their `.par2` files.
3. **extract**: unpacks into `torrents/trex/T.Rex Arms Field Manual Vault - Readable/` as
   `PDF|MD/<Family>/<Group>/<DESIGNATION (YYYY-MM) Title>.<ext>`. Every file is checked against
   `index.csv` as it's written. The zips are uncompressed, so this adds about **63 GB** for PDF + Markdown, or
   about **105 GB** with `--formats pdf,md,epub`.

Options: `--out <folder>` to extract straight onto the drive, `--only <text>` to process only matching
zips (e.g. `--only Medical`), and `--verify-existing` to re-hash files that were already extracted.

**Keeping only the useful manuals:** [`torrents/trex/scripts/curation.txt`](torrents/trex/scripts/curation.txt) lists
keep/drop rules aimed at keeping a family going: survival, medical, water, food, building, repair,
communications and home security. It drops histories, declassified files, standards, artillery,
aircraft and army-organization manuals. It keeps about 1,000 of the 6,472 manuals (about 12 GB of PDF + Markdown).

```bash
python3 torrents/trex/scripts/curate.py          # report only; writes CURATION-KEPT.txt / CURATION-DROPPED.txt
python3 torrents/trex/scripts/curate.py apply    # delete dropped manuals from the Readable folder, write CATALOG.md
```

`trex_vault.py extract` follows the same rules (`--no-curate` to extract everything). The zips are
never changed, so to restore a dropped manual, edit the rules and run `extract` again.

**Checking the data:**
- Whole vault: `cd "torrents/trex/T.Rex Arms Field Manual Vault" && shasum -a 256 -c SHA256SUMS`
- Check and repair a single archive: `par2 verify "<name>.zip.par2"` (see [APPLICATIONS.md](APPLICATIONS.md#checking-and-repairing-files-with-par2))
- Or let a torrent client recheck: add the torrent, point it at `torrents/trex/`, then run "Force recheck".

**Helping others download it:** a torrent client can share your copy with other people (seeding). Add the
torrent or magnet link and set the save location to `torrents/trex/`, so it finds the existing
files instead of downloading again.

---

## Wikipedia and other offline libraries (Kiwix .zim files)

| | |
|---|---|
| **Stored at** | `wikipedia/` (Wikipedia) and `kiwix/` (everything else), on the drive named in `drive.conf` |
| **Source** | Kiwix catalog, https://library.kiwix.org (files from download.kiwix.org and its mirrors) |
| **What to get** | [`wikipedia/scripts/zims.txt`](wikipedia/scripts/zims.txt): 37 libraries in three presets |
| **Read with** | Kiwix app, or the start script → `http://localhost:47081/` |

**Presets** (sizes as of 2026-12):

| Preset | Size | What's in it |
|---|---|---|
| `phone` | ~13 GB | Top 50k Wikipedia articles with pictures, medical Wikipedia, MDWiki, survival libraries (water, food, knots, canning, post-disaster), Appropedia |
| `family` (default) | ~158 GB | Full Wikipedia with pictures (127 GB), Wikibooks, Wikivoyage, the medical and survival sets, military medicine textbooks, iFixit, CD3WD, Stack Exchange Q&A (DIY, gardening, cooking, outdoors, car repair, woodworking, ham radio...), Gutenberg agriculture and medicine books |
| `everything` | ~193 GB | `family` plus Wiktionary, Gutenberg technology books, electronics Q&A, medical textbooks, self-reliance videos |

```bash
python3 wikipedia/scripts/download_zims.py --dry-run          # list files, sizes, free space
python3 wikipedia/scripts/download_zims.py                    # download the family preset
python3 wikipedia/scripts/download_zims.py --preset phone --dest /Volumes/PhoneDrive   # a different drive
python3 wikipedia/scripts/download_zims.py --only ifixit      # one library
```

- **Files go straight to the prepper drive** named in `drive.conf`. The script stops if the drive
  isn't plugged in; `PREPPER_DRIVE=local` saves into this folder instead.
- **Each run looks up the newest version.** Re-running updates everything; a new version replaces
  the old one once it has downloaded and verified (`--keep-old` keeps both).
- **Interrupted downloads resume** from `.partial/` in the destination folder.
- **Every file is checked** against the SHA-256 Kiwix publishes, and the checksums are saved in
  `CONTENTS.txt` in each folder: `cd wikipedia && shasum -a 256 -c CONTENTS.txt`.
- Uses aria2 if installed (several mirrors at once, `brew install aria2`), otherwise curl.

### Filtering Wikipedia (optional)

[`wikipedia/scripts/filter_wikipedia.py`](wikipedia/scripts/filter_wikipedia.py) makes a smaller copy
of full Wikipedia that leaves out sports, celebrities, films, TV, music and video games. The rules
are in [`wikipedia/scripts/wikipedia-filter.txt`](wikipedia/scripts/wikipedia-filter.txt) and match the
WikiProject tags every article carries (e.g. `Football`, `Biography/WikiProject Musicians`) and
titles (e.g. `(album)`). Practical and science subjects are protected first, so a physician who also
played football stays.

```bash
python3 wikipedia/scripts/filter_wikipedia.py           # report only: counts, sizes, what's dropped
python3 wikipedia/scripts/filter_wikipedia.py build     # write wikipedia_en_all_filtered_<date>.zim
```

- **Read the report first.** `wikipedia/FILTER-REPORT.txt` shows the projects most common among
  kept and dropped pages, and `FILTER-DROPPED.txt` lists every dropped title with the rule that dropped it.
- **What `build` does:** leaves out the dropped articles, their redirects and any pictures only they
  used. It turns links to dropped articles into plain text, and rebuilds search.
- **Time and space:** expect several hours. The original stays until you delete it (or pass
  `--delete-original`), so you need room for both, plus temporary space for the search index.
- **Results (2026-12, `wikipedia_en_all_maxi_2026-08`):** 127.4 GB → **77.1 GB**. 6.9 M pages kept,
  about 4 M dropped, 2.7 M unused pictures left out. Search works, and no images were missing in a random sample.
  The build took about 8 hours of running time on a MacBook. Keep it plugged in and awake: `caffeinate`
  can't stop sleep on battery or with the lid closed.
- **Importance:** any article a project rates Top or High importance survives the later drops
  (World War II, Lincoln, Harvard). The sports and entertainment drops come first, so famous athletes
  and pop stars still go.
- Once the filtered copy is there, the downloader counts that Wikipedia version as downloaded, so you can
  delete the original.
- **First run** installs the `libzim` Python package into `wikipedia/.venv` (needs internet once).
- **After updating Wikipedia**, run `build` again on the new file.

---

## Other content

| Content | Source | How to get it |
|---|---|---|
| US map tiles | Protomaps daily build (https://build.protomaps.com) | `maps/scripts/extract-us-pmtiles.sh` |
| Raw US OpenStreetMap data | Geofabrik (https://download.geofabrik.de/north-america/us.html) | `maps/scripts/download-osm.sh` |
| Applications | See [APPLICATIONS.md](APPLICATIONS.md) | `tools/download-apps.sh` |
| Ham radio manuals, band chart, license question pool, CHIRP | `ham/scripts/sources.txt`; CHIRP from chirpmyradio.com | `ham/scripts/update_ham.py` (see [ham/README.md](ham/README.md)) |
| Important documents (encrypted) | Your Google Drive, folders in `gdrive/scripts/folders.txt` | `gdrive/scripts/sync_gdrive.py` (see [gdrive/README.md](gdrive/README.md)) |
