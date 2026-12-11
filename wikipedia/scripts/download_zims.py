#!/usr/bin/env python3
"""Download Wikipedia and other offline libraries (.zim files) for Kiwix.

What to get is listed in zims.txt next to this script, grouped into presets:
  phone       small set for a phone (~15 GB)
  family      full Wikipedia with pictures plus practical, medical and how-to libraries (~170 GB)
  everything  family plus dictionary, more books, electronics Q&A and videos

Usage (from the prepper-vault folder):
  python3 wikipedia/scripts/download_zims.py --dry-run                 # what would be downloaded, and sizes
  python3 wikipedia/scripts/download_zims.py                           # download the "family" preset
  python3 wikipedia/scripts/download_zims.py --preset phone --dest /Volumes/Phone-SSD
  python3 wikipedia/scripts/download_zims.py --only wikipedia_en_medicine

  --dest DIR   puts Wikipedia files in DIR/wikipedia and the rest in DIR/kiwix
               (default: the prepper drive named in drive.conf; it stops if the drive isn't plugged in.
               PREPPER_DRIVE=local uses this prepper-vault folder instead)
  --skip NAME  leave out names containing this text (repeatable)

Each run looks up the newest version of every file in the Kiwix catalog. Files you already
have are skipped. A newer version replaces the old one after it has downloaded and checked out
(--keep-old to keep both). Interrupted downloads resume. Every file is checked against the
SHA-256 that Kiwix publishes. A list of what's on disk is written to CONTENTS.txt in each folder.

Downloads use aria2c if installed (faster: several mirrors at once; brew install aria2),
otherwise curl. Needs Python 3.8+, stdlib only.
"""
import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREPPER = HERE.parent.parent
sys.path.insert(0, str(PREPPER / "tools"))
import prepper_drive  # noqa: E402
MANIFEST = HERE / "zims.txt"
CATALOG = "https://library.kiwix.org/catalog/v2/entries"
ATOM = {"a": "http://www.w3.org/2005/Atom"}
METALINK = {"m": "urn:ietf:params:xml:ns:metalink"}
PRESETS = {"phone": {"phone"}, "family": {"family"}, "everything": {"family", "everything"}}
CHUNK = 8 * 1024 * 1024


def log(msg=""):
    print(msg, flush=True)


