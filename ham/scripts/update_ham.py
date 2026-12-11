#!/usr/bin/env python3
"""Keep the ham radio folder on the prepper drive up to date.

Run it after programming a radio with CHIRP, or after adding a manual to sources.txt:

  python3 ham/scripts/update_ham.py                      # do everything below
  python3 ham/scripts/update_ham.py --add ~/Downloads/repeaters.csv
  python3 ham/scripts/update_ham.py --add ~/Downloads/radio.img --radio baofeng-5rm

1. Downloads the manuals and reference PDFs listed in sources.txt (skips ones already there),
   and lists the ones that need a browser.
2. Collects CHIRP files:
   - radio images (.img): every backup CHIRP makes when it reads or writes a radio
     (~/.chirp/backups), plus the files in CHIRP's recent-files list. They're filed by the radio
     model recorded inside them, in ham/radios/<radio>/chirp/.
   - channel lists (.csv): the ones in CHIRP's recent-files list, and any you --add. They go in
     ham/chirp/, with a readable <name>.md table next to each, for reading without CHIRP.
3. Puts the CHIRP app on the drive (tools/apps/, zipped), from the copy in ~/Downloads.
   The CHIRP download site blocks scripts, so download new versions in a browser:
   https://archive.chirpmyradio.com/download?stream=next  (the macOS .app.zip, and the
   Windows -win32.zip), then run this again.

Everything goes to ham/ on the drive named in drive.conf (PREPPER_DRIVE=local: this folder).
"""
import argparse
import base64
import configparser
import csv
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VAULT = HERE.parent.parent
sys.path.insert(0, str(VAULT / "tools"))
import prepper_drive  # noqa: E402

SOURCES = HERE / "sources.txt"
CHIRP_HOME = Path.home() / ".chirp"
DOWNLOADS = Path.home() / "Downloads"
IMG_MAGIC = b"chirp\xeeimg"


def log(msg=""):
    print(msg, flush=True)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "unknown-radio"


def copy_if_new(src, dst):
    """Copy unless an identical file is already there. Returns True if copied."""
    if dst.is_file() and dst.read_bytes() == src.read_bytes():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


# --------------------------------------------------------------------------- 1. documents

def step_sources(ham):
    browser = []
    for n, raw in enumerate(SOURCES.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) not in (2, 3) or (len(parts) == 3 and parts[2] != "browser"):
            sys.exit(f"{SOURCES.name}:{n}: expected DEST URL [browser], got: {raw!r}")
        dest, url = ham / parts[0], parts[1]
        if dest.is_file():
            continue
        if len(parts) == 3:
            browser.append((parts[0], url))
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        r = subprocess.run(["curl", "-fsSL", "--retry", "3", "-A", "Mozilla/5.0", "-o", str(part), url])
        if r.returncode or not part.is_file() or part.read_bytes()[:5] != b"%PDF-" and dest.suffix == ".pdf":
            part.unlink(missing_ok=True)
            log(f"  FAIL  {parts[0]}  ({url})")
            continue
        part.rename(dest)
        log(f"  got   {parts[0]}")
    for dest, url in browser:
        log(f"  TODO  {dest}: open {url} in a browser, download the PDF, save it as ham/{dest} on the drive")


# --------------------------------------------------------------------------- 2. CHIRP files

def img_radio(path):
    """Radio folder name from the metadata CHIRP stores at the end of an .img file."""
    data = path.read_bytes()
    i = data.rfind(IMG_MAGIC)
    if i >= 0:
        try:
            meta = json.loads(base64.b64decode(data[i + len(IMG_MAGIC) + 2:]))
            return slug(f"{meta.get('vendor', '')} {meta.get('model', '')}")
        except ValueError:
            pass
    return "unknown-radio"


def chirp_recent():
    cfg = CHIRP_HOME / "chirp.config"
    if not cfg.is_file():
        return []
    cp = configparser.RawConfigParser(strict=False)
    try:
        cp.read(cfg)
    except configparser.Error:
        return []
    files = []
    for section in cp.sections():
        for key, val in cp.items(section):
            if re.fullmatch(r"recent\d+", key) and val:
                files.append(Path(val).expanduser())
    return [f for f in files if f.is_file()]


def write_channel_table(csv_path):
    """A readable Markdown table of a CHIRP .csv, for phones and computers without CHIRP."""
    raw = csv_path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")                  # older Windows exports
    rows = list(csv.DictReader(text.splitlines()))
    if not rows or "Frequency" not in rows[0]:
        return
    out = [f"# {csv_path.stem}", "",
           f"CHIRP channel list `{csv_path.name}`, {len(rows)} channels. Updated {time.strftime('%Y-%m-%d')}.",
           "Offset: `+`/`-` = repeater shift, `split` = the TX frequency shown. Tone = CTCSS needed to open the repeater.", "",
           "| Ch | Name | RX MHz | TX | Tone | Mode | Notes |", "|---:|---|---:|---|---|---|---|"]
    for r in rows:
        dup, off = r.get("Duplex", ""), r.get("Offset", "")
        tx = {"+": f"+{float(off or 0):g}", "-": f"-{float(off or 0):g}", "split": f"{float(off or 0):.4f}",
              "off": "RX only"}.get(dup, "simplex")
        tone = r.get("Tone", "")
        tone = {"Tone": f"{r.get('rToneFreq')}", "TSQL": f"{r.get('cToneFreq')} (both)",
                "DTCS": f"D{r.get('DtcsCode')}"}.get(tone, tone)
        note = (r.get("Comment") or "").replace("|", "/")
        out.append(f"| {r.get('Location')} | {r.get('Name')} | {float(r['Frequency']):.4f} | {tx} | {tone} | "
                   f"{r.get('Mode')} | {note} |")
    csv_path.with_suffix(".md").write_text("\n".join(out) + "\n", encoding="utf-8")


