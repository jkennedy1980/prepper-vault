#!/usr/bin/env python3
"""Set up the prepper drive and keep it up to date.

The drive (named in drive.conf) has the same layout as this prepper-vault folder, so the start
scripts work from it on any computer. Big data lives only on the drive: the download, filter and
extract scripts write there directly. This Mac keeps the scripts and docs, and copies them over.

Usage (from the prepper-vault folder):
  python3 tools/sync-to-drive.py            # plan: what each step would do, and free space. Changes nothing.
  python3 tools/sync-to-drive.py copy       # copy scripts, docs and the map viewer to the drive
  python3 tools/sync-to-drive.py migrate    # one time: copy big data already on this Mac to the drive
  python3 tools/sync-to-drive.py fetch      # download Kiwix libraries, US map tiles and apps onto the drive
  python3 tools/sync-to-drive.py verify     # check the checksums of everything on the drive
  python3 tools/sync-to-drive.py setup      # first time: copy, migrate, fetch, verify

copy     Run it after changing any script or doc. The drive's copy of tools/, maps/ and the
         scripts folders is made to match this Mac, including removing files the Mac no
         longer has (it lists them and asks first; --yes skips the question). The data folders
         (Wikipedia, Kiwix, manuals, map tiles, apps) are never touched.
migrate  Copies Wikipedia, Kiwix libraries, the T.Rex Readable folder, apps and map tiles from
         this Mac to the drive. Never deletes anything. Skips files the drive already has, and
         .zim files the drive has a newer version of. Afterwards the Mac copies can be deleted.
fetch    Runs the downloaders, which save straight onto the drive: wikipedia/scripts/download_zims.py
         (--preset, default family; full Wikipedia is left out, see wikipedia/README.md),
         maps/scripts/extract-us-pmtiles.sh (only if the drive has no map yet),
         tools/download-apps.sh, ham/scripts/update_ham.py (manuals, CHIRP files and app), and
         gdrive/scripts/sync_gdrive.py (encrypted Google Drive backup; once it's set up). Re-run any time to update; finished files are skipped.
verify   SHA-256 of every .zim (against CONTENTS.txt), every manual (against index.csv) and
         every app download (against SHA256SUMS), plus a check of the map file.

Options: --yes, --preset phone|family|everything, --skip-maps, --skip-kiwix, --skip-apps,
         --skip-gdrive, --skip-ham.
Needs Python 3.8+ (stdlib) and rsync.
"""
import argparse
import csv
import hashlib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
VAULT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(VAULT / "wikipedia" / "scripts"))
import prepper_drive  # noqa: E402
import download_zims  # noqa: E402  (for CONTENTS.txt handling)

READABLE = "torrents/trex/T.Rex Arms Field Manual Vault - Readable"
SKIP = [".DS_Store", "._*", "__pycache__/", "*.pyc", ".venv/", ".partial/", "*.log", "*.part", "*.aria2"]

# Mirrored from this Mac (Mac is the source). Excluded paths are data and are left alone.
CODE_DIRS = [
    ("tools", "tools/", ["/apps/", "/downloads/"]),
    ("maps", "maps/", ["/data/"]),
    ("wikipedia scripts", "wikipedia/scripts/", []),
    ("T.Rex scripts", "torrents/trex/scripts/", []),
    ("gdrive scripts", "gdrive/scripts/", []),
    ("ham scripts", "ham/scripts/", []),
]
CODE_FILES = ["README.md", "SOURCES.md", "APPLICATIONS.md", "wikipedia/README.md",
              "torrents/trex/README.md", "torrents/trex/*.torrent",
              "gdrive/README.md", "gdrive/open-documents.command", "gdrive/open-documents.bat",
              "ham/README.md", "ham/FREQUENCIES.md"]

# Copied once from this Mac, never deleted (the drive is the source from now on).
DATA = [
    ("apps (installers)", "tools/downloads/"),
    ("apps (ready to run)", "tools/apps/"),
    ("T.Rex manuals", READABLE + "/"),
    ("map tiles", "maps/data/"),
]
ZIM_DIRS = ["wikipedia", "kiwix"]
REPORTS = ["wikipedia/FILTER-REPORT.txt", "wikipedia/FILTER-DROPPED.txt"]


