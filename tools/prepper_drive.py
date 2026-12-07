"""Where the big files go: the prepper drive named in drive.conf, or this folder.

Used by the download, filter and extract scripts:

    sys.path.insert(0, str(<prepper-vault>/"tools"))
    import prepper_drive
    root = prepper_drive.root()        # e.g. /Volumes/SSK Drive

Order of precedence:
  1. PREPPER_DRIVE environment variable ("local" = this prepper-vault folder)
  2. the first non-comment line of drive.conf next to tools/
  3. this prepper-vault folder (also what happens when the scripts run from the drive itself,
     because drive.conf isn't copied there)
"""
import os
import sys
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent          # the prepper-vault folder these scripts live in
CONF = VAULT / "drive.conf"


def configured():
    env = os.environ.get("PREPPER_DRIVE", "").strip()
    if env:
        return env, "PREPPER_DRIVE"
    if CONF.is_file():
        for line in CONF.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                return line, str(CONF)
    return None, None


def mounted(path):
    path = Path(path)
    if not path.is_dir():
        return False
    # A drive under /Volumes must be its own mount point; a leftover empty folder doesn't count.
    if path.parent == Path("/Volumes"):
        return os.path.ismount(path)
    return True


def root():
    """The folder that holds the data (it has the same layout as prepper-vault)."""
    value, source = configured()
    if value is None or value.lower() == "local":
        return VAULT
    drive = Path(value).expanduser()
    if VAULT == drive or drive in VAULT.parents:
        return VAULT                                      # running from the drive itself
    if not mounted(drive):
        sys.exit(f"The prepper drive isn't available: {drive}\n"
                 f"(set in {source}). Plug it in, or for one run use this Mac's folder:\n"
                 f"  PREPPER_DRIVE=local {' '.join(sys.argv)}")
    return drive


def describe(path):
    """'on the drive' / 'on this Mac' for messages."""
    r = root()
    return "on the drive" if r != VAULT and Path(path).resolve().is_relative_to(r) else "in this folder"
