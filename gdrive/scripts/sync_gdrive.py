#!/usr/bin/env python3
"""Back up important Google Drive folders to the prepper drive, encrypted.

The folders to back up are listed in folders.txt next to this script. Google Docs, Sheets,
Slides and Drawings are saved as PDF. Everything is stored encrypted (rclone crypt: names and
contents) in gdrive/encrypted/ on the drive named in drive.conf. The password is kept in this
Mac's Keychain. To read the backup on any computer, run gdrive/open-documents on the drive.

Usage (from the prepper-vault folder):
  python3 gdrive/scripts/sync_gdrive.py setup        # one time: sign in to Google, choose the password
  python3 gdrive/scripts/sync_gdrive.py list         # show your Google Drive folders (to fill in folders.txt)
  python3 gdrive/scripts/sync_gdrive.py list "Family/Medical"
  python3 gdrive/scripts/sync_gdrive.py --dry-run    # what would change
  python3 gdrive/scripts/sync_gdrive.py              # back up now

The backup mirrors Google Drive: when a file is changed or deleted there, the old copy isn't
lost but moved to .old/<date>/ inside the encrypted backup. Delete old .old folders by hand
(from the open-documents browser view, they're under .old/) when you no longer need them.

Needs rclone (brew install rclone, or the copy in tools/apps on the drive).
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VAULT = HERE.parent.parent
sys.path.insert(0, str(VAULT / "tools"))
import prepper_drive  # noqa: E402

FOLDERS = HERE / "folders.txt"
REMOTE = "prepper-gdrive"                       # the Google Drive remote in rclone's config
KEYCHAIN_SERVICE, KEYCHAIN_ACCOUNT = "prepper-vault", "gdrive-backup"


def log(msg=""):
    print(msg, flush=True)


def rclone_bin(root):
    found = shutil.which("rclone")
    if found:
        return found
    plat = {("Darwin", "arm64"): "mac-arm64", ("Darwin", "x86_64"): "mac-intel",
            ("Linux", "x86_64"): "linux-x64", ("Linux", "aarch64"): "linux-arm64"}.get(
        (platform.system(), platform.machine()))
    for base in (root, VAULT):
        p = base / "tools" / "apps" / (plat or "") / "rclone"
        if plat and p.is_file():
            return str(p)
    sys.exit("rclone not found. Install it with:  brew install rclone")


def read_folders():
    if not FOLDERS.is_file():
        sys.exit(f"{FOLDERS} is missing.")
    out = []
    for raw in FOLDERS.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip().strip("/")
        if line:
            if line.startswith(".old"):
                sys.exit(f"folders.txt: '{line}' clashes with the .old folder used for old copies.")
            out.append(line)
    return out


def remote_ok(rc):
    r = subprocess.run([rc, "listremotes"], capture_output=True, text=True)
    return f"{REMOTE}:" in r.stdout.split()


# --------------------------------------------------------------------------- password (Keychain)

def keychain_password():
    r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE,
                        "-a", KEYCHAIN_ACCOUNT, "-w"], capture_output=True, text=True)
    return r.stdout.rstrip("\n") if r.returncode == 0 else None


def crypt_env(rc, dest):
    """Environment that makes ':crypt:' the encrypted folder on the drive."""
    pw = keychain_password()
    if pw is None:
        sys.exit("No backup password in the Keychain yet. Run:  python3 gdrive/scripts/sync_gdrive.py setup")
    obscured = subprocess.run([rc, "obscure", "-"], input=pw, capture_output=True, text=True,
                              check=True).stdout.strip()
    env = dict(os.environ)
    env.update({"RCLONE_CRYPT_REMOTE": str(dest), "RCLONE_CRYPT_PASSWORD": obscured,
                "RCLONE_CRYPT_FILENAME_ENCRYPTION": "standard",
                "RCLONE_CRYPT_DIRECTORY_NAME_ENCRYPTION": "true"})
    return env


def password_matches(rc, dest, env):
    """With the wrong password, nothing in an existing backup decrypts."""
    if not dest.is_dir() or not any(p for p in dest.iterdir() if not p.name.startswith(".")):
        return True
    r = subprocess.run([rc, "lsf", ":crypt:", "--max-depth", "1"], env=env, capture_output=True, text=True)
    return bool(r.stdout.strip())


# --------------------------------------------------------------------------- steps

def step_setup(rc, dest):
    if remote_ok(rc):
        log(f"Google Drive is already connected (rclone remote '{REMOTE}').")
    else:
        log("Connecting to Google Drive (read-only access). A browser window will open: sign in and allow.")
        if subprocess.call([rc, "config", "create", REMOTE, "drive", "scope=drive.readonly"]):
            sys.exit("Sign-in didn't finish. Run setup again.")
    if keychain_password() is None:
        log("\nChoose the password for the encrypted backup. You'll need it to read the documents on")
        log("any other computer. If it's lost, the backup can't be opened, so keep it in your")
        log("password manager too. (Saved in this Mac's Keychain as 'prepper-vault' / 'gdrive-backup'.)")
        # -w as the last argument makes `security` prompt for the password (typed twice), so it
        # never appears on a command line.
        if subprocess.call(["security", "add-generic-password", "-s", KEYCHAIN_SERVICE,
                            "-a", KEYCHAIN_ACCOUNT, "-U", "-w"]):
            sys.exit("Password not saved.")
    else:
        log("The backup password is already in the Keychain.")
    env = crypt_env(rc, dest)
    if not password_matches(rc, dest, env):
        sys.exit(f"The Keychain password doesn't open the existing backup in {dest}.\n"
                 "Fix it in Keychain Access (item 'prepper-vault') and run setup again.")
    log("\nReady. Next: list your folders, add them to gdrive/scripts/folders.txt, then sync:")
    log("  python3 gdrive/scripts/sync_gdrive.py list")
    log("  python3 gdrive/scripts/sync_gdrive.py")


def step_list(rc, path):
    if not remote_ok(rc):
        sys.exit("Not connected to Google Drive yet. Run:  python3 gdrive/scripts/sync_gdrive.py setup")
    log(f"Folders in Google Drive/{path or ''}  (size of each with: rclone size \"{REMOTE}:<folder>\")")
    subprocess.call([rc, "lsf", f"{REMOTE}:{path or ''}", "--dirs-only"])


def step_sync(rc, dest, dry_run):
    if not remote_ok(rc):
        sys.exit("Not connected to Google Drive yet. Run:  python3 gdrive/scripts/sync_gdrive.py setup")
    folders = read_folders()
    if not folders:
        sys.exit(f"No folders listed in {FOLDERS}. Add some (see 'list').")
    dest.mkdir(parents=True, exist_ok=True)
    env = crypt_env(rc, dest)
    if not password_matches(rc, dest, env):
        sys.exit("The Keychain password doesn't open the existing backup. Nothing was changed.")
    stamp = time.strftime("%Y-%m-%d_%H%M")
    log(f"Backing up {len(folders)} Google Drive folder(s) to {dest} (encrypted)"
        + (" [dry run]" if dry_run else ""))
    failed = []
    for folder in folders:
        log(f"\n== {folder}")
        cmd = [rc, "sync", f"{REMOTE}:{folder}", f":crypt:{folder}",
               "--backup-dir", f":crypt:.old/{stamp}/{folder}",
               "--drive-export-formats", "pdf",         # Docs/Sheets/Slides/Drawings → PDF
               "--drive-acknowledge-abuse",            # don't skip files Google flags as risky
               "--transfers", "4", "--checkers", "8",
               "--stats", "30s", "--stats-one-line", "-v"]
        if dry_run:
            cmd.append("--dry-run")
        if subprocess.call(cmd, env=env):
            failed.append(folder)
    if not dry_run:
        (dest.parent / "LAST-SYNC.txt").write_text(
            f"Last backup from Google Drive: {time.strftime('%Y-%m-%d %H:%M')}\n"
            f"Folders: {len(folders)}" + (f", {len(failed)} with errors" if failed else ", all OK") + "\n"
            "Open the documents with open-documents (Mac/Linux) or open-documents.bat (Windows).\n",
            encoding="utf-8")
    if failed:
        log(f"\nErrors in: {', '.join(failed)} (see messages above). Re-run to retry.")
        log("Common causes: a folder name in folders.txt doesn't match Google Drive exactly, or a file\n"
            "name is too long once encrypted (keep names under ~140 characters).")
        sys.exit(1)
    log("\nDone.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", nargs="?", default="sync", choices=["sync", "setup", "list"])
    ap.add_argument("path", nargs="?", help="list: folder to look inside")
    ap.add_argument("--dry-run", action="store_true", help="sync: show what would change, change nothing")
    args = ap.parse_args()
    if platform.system() != "Darwin":
        sys.exit("This script keeps its password in the macOS Keychain, so it runs on the Mac.")
    root = prepper_drive.root()
    rc = rclone_bin(root)
    dest = root / "gdrive" / "encrypted"
    if args.step == "setup":
        step_setup(rc, dest)
    elif args.step == "list":
        step_list(rc, args.path)
    else:
        step_sync(rc, dest, args.dry_run)


if __name__ == "__main__":
    main()