def log(msg=""):
    print(msg, flush=True)


def gb(n):
    return download_zims.gb(n)


def rsync(src, dst, excludes=(), delete=False, dry=False, progress=False):
    cmd = ["rsync", "-rtL", "--modify-window=2"]          # exFAT keeps coarser timestamps than APFS
    cmd += ["-n", "-i"] if dry else []
    cmd += ["--delete"] if delete else []
    cmd += ["--progress"] if progress and not dry else []
    for e in list(SKIP) + list(excludes):
        cmd.append(f"--exclude={e}")
    src, dst = str(src), str(dst)
    if Path(src).is_dir():                                # copy the folder's contents, not the folder
        src, dst = src.rstrip("/") + "/", dst.rstrip("/") + "/"
    cmd += [src, dst]
    if dry:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"rsync failed: {r.stderr.strip()}")
        return r.stdout.splitlines()
    (Path(dst) if dst.endswith("/") else Path(dst).parent).mkdir(parents=True, exist_ok=True)
    if subprocess.call(cmd):
        sys.exit("rsync failed (see above). Is the drive full or unplugged?")
    return []


def size_of(path):
    p = Path(path)
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() else 0


def tidy(drive):
    """Remove the ._* files macOS leaves on exFAT drives (they look like junk on Windows)."""
    if shutil.which("dot_clean"):
        subprocess.run(["dot_clean", "-m", str(drive)], capture_output=True)


def need_drive():
    drive = prepper_drive.root()
    if drive == VAULT:
        sys.exit("drive.conf doesn't name a drive (or PREPPER_DRIVE=local), so there's nothing to sync to.")
    return drive


# --------------------------------------------------------------------------- copy (code + docs)

def code_files():
    for pattern in CODE_FILES:
        for f in sorted(VAULT.glob(pattern)):
            yield f.relative_to(VAULT)


def code_changes(drive):
    """[(label, changed, deletions)] for the mirrored folders."""
    out = []
    for label, rel, ex in CODE_DIRS:
        if not (VAULT / rel).is_dir():
            continue
        lines = rsync(VAULT / rel, drive / rel, ex, delete=True, dry=True)
        dels = [l.split(" ", 1)[1] for l in lines if l.startswith("*deleting")]
        changed = [l for l in lines if l[:1] in "<>" ]
        out.append((label, rel, changed, dels))
    return out


def step_copy(drive, yes):
    log("== copy: scripts, docs and the map viewer ==")
    changes = code_changes(drive)
    dels = [(rel, d) for _, rel, _, ds in changes for d in ds]
    allow = True
    if dels:
        log(f"These {len(dels)} files are on the drive but no longer on this Mac:")
        for rel, d in dels[:40]:
            log(f"  {rel}{d}")
        if len(dels) > 40:
            log(f"  ... and {len(dels) - 40} more")
        if not yes:
            allow = input("Delete them from the drive? [y/N] ").strip().lower() in ("y", "yes")
    for label, rel, ex in CODE_DIRS:
        if (VAULT / rel).is_dir():
            rsync(VAULT / rel, drive / rel, ex, delete=allow)
    for f in code_files():
        rsync(VAULT / f, drive / f)
    n = sum(len(c) for _, _, c, _ in changes)
    log(f"  {n} files updated" + (f", {len(dels)} removed" if dels and allow else "") + ".")


# --------------------------------------------------------------------------- migrate (data, once)

def zim_base(name):
    m = re.match(r"(.+)_(\d{4}-\d{2})[a-z]?\.zim$", name)
    return (m.group(1), m.group(2)) if m else (name, "")


def newer_on_drive(zim, drive_dir):
    """True if the drive has a newer dated version of this .zim (so the Mac's copy is outdated)."""
    base, date = zim_base(zim.name)
    for other in drive_dir.glob("*.zim"):
        b, d = zim_base(other.name)
        if b == base and d > date:
            return True
    # A filtered Wikipedia counts as a newer version of the full one it was made from, and vice versa.
    return False


