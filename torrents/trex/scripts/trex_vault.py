#!/usr/bin/env python3
"""T.Rex Arms Field Manual Vault: download, verify, and extract into readable folders.

Prepares the vault for copying to the offline drive:

  1. download  Get or complete the archive from the torrent (aria2c). Skipped when every
               file is already present at the right size.
  2. verify    Check every zip against the vault's SHA256SUMS. Damaged zips are repaired
               with their .par2 recovery files.
  3. extract   Unpack the zips into a plain "Readable" folder tree, so any device (iPhone
               Files app, any computer) can open the manuals with no unzip step. Every
               extracted file is checked against the SHA-256 in index.csv.

Usage (from the prepper-vault folder):
  python3 torrents/trex/scripts/trex_vault.py                 # all three steps, PDF + Markdown
  python3 torrents/trex/scripts/trex_vault.py extract --formats pdf,md,epub
  python3 torrents/trex/scripts/trex_vault.py extract --no-curate     # ignore curation.txt, extract all
  python3 torrents/trex/scripts/trex_vault.py verify --only "Doctrine"
  python3 torrents/trex/scripts/trex_vault.py download --recheck   # re-hash everything via torrent
  python3 torrents/trex/scripts/trex_vault.py extract --out ~/Desktop/manuals   # somewhere else

The archive (zips) stays in torrents/trex/ next to this script. The Readable folder goes to the
prepper drive named in drive.conf (it stops if the drive isn't plugged in; PREPPER_DRIVE=local
puts it next to the archive instead).

Re-runnable: finished work is skipped. Needs Python 3.8+ (stdlib only). The download step
needs aria2 (`brew install aria2`). Repair needs par2 (tools/apps/<platform>/par2 or PATH).
"""
import argparse
import csv
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREPPER = HERE.parent.parent.parent                # prepper-vault/
MANUALS = HERE.parent                              # prepper-vault/torrents/trex/
VAULT_NAME = "T.Rex Arms Field Manual Vault"
TORRENT = MANUALS / "FieldManualVault_2026-11.torrent"

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import prepper_drive  # noqa: E402  (where the Readable folder goes: the drive in drive.conf)


def readable_default():
    return prepper_drive.root() / "torrents" / "trex" / f"{VAULT_NAME} - Readable"
MAGNET = (
    "magnet:?xt=urn:btih:89249ed754c03e24ed35eedf82c1204a4b90a7c5"
    "&dn=T.Rex%20Arms%20Field%20Manual%20Vault"
    "&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337%2Fannounce"
    "&tr=udp%3A%2F%2Fopen.demonii.com%3A1337%2Fannounce"
    "&tr=udp%3A%2F%2Fopen.stealth.si%3A80%2Fannounce"
    "&tr=udp%3A%2F%2Ftracker.torrent.eu.org%3A451%2Fannounce"
    "&tr=udp%3A%2F%2Fexodus.desync.com%3A6969%2Fannounce"
    "&tr=udp%3A%2F%2Fexplodie.org%3A6969%2Fannounce"
)
FORMATS = {"pdf": "PDF", "md": "MD", "epub": "EPUB"}
CHUNK = 4 * 1024 * 1024
EXTRAS = ["README.md", "index.csv", "SHA256SUMS", "citation-map"]


def gb(n):
    return f"{n / 1e9:.1f} GB"


def log(msg=""):
    print(msg, flush=True)


# --------------------------------------------------------------------------- torrent

def bdecode(data):
    """Minimal bencode decoder. Returns (value, end) and records dict-value spans."""
    def dec(i):
        c = data[i:i + 1]
        if c == b"i":
            j = data.index(b"e", i)
            return int(data[i + 1:j]), j + 1
        if c == b"l":
            i += 1
            out = []
            while data[i:i + 1] != b"e":
                v, i = dec(i)
                out.append(v)
            return out, i + 1
        if c == b"d":
            i += 1
            out = {}
            while data[i:i + 1] != b"e":
                k, i = dec(i)
                v, i = dec(i)
                out[k] = v
            return out, i + 1
        j = data.index(b":", i)
        n = int(data[i:j])
        return data[j + 1:j + 1 + n], j + 1 + n
    return dec(0)[0]


