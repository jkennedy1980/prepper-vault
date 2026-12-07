# T.Rex Arms Field Manual Vault

Public US military publications (field manuals, technical manuals, training material), collected and
cleaned up by T.Rex Arms and shared as a torrent. This folder holds the downloaded archive, a
trimmed-down readable copy, and the scripts that make one from the other.

| What | Size | What it is |
|---|---|---|
| **`T.Rex Arms Field Manual Vault - Readable/`** | 11 GB | **On the drive. Start here.** 994 manuals as plain PDF and Markdown files that open on any device. `CATALOG.md` lists them all with links |
| `T.Rex Arms Field Manual Vault/` | 101 GB | (Mac only) The original torrent download: 155 zips (PDF, EPUB, Markdown) with `.par2` repair files, `index.csv` and `SHA256SUMS`. Never modified |
| `FieldManualVault_2026-11.torrent` | 0.6 MB | The torrent that downloads the archive |
| `scripts/trex_vault.py` | | Download → check and repair → extract into the Readable folder |
| `scripts/curate.py`, `scripts/curation.txt` | | Decide which manuals to keep, and remove the rest from the Readable folder |

The version here is **2026-11**: 6,472 publications, downloaded 2026-12-02 and extracted 2026-12-03.
Torrent infohash `89249ed754c03e24ed35eedf82c1204a4b90a7c5`. The magnet link, trackers and checksum
notes are in [`../../SOURCES.md`](../../SOURCES.md#trex-arms-field-manual-vault-2026-11).

## The Readable folder

```
PDF/<Family>/<Group>/<DESIGNATION (YYYY-MM) Title>.pdf
MD/<Family>/<Group>/<DESIGNATION (YYYY-MM) Title>.md      text only, good for searching
```

- `CATALOG.md`: every kept manual, newest edition first, linked to its PDF.
- `CURATION-KEPT.txt` and `CURATION-DROPPED.txt`: what the rules kept and dropped, and which rule decided.
- `EXTRACTED.txt`: when it was extracted and from which torrent.
- `index.csv` and `README.md`: T.Rex's own catalog and notes.

Search the text of every manual:
`grep -ril "water purification" "T.Rex Arms Field Manual Vault - Readable/MD"`

## Which manuals are kept

[`scripts/curation.txt`](scripts/curation.txt) keeps what helps a family get by: survival, medical,
water, food, building, repair, communications and home security. It drops histories, declassified
files, standards, artillery, aircraft and army-organization manuals. That keeps 994 of 6,472 manuals
(12 GB instead of 65 GB for PDF + Markdown).

Each line is `keep|drop  FIELD  PATTERN`, and the first rule that matches wins. The fields are
`family`, `group`, `title`, `designation`, `branch`, `year`, `text` (designation + title) and a few others.

**To change what's kept** (run from the `prepper-vault` folder):

```bash
# 1. edit torrents/trex/scripts/curation.txt, then preview it:
python3 torrents/trex/scripts/curate.py            # report only: counts and sizes; writes CURATION-*.txt
# 2. to remove manuals you've stopped keeping:
python3 torrents/trex/scripts/curate.py apply      # deletes them from the Readable folder, rewrites CATALOG.md
# 3. to bring back manuals you've started keeping:
python3 torrents/trex/scripts/trex_vault.py extract
```

The zips are never changed, so anything dropped can be extracted again. To extract everything,
use `trex_vault.py extract --no-curate`. That needs about 65 GB, or about 105 GB with `--formats pdf,md,epub`.

## Updating to a newer vault, or rebuilding from scratch

T.Rex publishes new versions at https://www.trex-arms.com/field-manual-vault/download.

```bash
brew install aria2 par2                         # one-time
python3 torrents/trex/scripts/trex_vault.py     # download → verify/repair → extract (curated)
```

1. **download**: downloads or completes the archive from the `.torrent` (or the magnet link if the
   file is missing). It's skipped when all files are already present at the right size.
   `download --recheck` re-hashes everything.
2. **verify**: checks every zip against `SHA256SUMS`, and repairs damaged ones with the `.par2` files.
3. **extract**: unpacks the kept manuals into the Readable folder, checking each file against `index.csv`.

**For a new version:**
1. Save the new `.torrent` here.
2. Update `TORRENT` and `VAULT_NAME` near the top of `scripts/trex_vault.py`.
3. Run the command above.
4. Run `curate.py` to check that the rules still fit. New families or groups may need rules.

Useful options:
- The Readable folder is written to the drive named in `../../drive.conf`. `--out <folder>` puts it
  somewhere else, and `PREPPER_DRIVE=local` puts it here next to the archive.
- `--only Medical` works on the matching zips only.
- `--verify-existing` re-hashes files that were already extracted.

## Checking the files

- Whole archive: `cd "T.Rex Arms Field Manual Vault" && shasum -a 256 -c SHA256SUMS`
- One zip, with repair if needed: `par2 verify "<name>.zip.par2"`, then `par2 repair "<name>.zip.par2"`
- Readable folder: `python3 torrents/trex/scripts/trex_vault.py extract --verify-existing`

## Space

The 101 GB archive is only needed to re-extract, change the curation, or seed the torrent. If you
need room, you can delete `T.Rex Arms Field Manual Vault/` and keep just the Readable folder. Later,
`trex_vault.py download` can fetch it again from the `.torrent`, as long as people are still seeding it.