def migrate_plan(drive):
    """[(label, src, dst, bytes to copy)]"""
    plan = []
    for label, rel in DATA:
        src = VAULT / rel
        if not src.is_dir():
            continue
        todo = 0
        for f in src.rglob("*"):
            if f.is_file() and f.name not in (".DS_Store",) and not f.name.startswith("._"):
                d = drive / rel / f.relative_to(src)
                if not d.is_file() or d.stat().st_size != f.stat().st_size:
                    todo += f.stat().st_size
        if any(f.is_file() for f in src.rglob("*")):
            plan.append((label, src, drive / rel, todo))
    for folder in ZIM_DIRS:
        for z in sorted((VAULT / folder).glob("*.zim")):
            d = drive / folder / z.name
            if newer_on_drive(z, drive / folder):
                plan.append((f"{folder}: {z.name} (drive has newer; skipped)", None, None, 0))
            elif not d.is_file() or d.stat().st_size != z.stat().st_size:
                plan.append((f"{folder}: {z.name}", z, d, z.stat().st_size))
            else:
                plan.append((f"{folder}: {z.name}", z, d, 0))
    for rel in REPORTS:  # noqa: B007
        f, d = VAULT / rel, drive / rel
        if f.is_file():
            same = d.is_file() and d.stat().st_size == f.stat().st_size
            plan.append((rel, f, d, 0 if same else f.stat().st_size))
    return plan


def merge_contents(drive):
    """Add the Mac's known checksums to the drive's CONTENTS.txt for the .zims now on the drive."""
    for folder in ZIM_DIRS:
        cf = VAULT / folder / "CONTENTS.txt"
        if not cf.is_file() or not (drive / folder).is_dir():
            continue
        sums = {}
        for line in cf.read_text(encoding="utf-8").splitlines():
            m = re.match(r"([0-9a-f]{64})  (\S+)", line)
            if m and (drive / folder / m.group(2)).is_file():
                sums[m.group(2)] = m.group(1)
        download_zims.write_contents(drive / folder, sums)


def step_migrate(drive):
    log("== migrate: data already on this Mac → drive (nothing is deleted) ==")
    plan = migrate_plan(drive)
    need = sum(p[3] for p in plan)
    free = shutil.disk_usage(drive).free
    log(f"  to copy: {gb(need)}; free on drive: {gb(free)}")
    if need > free:
        sys.exit("Not enough space on the drive.")
    for label, src, dst, todo in plan:
        if src is None or todo == 0:
            continue
        log(f"  {label}  ({gb(todo)})")
        rsync(src, dst, progress=todo > 1e9)
    merge_contents(drive)
    log("  done. The Mac copies can now be deleted when you're ready (see 'Space on this Mac' in plan).")


# --------------------------------------------------------------------------- fetch (downloads to drive)

def run(cmd, env=None):
    log("  $ " + " ".join(str(c) for c in cmd))
    rc = subprocess.call([str(c) for c in cmd], cwd=VAULT, env=env)
    if rc:
        log(f"  (exited with {rc}; run the same command again to resume)")
    return rc == 0


def step_fetch(drive, args):
    ok = True
    if not args.skip_apps:
        log("== fetch: apps ==")
        ok &= run(["bash", VAULT / "tools" / "download-apps.sh"])
    if not args.skip_kiwix:
        log(f"== fetch: Kiwix libraries ({args.preset} preset, full Wikipedia left out) ==")
        ok &= run([sys.executable, VAULT / "wikipedia/scripts/download_zims.py",
                   "--preset", args.preset, "--skip", "wikipedia_en_all"])
    if not args.skip_ham:
        log("== fetch: ham radio (manuals, CHIRP files, CHIRP app) ==")
        ok &= run([sys.executable, VAULT / "ham/scripts/update_ham.py"])
    if not args.skip_gdrive:
        log("== fetch: Google Drive backup (encrypted) ==")
        if gdrive_ready():
            ok &= run([sys.executable, VAULT / "gdrive/scripts/sync_gdrive.py"])
        else:
            log("  not set up yet: python3 gdrive/scripts/sync_gdrive.py setup (see gdrive/README.md)")
    if not args.skip_maps:
        tiles = drive / "maps/data/tiles/us.pmtiles"
        log("== fetch: US map tiles ==")
        if tiles.is_file():
            log(f"  {tiles.name} is already on the drive ({gb(tiles.stat().st_size)}). "
                "To refresh it: bash maps/scripts/extract-us-pmtiles.sh")
        elif not shutil.which("pmtiles"):
            log("  needs the pmtiles tool: brew install pmtiles"); ok = False
        else:
            ok &= run(["bash", VAULT / "maps/scripts/extract-us-pmtiles.sh"])
    return ok