def torrent_files(torrent):
    """[(relative path inside the vault, length, is_padding)] from the .torrent."""
    meta = bdecode(torrent.read_bytes())
    info = meta[b"info"]
    out = []
    for f in info[b"files"]:
        parts = [p.decode("utf-8") for p in f[b"path"]]
        pad = b"p" in f.get(b"attr", b"") or parts[0] == ".pad"
        out.append((Path(*parts), f[b"length"], pad))
    return out


def find_par2():
    for name in ("par2",):
        p = shutil.which(name)
        if p:
            return p
    sysname, mach = platform.system(), platform.machine().lower()
    plat = {
        ("Darwin", "arm64"): "mac-arm64", ("Darwin", "x86_64"): "mac-intel",
        ("Linux", "x86_64"): "linux-x64", ("Linux", "aarch64"): "linux-arm64",
        ("Windows", "amd64"): "windows-x64",
    }.get((sysname, mach))
    if plat:
        exe = PREPPER / "tools" / "apps" / plat / ("par2.exe" if sysname == "Windows" else "par2")
        if exe.exists():
            return str(exe)
    return None


# --------------------------------------------------------------------------- steps

def step_download(args, vault):
    files = torrent_files(args.torrent) if args.torrent.exists() else None
    if files is None:
        log(f"Torrent file not found at {args.torrent}; will use the magnet link.")
    else:
        real = [(p, n) for p, n, pad in files if not pad]
        missing = [p for p, n in real if not (vault / p).is_file() or (vault / p).stat().st_size != n]
        if not missing and not args.recheck:
            log(f"download: all {len(real)} files present with correct sizes ({gb(sum(n for _, n in real))}). Skipping.")
            return
        if missing:
            log(f"download: {len(missing)} of {len(real)} files missing or incomplete.")

    aria2 = shutil.which("aria2c")
    if not aria2:
        sys.exit("download: aria2c not found. Install it with:  brew install aria2   (Linux: apt install aria2)")

    if files is not None:
        # This is a hybrid v1/v2 torrent. aria2 only speaks v1 and treats the alignment padding
        # entries (.pad/N, all zeros) as real files. Create them as zero-filled files up front so
        # the piece checks on data that's already here pass; they are deleted afterwards.
        for p, n, pad in files:
            if pad:
                fp = vault / p
                fp.parent.mkdir(parents=True, exist_ok=True)
                if not fp.exists() or fp.stat().st_size != n:
                    with open(fp, "wb") as fh:
                        fh.truncate(n)

    cmd = [
        aria2, f"--dir={vault.parent}", "--check-integrity=true", "--continue=true",
        "--file-allocation=none", "--seed-time=0", "--bt-max-peers=80",
        "--summary-interval=60", "--console-log-level=warn",
        str(args.torrent) if files is not None else MAGNET,
    ]
    log("download: running aria2c (checks existing data first, then fetches what's missing)...")
    rc = subprocess.call(cmd)
    pad_dir = vault / ".pad"
    if rc != 0:
        sys.exit(f"download: aria2c exited with code {rc}. Re-run to resume.")
    if pad_dir.exists():
        shutil.rmtree(pad_dir)
    log("download: complete.")