def step_chirp(ham, extra, radio):
    imgs, csvs = [], []
    if (CHIRP_HOME / "backups").is_dir():
        imgs += [f for f in sorted((CHIRP_HOME / "backups").glob("*.img")) if not f.name.startswith("._")]
    for f in chirp_recent() + [Path(p).expanduser() for p in extra]:
        if not f.is_file():
            log(f"  not found: {f}")
        elif f.suffix.lower() == ".img":
            imgs.append(f)
        elif f.suffix.lower() == ".csv":
            csvs.append(f)
    new = 0
    for f in imgs:
        dest = ham / "radios" / (radio or img_radio(f)) / "chirp" / f.name
        if copy_if_new(f, dest):
            new += 1
            log(f"  saved {dest.relative_to(ham)}")
    for f in csvs:
        dest = ham / "chirp" / f.name
        if copy_if_new(f, dest):
            new += 1
            log(f"  saved {dest.relative_to(ham)}")
    for c in sorted((ham / "chirp").glob("*.csv")) if (ham / "chirp").is_dir() else []:
        if not c.name.startswith("._"):              # skip macOS sidecar files on exFAT
            write_channel_table(c)
    if not new:
        log("  no new CHIRP files")


# --------------------------------------------------------------------------- 3. CHIRP app

def step_app(root):
    apps, dl = root / "tools" / "apps", root / "tools" / "downloads"
    found = False
    # macOS: an unpacked CHIRP.app, or the .app.zip as downloaded
    for zipped in sorted(DOWNLOADS.glob("chirp-next-*.app.zip")):
        found = True
        for p in ("mac-arm64", "mac-intel"):
            if copy_if_new(zipped, apps / p / zipped.name):
                log(f"  saved tools/apps/{p}/{zipped.name}")
        copy_if_new(zipped, dl / zipped.name)
    app = DOWNLOADS / "CHIRP.app"
    if app.is_dir():
        found = True
        stamp = time.strftime("%Y%m%d", time.localtime((app / "Contents" / "MacOS").stat().st_mtime))
        name = f"CHIRP-next-{stamp}-mac.app.zip"
        if not (dl / name).is_file():
            dl.mkdir(parents=True, exist_ok=True)
            tmp = dl / (name + ".part")
            # ditto keeps the app's symlinks and signature intact (exFAT can't hold the .app itself)
            subprocess.check_call(["ditto", "-c", "-k", "--keepParent", str(app), str(tmp)])
            tmp.rename(dl / name)
            log(f"  saved tools/downloads/{name}")
        for p in ("mac-arm64", "mac-intel"):
            if copy_if_new(dl / name, apps / p / name):
                log(f"  saved tools/apps/{p}/{name}")
    # Windows: portable zip (preferred) or installer
    for win in sorted(DOWNLOADS.glob("chirp-next-*-win32.zip")) + sorted(DOWNLOADS.glob("chirp-next-*-installer.exe")):
        found = True
        copy_if_new(win, dl / win.name)
        if copy_if_new(win, apps / "windows-x64" / win.name):
            log(f"  saved tools/apps/windows-x64/{win.name}")
    have_win = any((apps / "windows-x64").glob("chirp-next-*")) if (apps / "windows-x64").is_dir() else False
    if not found:
        log("  no CHIRP download found in ~/Downloads")
    if not have_win:
        log("  TODO  CHIRP for Windows: download the -win32.zip from "
            "https://archive.chirpmyradio.com/download?stream=next into ~/Downloads, then run this again")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--add", action="append", default=[], help="a CHIRP .img or .csv file to include (repeatable)")
    ap.add_argument("--radio", help="with --add of an .img: radio folder name, e.g. baofeng-5rm")
    args = ap.parse_args()
    root = prepper_drive.root()
    ham = root / "ham"
    log(f"Ham radio folder: {ham}")
    log("Documents:")
    step_sources(ham)
    log("CHIRP files:")
    step_chirp(ham, args.add, args.radio)
    log("CHIRP app:")
    step_app(root)
    if shutil.which("dot_clean"):                     # remove the ._* files macOS leaves on exFAT
        subprocess.run(["dot_clean", "-m", str(ham)], capture_output=True)
        subprocess.run(["dot_clean", "-m", str(root / "tools")], capture_output=True)
    log("Done.")


if __name__ == "__main__":
    main()