def gdrive_ready():
    """rclone connected to Google Drive, and at least one folder listed in folders.txt."""
    if not shutil.which("rclone"):
        return False
    remotes = subprocess.run(["rclone", "listremotes"], capture_output=True, text=True).stdout.split()
    folders = VAULT / "gdrive/scripts/folders.txt"
    listed = folders.is_file() and any(l.split("#", 1)[0].strip()
                                       for l in folders.read_text(encoding="utf-8").splitlines())
    return "prepper-gdrive:" in remotes and listed


# --------------------------------------------------------------------------- verify

def sha256(path, label):
    h = hashlib.sha256()
    size, done, t0 = path.stat().st_size, 0, time.time()
    with open(path, "rb") as f:
        while chunk := f.read(16 << 20):
            h.update(chunk)
            done += len(chunk)
            if size > 5e9 and done % (2 << 30) < (16 << 20):
                rate = done / max(time.time() - t0, 0.1)
                print(f"\r    {label}: {done / size:.0%}, ~{(size - done) / rate / 60:.0f} min left ", end="", flush=True)
    if size > 5e9:
        print("\r" + " " * 70 + "\r", end="")
    return h.hexdigest()


def step_verify(drive):
    log("== verify ==")
    bad = []
    for folder in ZIM_DIRS:
        cf = drive / folder / "CONTENTS.txt"
        zims = sorted((drive / folder).glob("*.zim"))
        known = {}
        if cf.is_file():
            for line in cf.read_text(encoding="utf-8").splitlines():
                m = re.match(r"([0-9a-f]{64})  (\S+)", line)
                if m:
                    known[m.group(2)] = m.group(1)
        for z in zims:
            if z.name not in known:
                log(f"  ?  {folder}/{z.name}: no checksum recorded"); continue
            ok = sha256(z, z.name) == known[z.name]
            log(f"  {'OK' if ok else 'BAD'}  {folder}/{z.name}")
            bad += [] if ok else [z]
    ss = drive / "tools/downloads/SHA256SUMS"
    if ss.is_file():
        n = fails = 0
        for line in ss.read_text().splitlines():
            m = re.match(r"([0-9a-f]{64})  (.+)", line)
            if m and (ss.parent / m.group(2)).is_file():
                n += 1
                if sha256(ss.parent / m.group(2), m.group(2)) != m.group(1):
                    fails += 1; bad.append(ss.parent / m.group(2))
        log(f"  {'OK' if not fails else 'BAD'}  tools/downloads: {n} files, {fails} bad")
    idx = drive / READABLE / "index.csv"
    if idx.is_file():
        n = fails = 0
        with open(idx, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                for col, sha in (("pdf_path", "sha256_pdf"), ("md_path", "sha256_md"), ("epub_path", "sha256_epub")):
                    p = row.get(col) or ""
                    if ".zip/" not in p:
                        continue
                    zp, member = p.split(".zip/", 1)
                    fp = drive / READABLE / zp / member
                    if fp.is_file():
                        n += 1
                        if row.get(sha) and sha256(fp, fp.name) != row[sha]:
                            fails += 1; bad.append(fp)
        log(f"  {'OK' if not fails else 'BAD'}  T.Rex manuals: {n} files, {fails} bad")
    tiles = drive / "maps/data/tiles/us.pmtiles"
    if tiles.is_file() and shutil.which("pmtiles"):
        ok = subprocess.run(["pmtiles", "verify", str(tiles)], capture_output=True).returncode == 0
        log(f"  {'OK' if ok else 'BAD'}  maps/data/tiles/us.pmtiles")
        bad += [] if ok else [tiles]
    if bad:
        log(f"\n{len(bad)} damaged file(s):")
        for b in bad:
            log(f"  {b}")
        log("Re-copy them (migrate) or re-download them (fetch) after deleting them.")
    else:
        log("  everything checked out.")
    return not bad


# --------------------------------------------------------------------------- plan

def step_plan(drive, args):
    free = shutil.disk_usage(drive).free
    total = shutil.disk_usage(drive).total
    log(f"Drive: {drive}  ({gb(free)} free of {gb(total)})\n")

    log("copy (scripts, docs, viewer):")
    for label, rel, changed, dels in code_changes(drive):
        log(f"  {label:20} {len(changed):5} to update, {len(dels):3} to remove")

    log("\nmigrate (data on this Mac, one time):")
    plan = migrate_plan(drive)
    for label, src, dst, todo in plan:
        state = "on drive" if src is not None and todo == 0 else ("" if src is None else f"{gb(todo)} to copy")
        log(f"  {label:58} {state}")
    need = sum(p[3] for p in plan)
    log(f"  total to copy: {gb(need)}")

    log("\nfetch (downloads straight to the drive):")
    tiles = drive / "maps/data/tiles/us.pmtiles"
    log(f"  map tiles: {'on drive' if tiles.is_file() else 'missing (~20 GB)'}")
    apps = drive / "tools/apps"
    log(f"  apps: {'on drive' if apps.is_dir() and any(apps.rglob('*')) else 'missing (~2 GB)'}")
    last = drive / "gdrive/LAST-SYNC.txt"
    log("  Google Drive backup: " + (last.read_text(encoding="utf-8").splitlines()[0] if last.is_file()
                                    else ("ready, not run yet" if gdrive_ready() else "not set up (gdrive/README.md)")))
    r = subprocess.run([sys.executable, VAULT / "wikipedia/scripts/download_zims.py", "--dry-run",
                        "--preset", args.preset, "--skip", "wikipedia_en_all"],
                       capture_output=True, text=True, cwd=VAULT)
    last = [l for l in r.stdout.splitlines() if l.startswith("Total")]
    log(f"  Kiwix ({args.preset}): {last[0] if last else 'could not check (offline?)'}")

    local = [(rel, size_of(VAULT / rel)) for rel in ("wikipedia", "kiwix", READABLE, "tools/apps",
                                                      "tools/downloads", "maps/data")]
    log("\nSpace on this Mac that the drive makes redundant once migrated and verified:")
    for rel, n in local:
        if n > 50e6:
            log(f"  {gb(n):>9}  {rel}")
    log("\nNothing was changed. Run: copy | migrate | fetch | verify | setup")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", nargs="?", default="plan",
                    choices=["plan", "copy", "migrate", "fetch", "verify", "setup"])
    ap.add_argument("--yes", action="store_true", help="copy: don't ask before removing files")
    ap.add_argument("--preset", default="family", choices=list(download_zims.PRESETS))
    ap.add_argument("--skip-maps", action="store_true")
    ap.add_argument("--skip-kiwix", action="store_true")
    ap.add_argument("--skip-apps", action="store_true")
    ap.add_argument("--skip-gdrive", action="store_true")
    ap.add_argument("--skip-ham", action="store_true")
    args = ap.parse_args()
    drive = need_drive()

    if args.step == "plan":
        return step_plan(drive, args)
    if args.step in ("copy", "setup"):
        step_copy(drive, args.yes)
    if args.step in ("migrate", "setup"):
        step_migrate(drive)
    ok = True
    if args.step in ("fetch", "setup"):
        ok = step_fetch(drive, args)
    tidy(drive)
    if args.step in ("verify", "setup"):
        ok = step_verify(drive) and ok
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
