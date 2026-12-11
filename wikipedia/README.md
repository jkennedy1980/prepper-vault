# Wikipedia (filtered)

On the drive, this folder holds an offline copy of English Wikipedia with pictures. Sports, celebrities, film, TV,
music, video games, politics, military history, schools, companies, royalty, ships, trains and
historic-building listings have been taken out.

| File | What it is |
|---|---|
| `wikipedia_en_all_filtered_YYYY-MM.zim` | The filtered Wikipedia. Open it with Kiwix, or run the start script and go to http://localhost:47081/ |
| `CONTENTS.txt` | SHA-256 of each `.zim`. To check the files: `cd wikipedia && shasum -a 256 -c CONTENTS.txt` |
| `FILTER-REPORT.txt` | Counts and sizes from the last filter run, and the most common topics among kept and dropped pages |
| `FILTER-DROPPED.txt` | Every dropped title, and the line in the rules file that dropped it |
| `scripts/` | The downloader, the filter, and their settings (see below). Kept on the Mac and copied to the drive by `tools/sync-to-drive.py copy` |
| `.venv/` | (Mac only) Python environment for the filter. It's created automatically, and it's safe to delete |

Current copy: `wikipedia_en_all_filtered_2026-08.zim`, 77.1 GB, made 2026-12-05 from Kiwix's
`wikipedia_en_all_maxi_2026-08.zim` (127.4 GB). It has 6.9 M pages; about 4 M pages and
2.7 M pictures were dropped.

---

## Updating to a newer Wikipedia

Kiwix publishes a new full English Wikipedia every few months. Updating takes about half a day,
most of it unattended. Run every command from the `prepper-vault` folder.

### Before you start

- **The drive plugged in.** The scripts read and write `wikipedia/` on the drive named in
  `drive.conf`, and stop if it isn't there. To work on the Mac instead, put `PREPPER_DRIVE=local`
  in front of each command.
- **Free space on the drive: about 220 GB.** That covers the full download (about 127 GB), the new filtered copy
  (about 80 GB) and temporary space for the search index. The old filtered copy stays until the end.
- **Power:** keep the Mac plugged in, with the lid open. `caffeinate` stops idle sleep, but it can't
  stop sleep on battery or with the lid closed. A sleeping Mac pauses the job, and last time that
  stretched it to two days. Also turn on: System Settings → Battery → Options → "Prevent automatic
  sleeping on power adapter when the display is off".
- **Memory:** quit Docker Desktop and other memory-hungry apps. Building the search index uses a
  lot of RAM, and heavy swapping slows everything down.
- **Internet**, for the download and for installing the filter's Python package the first time.

### 1. Download the full Wikipedia (about 40 minutes at 50 MB/s)

```bash
python3 wikipedia/scripts/download_zims.py --only wikipedia_en_all --dry-run   # what's new, and how big
python3 wikipedia/scripts/download_zims.py --only wikipedia_en_all
```

- The downloader looks up the newest version in the Kiwix catalog. If the filtered copy you already
  have was made from that version, it says `have` and stops.
- If the download is interrupted, run the same command again to resume.
- The file is checked against Kiwix's SHA-256 before it's moved into place.
- `aria2c` is faster than curl because it downloads from several mirrors at once: `brew install aria2`.

### 2. Check what the filter would drop (about 1.5 hours, writes nothing big)

```bash
python3 wikipedia/scripts/filter_wikipedia.py
```

This reads the newest `wikipedia_en_all_maxi_*.zim` and writes `FILTER-REPORT.txt` and
`FILTER-DROPPED.txt`. It doesn't change any `.zim` file. Look over:
- **The estimated size**, near the top.
- **"Most common projects among KEPT pages":** candidates for more cuts.
- **`FILTER-DROPPED.txt`:** search it for anything you'd want to keep, for example
  `grep -i "water" wikipedia/FILTER-DROPPED.txt`.

If you change the rules (see below), run this again.

### 3. Build the filtered copy (about 8 hours)

```bash
caffeinate -i python3 wikipedia/scripts/filter_wikipedia.py build 2>&1 | tee wikipedia/filter-build.log
```

- The new file is written to `wikipedia/.partial/`. It's moved to
  `wikipedia/wikipedia_en_all_filtered_<date>.zim` only when complete, so stopping partway never
  leaves a broken file behind.
- At the end the build opens the new file and reports the page count and whether search works.
- Progress estimates like "~800 min left" jump around and include any time the Mac was asleep.

### 4. Check it, then tidy up

1. Open the new file in Kiwix, or browse it at http://localhost:47081/. Search for a few things you care about.
2. Record its checksum: `shasum -a 256 wikipedia/wikipedia_en_all_filtered_<date>.zim`, and add it to
   `CONTENTS.txt` in the same `hash  filename` format. Running the downloader again also rewrites
   CONTENTS.txt, but it only keeps checksums it already knows.
3. Delete the full download (`wikipedia_en_all_maxi_<date>.zim`) and the **old** filtered copy. Once a
   filtered copy of a version exists, the downloader treats that version as downloaded and won't
   fetch it again.
4. If you keep a copy on a phone, copy the new file there and delete the old one.

---

## Changing what's left out

The rules are in [`scripts/wikipedia-filter.txt`](scripts/wikipedia-filter.txt). Each line is
`keep|drop  FIELD  PATTERN`, and **the first rule that matches an article wins**. Articles that
match no rule are kept.

- `project`: a WikiProject tag on the article, e.g. `Medicine`, `Football`,
  `Biography/sports and games work group`. Nearly every article has 2–5 of these, and they're the
  main way the filter decides. The report's project lists show the exact names to use.
- `importance`: the rating any project gave the article: `Top`, `High`, `Mid`, `Low`.
- `title`: the article title, e.g. `\(album\)`.

Patterns are case-insensitive regular expressions. Use `^Name(/|$)` to match a project and its
task forces, e.g. `^Military history(/|$)` also matches `Military history/World War II task force`.

How the file is laid out now:
1. **Always keep** practical and science subjects (medicine, plants, animals, engineering, tools,
   firearms, radio, maps, disaster management...).
2. **Drop** sports and entertainment people, but keep writers and artists.
3. **Drop** sports.
4. **Drop** film, TV, music, games and similar.
5. **Drop by title**: albums, songs, episodes, sports seasons.
6. **Keep** anything rated Top or High importance (e.g. World War II, Lincoln, Harvard).
7. **Drop** elections, military history, politicians, politics, royalty, schools and universities,
   companies, ships, trains and historic-building listings.

Because 6 comes after 2–5, famous athletes and pop stars are still dropped. To keep famous ones of
everything, move the `keep importance` line to just after section 1.

To get something back, add a `keep` line **above** the rule that drops it. `FILTER-DROPPED.txt`
shows that rule's line number. Then run the report and build again. The filter can only work from
a full download, so loosening the rules means downloading the full Wikipedia again.

---

## If something goes wrong

| Problem | What to do |
|---|---|
| Download stopped | Run the same command again; it resumes from `wikipedia/.partial/` |
| "checksum mismatch" | Delete the file it names in `.partial/` and download again |
| Build is very slow | Check that the Mac isn't sleeping or swapping heavily (Activity Monitor → Memory). Quit Docker and other big apps |
| Build stopped partway | Delete `wikipedia/.partial/` and run `build` again. It starts from the beginning |
| `libzim` install fails | It needs internet the first time. Delete `wikipedia/.venv/` and run again |
| Kiwix entry was renamed | Search https://library.kiwix.org and update the name in `scripts/zims.txt` |

More background on the download and every other library is in [`../SOURCES.md`](../SOURCES.md).
