#!/usr/bin/env python3
"""Trim the T.Rex vault's Readable folder down to the manuals that are useful for a family.

The rules live in curation.txt next to this script. Edit them, then:

  python3 torrents/trex/scripts/curate.py              # report: what would be kept/dropped, and sizes
  python3 torrents/trex/scripts/curate.py apply        # delete the dropped files from the Readable folder
  python3 torrents/trex/scripts/curate.py --out "<other Readable folder>" apply

The Readable folder is the one on the prepper drive named in drive.conf (PREPPER_DRIVE=local:
the one next to this script).

The report also writes two lists into the Readable folder:
  CURATION-KEPT.txt and CURATION-DROPPED.txt   (one line per manual, grouped by folder)
plus CATALOG.md, a browsable list of the kept manuals with links.

Nothing in the original zip archive is changed. To bring dropped manuals back, change
curation.txt and run:  python3 torrents/trex/scripts/trex_vault.py extract
"""
import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
MANUALS = HERE.parent
VAULT_NAME = "T.Rex Arms Field Manual Vault"
RULES = HERE / "curation.txt"
FIELDS = {"family", "group", "title", "designation", "pub_type", "branch", "status",
          "collection", "year", "text"}
FORMAT_COLS = (("PDF", "pdf_path"), ("MD", "md_path"), ("EPUB", "epub_path"))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import prepper_drive  # noqa: E402  (where the Readable folder goes: the drive in drive.conf)


def readable_default():
    return prepper_drive.root() / "torrents" / "trex" / f"{VAULT_NAME} - Readable"


# --------------------------------------------------------------------------- rules

def load_rules(path=RULES):
    """Returns (rules, default) where rules = [(keep: bool, field, regex, line_no)]."""
    rules, default = [], True
    for n, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 2)
        if parts[0] == "default" and len(parts) == 2 and parts[1] in ("keep", "drop"):
            default = parts[1] == "keep"
            continue
        if len(parts) != 3 or parts[0] not in ("keep", "drop") or parts[1] not in FIELDS:
            sys.exit(f"{path}:{n}: can't read rule: {raw!r}\n"
                     f"  expected: keep|drop FIELD PATTERN   (FIELD: {', '.join(sorted(FIELDS))})")
        try:
            rx = re.compile(parts[2], re.IGNORECASE)
        except re.error as e:
            sys.exit(f"{path}:{n}: bad pattern {parts[2]!r}: {e}")
        rules.append((parts[0] == "keep", parts[1], rx, n))
    return rules, default


def field(row, name):
    if name == "year":
        return row.get("edition_date", "")[:4]
    if name == "text":
        return f"{row.get('designation', '')} {row.get('title', '')}"
    return row.get(name, "")


def decide(row, rules, default):
    """(keep?, line number of the rule that decided, or 0 for the default)."""
    for keep, name, rx, n in rules:
        if rx.search(field(row, name)):
            return keep, n
    return default, 0


def readable_path(index_path):
    """'PDF/Family/Group.zip/member' -> 'PDF/Family/Group/member' (layout used by trex_vault.py)."""
    zip_part, member = index_path.split(".zip/", 1)
    return f"{zip_part}/{member}"