def read_sums(vault):
    sums = {}
    for line in (vault / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        h, name = line.split(" ", 1)
        sums[name.lstrip(" *")] = h.lower()
    return sums


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def selected(name, args):
    fmt = name.split("/", 1)[0]
    if args.current == "verify" and not args.formats_given:
        ok_fmt = True                       # verify checks all formats unless asked otherwise
    else:
        ok_fmt = fmt in args.fmt_dirs
    return ok_fmt and (not args.only or args.only.lower() in name.lower())


def step_verify(args, vault):
    sums = {k: v for k, v in read_sums(vault).items() if selected(k, args)}
    total = sum((vault / k).stat().st_size for k in sums if (vault / k).exists())
    log(f"verify: checking {len(sums)} zips ({gb(total)}) against SHA256SUMS...")
    bad, done, t0 = [], 0, time.time()
    for i, (name, want) in enumerate(sorted(sums.items()), 1):
        p = vault / name
        if not p.exists():
            log(f"  MISSING  {name}")
            bad.append(name)
            continue
        got = sha256_file(p)
        done += p.stat().st_size
        if got != want:
            log(f"  BAD      {name}")
            bad.append(name)
        if i % 10 == 0 or i == len(sums):
            rate = done / max(time.time() - t0, 0.001)
            log(f"  [{i}/{len(sums)}] {gb(done)} checked, {rate / 1e6:.0f} MB/s")

    if not bad:
        log("verify: all zips OK.")
        return

    par2 = find_par2()
    still_bad = []
    for name in bad:
        p2 = vault / (name + ".par2")
        if par2 and p2.exists() and (vault / name).exists():
            log(f"verify: repairing {name} with par2...")
            subprocess.call([par2, "repair", "-q", str(p2)])
            if sha256_file(vault / name) == sums[name]:
                log(f"  repaired {name}")
                for n in range(1, 10):       # par2 keeps the damaged original as NAME.1
                    (vault / f"{name}.{n}").unlink(missing_ok=True)
                continue
        still_bad.append(name)

    if still_bad:
        log("verify: these zips could not be repaired:")
        for n in still_bad:
            log(f"  {n}")
        hint = "" if par2 else " (par2 not found: run tools/download-apps.sh or brew install par2)"
        sys.exit(f"Fix with:  python3 {Path(__file__).name} download --recheck{hint}")
    log("verify: all zips OK after repair.")


def load_index(vault):
    """{'PDF/Family/Group.zip/member': sha256} for every format."""
    idx = {}
    with open(vault / "index.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for key, col in (("pdf", "sha256_pdf"), ("epub", "sha256_epub"), ("md", "sha256_md")):
                if row.get(f"{key}_path"):
                    idx[row[f"{key}_path"]] = row[col].lower()
    return idx


def step_extract(args, vault):
    out = args.out
    index = load_index(vault)
    skip = set()
    if args.curate:
        sys.path.insert(0, str(HERE))
        import curate
        skip = curate.dropped_paths(vault, args.curate)
        log(f"extract: using {args.curate.name}: {len(skip)} files left out (--no-curate extracts everything)")
    zips = sorted(
        p for d in args.fmt_dirs for p in (vault / d).glob("*/*.zip")
        if selected(p.relative_to(vault).as_posix(), args)
    )
    if not zips:
        sys.exit("extract: no zips matched.")

    # Plan: what needs writing, and is there room?
    plan, need = [], 0
    for z in zips:
        rel = z.relative_to(vault)                        # PDF/Family/Group.zip
        dest_dir = out / rel.parent / rel.stem            # out/PDF/Family/Group/
        with zipfile.ZipFile(z) as zf:
            members = [m for m in zf.infolist()
                       if not m.is_dir() and f"{rel.as_posix()}/{m.filename}" not in skip]
        todo = [m for m in members
                if not (dest_dir / m.filename).is_file()
                or (dest_dir / m.filename).stat().st_size != m.file_size]
        need += sum(m.file_size for m in todo)
        plan.append((z, rel, dest_dir, members, {m.filename for m in todo}))

    out.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(out).free
    log(f"extract: {len(zips)} zips -> {out}")
    log(f"extract: {gb(need)} to write, {gb(free)} free")
    if need + 1e9 > free:
        sys.exit("extract: not enough free space. Use --out on a bigger drive or fewer --formats.")

    written = skipped = errors = unindexed = 0
    t0 = time.time()
    for i, (z, rel, dest_dir, members, todo) in enumerate(plan, 1):
        if not members:
            continue
        dest_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z) as zf:
            for m in members:
                key = f"{rel.as_posix()}/{m.filename}"
                want = index.get(key)
                if want is None:
                    unindexed += 1
                dest = dest_dir / m.filename
                if m.filename not in todo and not args.verify_existing:
                    skipped += 1
                    continue
                if m.filename not in todo and args.verify_existing:
                    if want and sha256_file(dest) != want:
                        log(f"  BAD existing file, re-extracting: {key}")
                    else:
                        skipped += 1
                        continue
                tmp = dest.with_name(dest.name + ".partial")
                h = hashlib.sha256()
                try:
                    with zf.open(m) as src, open(tmp, "wb") as dst:   # zipfile also checks CRC-32
                        while chunk := src.read(CHUNK):
                            h.update(chunk)
                            dst.write(chunk)
                except (zipfile.BadZipFile, OSError) as e:
                    log(f"  ERROR {key}: {e}")
                    tmp.unlink(missing_ok=True)
                    errors += 1
                    continue
                if want and h.hexdigest() != want:
                    log(f"  HASH MISMATCH {key}")
                    tmp.unlink()
                    errors += 1
                    continue
                os.replace(tmp, dest)
                ts = time.mktime(m.date_time + (0, 0, -1))
                os.utime(dest, (ts, ts))
                written += 1
        log(f"  [{i}/{len(plan)}] {rel.parent / rel.stem}  ({len(members)} files)")

    for name in EXTRAS:
        src = vault / name
        if src.is_dir():
            shutil.copytree(src, out / name, dirs_exist_ok=True)
        elif src.is_file():
            shutil.copy2(src, out / name)

    present = {d: sum(1 for p in (out / d).rglob("*") if p.is_file() and not p.name.endswith(".partial"))
               for d in FORMATS.values() if (out / d).is_dir()}
    (out / "EXTRACTED.txt").write_text(
        f"Extracted from: {VAULT_NAME} (torrent infohash 89249ed754c03e24ed35eedf82c1204a4b90a7c5)\n"
        f"Last updated: {time.strftime('%Y-%m-%d %H:%M')}\n"
        f"Contents: {', '.join(f'{d} {n} files' for d, n in present.items())}\n"
        "Every file was checked against the sha256 columns in index.csv when it was extracted.\n"
        "Layout: <FORMAT>/<Family>/<Group>/<DESIGNATION (YYYY-MM) Title>.<ext>\n",
        encoding="utf-8",
    )

    mins = (time.time() - t0) / 60
    log(f"extract: wrote {written}, skipped {skipped} already present, {errors} errors, {mins:.1f} min")
    if unindexed:
        log(f"extract: note: {unindexed} files were not listed in index.csv (extracted, not hash-checked)")
    if errors:
        sys.exit("extract: some files failed. Run 'verify' (repairs zips), then extract again.")


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", nargs="?", default="all", choices=["all", "download", "verify", "extract"])
    ap.add_argument("--vault", type=Path, default=MANUALS / VAULT_NAME,
                    help="the downloaded archive folder (default: torrents/trex/T.Rex Arms Field Manual Vault)")
    ap.add_argument("--out", type=Path,
                    help="where to put extracted files (default: torrents/trex/T.Rex Arms Field Manual Vault - Readable "
                         "on the drive in drive.conf)")
    ap.add_argument("--formats", default=None, help="comma list of pdf,md,epub (default: pdf,md)")
    ap.add_argument("--only", help="only zips whose path contains this text, e.g. 'Doctrine' or 'Aviation'")
    ap.add_argument("--torrent", type=Path, default=TORRENT)
    ap.add_argument("--recheck", action="store_true", help="download: re-hash all data via the torrent and fix bad pieces")
    ap.add_argument("--verify-existing", action="store_true", help="extract: re-hash files already extracted")
    ap.add_argument("--curate", type=Path, default=HERE / "curation.txt",
                    help="extract: only extract manuals these rules keep (default: scripts/curation.txt, if present)")
    ap.add_argument("--no-curate", action="store_true", help="extract: extract every manual")
    args = ap.parse_args()
    if args.no_curate or not args.curate.exists():
        args.curate = None

    args.formats_given = args.formats is not None
    fmts = (args.formats or "pdf,md").lower().split(",")
    bad = [f for f in fmts if f not in FORMATS]
    if bad:
        ap.error(f"unknown format(s): {', '.join(bad)}")
    args.fmt_dirs = [FORMATS[f] for f in fmts]
    args.vault = args.vault.resolve()
    if args.out is None and args.step in ("all", "extract"):
        args.out = readable_default()
    args.out = args.out.resolve() if args.out else None

    if args.step in ("all", "download"):
        args.vault.parent.mkdir(parents=True, exist_ok=True)
        step_download(args, args.vault)
    if not (args.vault / "SHA256SUMS").exists():
        sys.exit(f"No vault found at {args.vault}. Run the download step first.")
    if args.step in ("all", "verify"):
        args.current = "verify"
        step_verify(args, args.vault)
    if args.step in ("all", "extract"):
        args.current = "extract"
        step_extract(args, args.vault)


if __name__ == "__main__":
    main()