def gb(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e8 else f"{n / 1e6:.0f} MB"


def fetch(url):
    """GET a small document with curl (works where Python lacks CA certificates)."""
    r = subprocess.run(["curl", "-sSfL", "--retry", "3", "--max-time", "60", url],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"could not fetch {url}: {r.stderr.decode().strip()}")
    return r.stdout


# --------------------------------------------------------------------------- manifest + catalog

def read_manifest(preset, only, skip=()):
    wanted = PRESETS[preset]
    items = []
    for n, raw in enumerate(MANIFEST.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 3:
            sys.exit(f"{MANIFEST.name}:{n}: expected NAME FLAVOUR PRESETS, got: {raw!r}")
        name, flavour, presets = parts
        flavour = "" if flavour == "-" else flavour
        if only:
            if not any(o.lower() in name.lower() for o in only):
                continue
        elif not wanted & set(presets.split(",")):
            continue
        if any(s.lower() in name.lower() for s in skip):
            continue
        items.append((name, flavour))
    return items


def lookup(name, flavour):
    """Newest catalog entry for name+flavour -> dict(title, meta4, date) or None."""
    q = urllib.parse.urlencode({"name": name, "count": "50"})
    root = ET.fromstring(fetch(f"{CATALOG}?{q}"))
    best = None
    for e in root.findall("a:entry", ATOM):
        if (e.findtext("a:flavour", "", ATOM) or "") != flavour:
            continue
        links = [l for l in e.findall("a:link", ATOM) if l.get("type") == "application/x-zim"]
        if not links:
            continue
        date = e.findtext("a:updated", "", ATOM)
        if best is None or date > best["date"]:
            best = {"title": e.findtext("a:title", "", ATOM), "meta4": links[0].get("href"), "date": date}
    return best


def read_metalink(url):
    """(filename, size, sha256, [mirror urls]) from a Kiwix .meta4 file."""
    root = ET.fromstring(fetch(url))
    f = root.find("m:file", METALINK)
    sha = next((h.text for h in f.findall("m:hash", METALINK) if h.get("type") == "sha-256"), None)
    urls = [u.text for u in sorted(f.findall("m:url", METALINK), key=lambda u: int(u.get("priority", 99)))]
    return f.get("name"), int(f.findtext("m:size", "0", METALINK)), sha, urls


# --------------------------------------------------------------------------- download

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def download(item, dest_dir, use_aria2):
    dest_dir.mkdir(parents=True, exist_ok=True)
    final = dest_dir / item["file"]
    part = partial_path(dest_dir, item)          # downloads land here; moved into place once verified
    part.parent.mkdir(exist_ok=True)
    if use_aria2:
        # aria2 reads the metalink: several mirrors, per-piece checks, resumes by itself.
        meta = part.parent / (item["file"] + ".meta4")
        meta.write_bytes(fetch(item["meta4"]))
        cmd = ["aria2c", f"--dir={part.parent}", "--continue=true",
               "--file-allocation=none", "--max-connection-per-server=4", "--split=8",
               "--min-split-size=64M", "--summary-interval=30", "--console-log-level=warn",
               "--follow-metalink=mem", "--metalink-preferred-protocol=https", str(meta)]
        rc = subprocess.call(cmd)
        meta.unlink(missing_ok=True)
    else:
        url = item["urls"][0] if item["urls"] else item["meta4"].removesuffix(".meta4")
        cmd = ["curl", "-fL", "--retry", "10", "--retry-delay", "15", "--retry-all-errors",
               "-C", "-", "-o", str(part), url]
        rc = subprocess.call(cmd)
    if rc != 0:
        sys.exit(f"Download of {item['file']} stopped (exit {rc}). Run the same command again to resume.")

    if not part.exists() or part.stat().st_size != item["size"]:
        sys.exit(f"{part.name}: size {part.stat().st_size} but expected {item['size']}. Run again to resume.")
    log(f"  checking SHA-256 of {item['file']}...")
    got = sha256_file(part)
    if item["sha256"] and got != item["sha256"]:
        sys.exit(f"{item['file']}: checksum mismatch. Delete {part} and run again.")
    part.rename(final)
    for leftover in (part.with_name(part.name + ".aria2"),):
        leftover.unlink(missing_ok=True)
    try:
        part.parent.rmdir()                          # only if empty
    except OSError:
        pass
    return got


def partial_path(dest_dir, item):
    return dest_dir / ".partial" / item["file"]


def older_versions(dest_dir, item):
    """Older dated copies of the same name+flavour, e.g. wikipedia_en_all_maxi_2026-03.zim."""
    base = item["file"].rsplit("_", 1)[0]          # strip _YYYY-MM[x].zim
    rx = re.compile(re.escape(base) + r"_\d{4}-\d{2}[a-z]?\.zim$")
    return [p for p in dest_dir.glob(base + "_*.zim") if rx.match(p.name) and p.name != item["file"]]


def write_contents(dest_dir, checksums):
    zims = sorted(dest_dir.glob("*.zim"))
    if not zims:
        return
    old = {}
    cf = dest_dir / "CONTENTS.txt"
    if cf.exists():
        for line in cf.read_text(encoding="utf-8").splitlines():
            m = re.match(r"([0-9a-f]{64})  (\S+)", line)
            if m:
                old[m.group(2)] = m.group(1)
    old.update(checksums)
    lines = [f"# Kiwix .zim files in this folder. Updated {time.strftime('%Y-%m-%d %H:%M')}.",
             "# Open them with Kiwix, or run the start script and browse to http://localhost:47081/",
             "# Check them with:  shasum -a 256 -c CONTENTS.txt   (it warns about these # lines; that's fine)",
             "#"]
    lines += [f"#   {gb(z.stat().st_size):>9}  {z.name}" for z in zims]
    lines.append("")
    lines += [f"{old[z.name]}  {z.name}" for z in zims if z.name in old]
    cf.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preset", default="family", choices=list(PRESETS))
    ap.add_argument("--only", action="append", help="only names containing this text (repeatable); ignores --preset")
    ap.add_argument("--dest", type=Path, help="root folder; files go in DEST/wikipedia and DEST/kiwix "
                    "(default: the drive in drive.conf)")
    ap.add_argument("--skip", action="append", default=[], help="leave out names containing this text (repeatable)")
    ap.add_argument("--dry-run", action="store_true", help="show what would be downloaded, then stop")
    ap.add_argument("--keep-old", action="store_true", help="keep older versions after a newer one downloads")
    ap.add_argument("--curl", action="store_true", help="use curl even if aria2c is installed")
    args = ap.parse_args()

    args.dest = args.dest or prepper_drive.root()
    items = read_manifest(args.preset, args.only, args.skip)
    if not items:
        sys.exit("Nothing selected. Check --preset / --only and zims.txt.")
    log(f"Looking up {len(items)} libraries in the Kiwix catalog...")

    plan, missing = [], []
    for name, flavour in items:
        entry = lookup(name, flavour)
        if not entry:
            missing.append(f"{name} {flavour or '-'}")
            continue
        fname, size, sha, urls = read_metalink(entry["meta4"])
        folder = "wikipedia" if name.startswith("wikipedia_") else "kiwix"
        dest_dir = args.dest / folder
        item = {"name": name, "flavour": flavour, "title": entry["title"], "meta4": entry["meta4"],
                "file": fname, "size": size, "sha256": sha, "urls": urls, "dir": dest_dir}
        have = (dest_dir / fname).is_file() and (dest_dir / fname).stat().st_size == size
        filtered = dest_dir / re.sub(r"_(maxi|nopic|mini)_", "_filtered_", fname)
        if not have and fname.startswith("wikipedia_en_all_") and filtered.is_file():
            have = True                                # filter_wikipedia.py made a smaller copy of this version
        item["status"] = "have" if have else ("update" if older_versions(dest_dir, item) else "new")
        plan.append(item)

    log(f"\n{'File':58} {'Size':>9}  Status")
    for it in plan:
        log(f"{it['file']:58} {gb(it['size']):>9}  {it['status']}")
    for m in missing:
        log(f"{m:58} {'':>9}  NOT IN CATALOG (renamed or withdrawn; check library.kiwix.org)")
    todo = [it for it in plan if it["status"] != "have"]
    # aria2 pre-sizes nothing (--file-allocation=none) but writes pieces out of order, so a partial
    # file's size is only an estimate of what's already here.
    need = sum(it["size"] - (partial_path(it["dir"], it).stat().st_size
                             if partial_path(it["dir"], it).exists() else 0) for it in todo)
    args.dest.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(args.dest).free
    log(f"\nTotal {gb(sum(it['size'] for it in plan))}; to download {gb(need)} "
        f"({len(todo)} files); free on {args.dest}: {gb(free)}")

    if args.dry_run:
        return
    if need + 2e9 > free:
        sys.exit("Not enough free space. Use --dest on a bigger drive, --preset phone, or --only.")

    use_aria2 = bool(shutil.which("aria2c")) and not args.curl
    log(f"Downloading with {'aria2c' if use_aria2 else 'curl'}.\n")
    sums = {}
    for i, it in enumerate(todo, 1):
        log(f"[{i}/{len(todo)}] {it['title']}: {it['file']} ({gb(it['size'])})")
        got = download(it, it["dir"], use_aria2)
        sums.setdefault(it["dir"], {})[it["file"]] = got
        log("  OK")
    if not args.keep_old:
        for it in plan:                              # newest is present (downloaded now or before)
            for old in older_versions(it["dir"], it):
                log(f"Removing older version {old.name} (newer {it['file']} is here)")
                old.unlink()
    for d in {it["dir"] for it in plan}:
        write_contents(d, sums.get(d, {}))
    log("\nDone." + (" Nothing new to download." if not todo else ""))


if __name__ == "__main__":
    main()