def dropped_paths(vault, rules_path=RULES):
    """Set of index paths ('PDF/Family/Group.zip/member') the rules drop. Used by trex_vault.py."""
    rules, default = load_rules(rules_path)
    out = set()
    with open(vault / "index.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not decide(row, rules, default)[0]:
                out.update(row[col] for _, col in FORMAT_COLS if row.get(col))
    return out


# --------------------------------------------------------------------------- report / apply

def gb(n):
    return f"{n / 1e9:.1f} GB"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", nargs="?", default="report", choices=["report", "apply"])
    ap.add_argument("--vault", type=Path, default=MANUALS / VAULT_NAME)
    ap.add_argument("--out", type=Path, help="the Readable folder to trim (default: on the drive in drive.conf)")
    ap.add_argument("--rules", type=Path, default=RULES)
    args = ap.parse_args()
    args.out = args.out or readable_default()

    index_csv = args.vault / "index.csv"
    if not index_csv.exists():
        index_csv = args.out / "index.csv"          # the Readable folder carries a copy
    if not index_csv.exists():
        sys.exit(f"index.csv not found in {args.vault} or {args.out}")
    rules, default = load_rules(args.rules)
    with open(index_csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # Decide every manual; measure what is on disk in the Readable folder.
    groups = defaultdict(lambda: {"keep": [0, 0], "drop": [0, 0]})   # (family, group) -> [count, bytes]
    by_rule = defaultdict(int)
    kept, dropped, delete = [], [], []
    for row in rows:
        keep, n = decide(row, rules, default)
        by_rule[n] += 1
        size = 0
        for fmt, col in FORMAT_COLS:
            if row.get(col):
                p = args.out / readable_path(row[col])
                if p.is_file():
                    size += p.stat().st_size
                    if not keep:
                        delete.append(p)
        g = groups[(row["family"], row["group"])]["keep" if keep else "drop"]
        g[0] += 1
        g[1] += size
        (kept if keep else dropped).append((row, n))

    # Summary table.
    print(f"{'Family / Group':62} {'keep':>5} {'size':>9}   {'drop':>5} {'size':>9}")
    tk = td = 0
    last_fam = None
    for (fam, grp), g in sorted(groups.items()):
        if fam != last_fam:
            print(f"{fam}")
            last_fam = fam
        k, d = g["keep"], g["drop"]
        tk += k[1]
        td += d[1]
        print(f"  {grp:60} {k[0]:5} {gb(k[1]):>9}   {d[0]:5} {gb(d[1]):>9}")
    print(f"\n{'TOTAL':62} {len(kept):5} {gb(tk):>9}   {len(dropped):5} {gb(td):>9}")
    print(f"(sizes are what is currently extracted in {args.out.name}/)")

    # Full lists, so every decision can be checked.
    def write_list(name, items):
        lines, cur = [], None
        for row, n in sorted(items, key=lambda x: (x[0]["family"], x[0]["group"], x[0]["designation"], x[0]["edition_date"])):
            folder = f"{row['family']} / {row['group']}"
            if folder != cur:
                lines.append(f"\n## {folder}")
                cur = folder
            why = f"rule line {n}" if n else "default"
            lines.append(f"  {row['designation'][:28]:28}  {row['edition_date'][:7]:7}  {row['title'][:90]}   [{why}]")
        (args.out / name).write_text(
            f"# {name[:-4]}: {len(items)} manuals. Rule lines refer to {args.rules.name}.\n" + "\n".join(lines) + "\n",
            encoding="utf-8")

    if args.out.is_dir():
        write_list("CURATION-KEPT.txt", kept)
        write_list("CURATION-DROPPED.txt", dropped)
        print(f"Lists written: {args.out / 'CURATION-KEPT.txt'}")
        print(f"               {args.out / 'CURATION-DROPPED.txt'}")

    if args.step == "report":
        print(f"\nThis was a report only. To delete the {len(delete)} dropped files ({gb(td)}), run:")
        print(f"  python3 {Path(__file__).relative_to(MANUALS.parent.parent) if Path(__file__).is_relative_to(MANUALS.parent.parent) else __file__} apply")
        return

    # Apply: delete dropped files, then empty folders, then write the catalog.
    for p in delete:
        p.unlink()
    removed_dirs = 0
    for fmt, _ in FORMAT_COLS:
        root = args.out / fmt
        if root.is_dir():
            for d in sorted((p for p in root.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
                if not any(d.iterdir()):
                    d.rmdir()
                    removed_dirs += 1
    write_catalog(args.out, kept)
    print(f"\nDeleted {len(delete)} files ({gb(td)}) and {removed_dirs} empty folders.")
    print(f"Catalog of what's left: {args.out / 'CATALOG.md'}")


def write_catalog(out, kept):
    """CATALOG.md: the kept manuals by folder, linking to the PDF (or Markdown if no PDF)."""
    lines = ["# Field Manual Catalog", "",
             f"{len(kept)} manuals, chosen with `torrents/trex/scripts/curation.txt`. Grouped by folder; "
             "newest edition first. Links open the PDF, or the Markdown copy when there's no PDF.", ""]
    by_folder = defaultdict(list)
    for row, _ in kept:
        by_folder[(row["family"], row["group"])].append(row)
    for (fam, grp), rows in sorted(by_folder.items()):
        lines += [f"## {fam} / {grp}", ""]
        rows.sort(key=lambda r: r["edition_date"], reverse=True)
        for row in sorted(rows, key=lambda r: r["designation"]):   # stable: newest edition first
            link = None
            for fmt, col in FORMAT_COLS:
                if row.get(col) and (out / readable_path(row[col])).is_file():
                    link = quote(readable_path(row[col]))
                    break
            date = row["edition_date"][:7] or "n.d."
            label = f"**{row['designation']}** {row['title']}" if row["designation"] != row["title"] else f"**{row['title']}**"
            status = "" if row["status"] == "active" else " *(superseded)*"
            lines.append(f"- [{label}]({link}) · {date}{status}" if link else f"- {label} · {date}{status} (not extracted)")
        lines.append("")
    (out / "CATALOG.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
