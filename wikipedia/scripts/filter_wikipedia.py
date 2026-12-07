#!/usr/bin/env python3
"""Make a smaller Wikipedia .zim by leaving out articles you don't want (celebrities, sports, ...).

Rules are in wikipedia-filter.txt next to this script. They match each article's WikiProject
tags (e.g. "Football", "Biography/WikiProject Musicians") and its title. Every Wikipedia
article carries these tags inside the .zim, so nothing else needs downloading.

Usage (from the prepper-vault folder):
  python3 wikipedia/scripts/filter_wikipedia.py                  # report only (~1-2 h on full Wikipedia)
  python3 wikipedia/scripts/filter_wikipedia.py build            # write the filtered .zim (several hours)
  python3 wikipedia/scripts/filter_wikipedia.py build --delete-original

  --input FILE   the .zim to filter (default: newest wikipedia/wikipedia_en_all_maxi_*.zim on the
                 drive named in drive.conf; PREPPER_DRIVE=local uses this prepper-vault folder)
  --output FILE  default: wikipedia_en_all_filtered_<same date>.zim next to the input

What "build" does:
  - leaves out dropped articles, and redirects that point to them
  - turns links to dropped articles into plain text, so there are no dead links
  - leaves out pictures that only dropped articles used
  - rebuilds the title and full-text search indexes
The report writes FILTER-REPORT.txt (counts, most common projects kept/dropped, sample titles)
and FILTER-DROPPED.txt (every dropped title) next to the output, so the rules can be tuned
before spending hours on a build.

Needs the libzim Python package. On first run the script creates wikipedia/.venv and installs
it there (needs internet once). Space: the output is written alongside the input, so you need
free space for both until you delete the original.
"""
import argparse
import json
import os
import posixpath
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
VENV = HERE.parent / ".venv"                       # Python environment stays next to the scripts, on this Mac
sys.path.insert(0, str(HERE.parent.parent / "tools"))
import prepper_drive  # noqa: E402
RULES = HERE / "wikipedia-filter.txt"
FIELDS = {"project", "title", "importance"}


def log(msg=""):
    print(msg, flush=True)


def gb(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e8 else f"{n / 1e6:.0f} MB"


def ensure_libzim():
    """Import libzim, or set up wikipedia/.venv with it and re-run this script inside it."""
    try:
        import libzim  # noqa: F401
        return
    except ImportError:
        pass
    if os.environ.get("FILTER_WIKIPEDIA_IN_VENV"):
        sys.exit(f"libzim could not be installed into {VENV}. Try: {VENV}/bin/pip install libzim")
    py = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        log(f"First run: installing the libzim package into {VENV} ...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    if subprocess.call([str(py), "-c", "import libzim"], stderr=subprocess.DEVNULL) != 0:
        subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "libzim"])
    os.environ["FILTER_WIKIPEDIA_IN_VENV"] = "1"
    os.execv(str(py), [str(py), str(Path(__file__).resolve()), *sys.argv[1:]])


# --------------------------------------------------------------------------- rules

class Rules:
    def __init__(self, path):
        self.rules, self.default = [], True
        for n, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 2)
            if parts[0] == "default" and len(parts) == 2 and parts[1] in ("keep", "drop"):
                self.default = parts[1] == "keep"
                continue
            if len(parts) != 3 or parts[0] not in ("keep", "drop") or parts[1] not in FIELDS:
                sys.exit(f"{path}:{n}: can't read rule: {raw!r}\n  expected: keep|drop project|title|importance PATTERN")
            try:
                rx = re.compile(parts[2], re.IGNORECASE)
            except re.error as e:
                sys.exit(f"{path}:{n}: bad pattern: {e}")
            self.rules.append((parts[0] == "keep", parts[1], rx, n))
        self._cache = {}                               # (rule line, project) -> bool

    def decide(self, title, projects, ratings=()):
        """(keep?, rule line number or 0 for default). ratings: importance given by each project."""
        if not projects:
            return True, 0                             # main page, most category pages, assets
        for keep, field, rx, n in self.rules:
            if field == "title":
                hit = rx.search(title) is not None
            else:
                hit = False
                for p in (projects if field == "project" else ratings):
                    k = (n, p)
                    v = self._cache.get(k)
                    if v is None:
                        v = self._cache[k] = rx.search(p) is not None
                    if v:
                        hit = True
                        break
            if hit:
                return keep, n
        return self.default, 0


# --------------------------------------------------------------------------- reading articles

ASSESS = re.compile(rb'"wgPageAssessments":\{(.*?)\}\}')
PROJECT = re.compile(rb'"([^"]+)":\{"class"')
IMPORTANCE = re.compile(rb'"importance":"([^"]*)"')
ASSET_REF = re.compile(r'(?:src|href)="((?:\./|\.\./)*_assets_/[^"]+)"|url\(["\']?((?:\./|\.\./)*_assets_/[^"\')]+)')
ANCHOR = re.compile(r'<a\b([^>]*)>(.*?)</a>', re.DOTALL)
HREF = re.compile(r'\bhref="([^"]*)"')
EXTERNAL = ("http:", "https:", "//", "#", "mailto:", "geo:", "data:", "javascript:")


def ratings_of(content):
    """Importance ratings the article's projects gave it, e.g. {"Top", "Low"}."""
    m = ASSESS.search(content[:200_000])
    if not m:
        return ()
    return {r.decode() for r in IMPORTANCE.findall(m.group(1)) if r}


def projects_of(content):
    head = content[:200_000]
    m = ASSESS.search(head)
    if not m:
        return []
    out = []
    for p in PROJECT.findall(m.group(1) + b"}"):
        name = p.decode("utf-8", "replace")
        if "\\" in name:                                  # JSON escapes, e.g. R\u0026B
            try:
                name = json.loads(f'"{name}"')
            except ValueError:
                pass
        out.append(name)
    return out


def resolve(base_path, ref):
    """Turn a relative href/src inside entry base_path into a ZIM path."""
    ref = unquote(ref.split("#", 1)[0].split("?", 1)[0])
    if not ref:
        return None
    return posixpath.normpath(posixpath.join(posixpath.dirname(base_path), ref))


def is_html(mimetype):
    return mimetype.startswith("text/html")


def scan(arch, rules, want_lists):
    """Pass 1: decide every article and find which pictures kept articles use."""
    dropped = set()
    used_assets = set()
    st = Counter()
    kept_proj, dropped_proj, by_rule = Counter(), Counter(), Counter()
    dropped_titles = []
    t0 = time.time()
    total = arch.all_entry_count
    for i, e in enumerate(arch.iter_efficient(), 1):
        if i % 200_000 == 0:
            rate = i / (time.time() - t0)
            log(f"  scan {i:,}/{total:,} entries ({i / total:.0%}), ~{(total - i) / rate / 60:.0f} min left")
        if e.is_redirect:
            st["redirects"] += 1
            continue
        item = e.get_item()
        mt = item.mimetype
        if not is_html(mt):
            if mt.startswith("image/") and e.path.startswith("_assets_/"):
                st["images"] += 1
                st["image_bytes"] += item.size
            elif mt.startswith(("text/css", "text/javascript", "application/javascript")):
                text = bytes(item.content).decode("utf-8", "replace")
                for a, b in ASSET_REF.findall(text):
                    used_assets.add(resolve(e.path, a or b))
            continue
        content = bytes(item.content)
        projects = projects_of(content)
        keep, n = rules.decide(e.title, projects, ratings_of(content))
        by_rule[n] += 1
        if keep:
            st["kept"] += 1
            st["kept_bytes"] += len(content)
            kept_proj.update(projects)
            for a, b in ASSET_REF.findall(content.decode("utf-8", "replace")):
                used_assets.add(resolve(e.path, a or b))
        else:
            st["dropped"] += 1
            st["dropped_bytes"] += len(content)
            dropped.add(e.path)
            dropped_proj.update(projects)
            if want_lists:
                dropped_titles.append((n, e.title))
    # Redirects whose target was dropped go too (and links to them get unlinked).
    for e in arch.iter_efficient():
        if e.is_redirect:
            try:
                target = e.get_redirect_entry().path
            except Exception:
                target = None
            if target is None or target in dropped:
                dropped.add(e.path)
                st["redirects_dropped"] += 1
    st["scan_minutes"] = int((time.time() - t0) / 60)
    return dropped, used_assets, st, kept_proj, dropped_proj, by_rule, dropped_titles


def write_report(path_report, path_list, src, rules_path, st, kept_proj, dropped_proj, by_rule,
                 dropped_titles, unused_bytes, unused_count):
    arts = st["kept"] + st["dropped"]
    # Text's share of the file, scaled by how much text is dropped; pictures are counted exactly.
    size = src.stat().st_size
    text_share = max(size - st["image_bytes"], 0)
    estimate = size - unused_bytes - text_share * st["dropped_bytes"] / max(st["kept_bytes"] + st["dropped_bytes"], 1)
    lines = [
        f"Filter report for {src.name}  ({time.strftime('%Y-%m-%d %H:%M')})",
        f"Rules: {rules_path}",
        "",
        f"Pages (articles + category pages): {arts:,}",
        f"  kept    {st['kept']:>10,}   text {gb(st['kept_bytes'])} uncompressed",
        f"  dropped {st['dropped']:>10,}   text {gb(st['dropped_bytes'])} uncompressed  ({st['dropped'] / max(arts, 1):.0%})",
        f"Redirects dropped (pointed at dropped pages): {st['redirects_dropped']:,} of {st['redirects']:,}",
        f"Pictures only used by dropped pages: {unused_count:,} of {st['images']:,}, {gb(unused_bytes)} of {gb(st['image_bytes'])}",
        f"Estimated filtered size: about {gb(estimate)} (original {gb(src.stat().st_size)})",
        "",
        "Pages decided by each rule (line number in the rules file; 0 = no rule matched or no tags):",
    ]
    for n, c in sorted(by_rule.items()):
        lines.append(f"  line {n:>3}: {c:>10,}")
    lines += ["", "Most common projects among DROPPED pages:"]
    lines += [f"  {c:>9,}  {p}" for p, c in dropped_proj.most_common(60)]
    lines += ["", "Most common projects among KEPT pages (look here for more things to drop):"]
    lines += [f"  {c:>9,}  {p}" for p, c in kept_proj.most_common(150)]
    path_report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if dropped_titles:
        dropped_titles.sort()
        path_list.write_text(
            "# Every dropped page: rule line number, then title.\n"
            + "\n".join(f"{n:>3}  {t}" for n, t in dropped_titles) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- building

def unlink_dropped(html, base_path, dropped):
    """Replace <a href=...>text</a> pointing at a dropped page with just text."""
    hit = False
    for m in HREF.finditer(html):
        h = m.group(1)
        if h and not h.startswith(EXTERNAL) and resolve(base_path, h) in dropped:
            hit = True
            break
    if not hit:
        return html, 0
    count = 0

    def repl(m):
        nonlocal count
        hm = HREF.search(m.group(1))
        if hm:
            h = hm.group(1)
            if h and not h.startswith(EXTERNAL) and resolve(base_path, h) in dropped:
                count += 1
                return m.group(2)
        return m.group(0)
    return ANCHOR.sub(repl, html), count


def build(arch, out, dropped, used_assets, threads):
    from libzim.writer import Creator, Hint, Item, StringProvider

    class Copy(Item):
        def __init__(self, path, title, mimetype, content, front):
            super().__init__()
            self._p, self._t, self._m, self._c, self._f = path, title, mimetype, content, front

        def get_path(self):
            return self._p

        def get_title(self):
            return self._t

        def get_mimetype(self):
            return self._m

        def get_contentprovider(self):
            return StringProvider(self._c)

        def get_hints(self):
            return {Hint.FRONT_ARTICLE: self._f,
                    Hint.COMPRESS: not self._m.startswith(("image/", "video/", "audio/", "font/woff"))}

    meta = {}
    for k in arch.metadata_keys:
        if k == "Counter" or k.startswith("Illustration_"):
            continue
        meta[k] = bytes(arch.get_metadata(k))
    lang = meta.get("Language", b"eng").decode().split(",")[0] or "eng"
    main = arch.main_entry
    main_path = main.get_redirect_entry().path if main.is_redirect else main.path

    tmp = out.with_name(out.name + ".partial")
    tmp.unlink(missing_ok=True)
    st = Counter()
    t0 = time.time()
    total = arch.all_entry_count
    creator = Creator(str(tmp)).config_indexing(True, lang).config_nbworkers(threads)
    with creator as c:
        c.set_mainpath(main_path)
        for k, v in meta.items():
            if k == "Title":
                v = (v.decode() + " (filtered)").encode()
            elif k == "Name":
                v = v.decode().replace("_maxi", "").replace("_nopic", "").replace("_mini", "").encode()
                v = (v.decode() + "_filtered").encode()
            elif k == "Description":
                v = b"Wikipedia, with sports and entertainment articles left out"
            c.add_metadata(k, v)
        try:
            c.add_illustration(bytes(arch.get_illustration_item(48).content), 48)
        except Exception:
            pass
        for i, e in enumerate(arch.iter_efficient(), 1):
            if i % 200_000 == 0:
                rate = i / (time.time() - t0)
                log(f"  write {i:,}/{total:,} entries ({i / total:.0%}), ~{(total - i) / rate / 60:.0f} min left")
            if e.path in dropped:
                continue
            if e.is_redirect:
                target = e.get_redirect_entry()
                front = not target.path.startswith("_") and not target.is_redirect
                c.add_redirection(e.path, e.title, target.path, {Hint.FRONT_ARTICLE: front})
                st["redirects"] += 1
                continue
            item = e.get_item()
            mt = item.mimetype
            if mt.startswith("image/") and e.path.startswith("_assets_/") and e.path not in used_assets:
                st["images_skipped"] += 1
                continue
            content = bytes(item.content)
            front = False
            if is_html(mt) and not e.path.startswith("_"):
                html, n = unlink_dropped(content.decode("utf-8", "replace"), e.path, dropped)
                if n:
                    content = html.encode("utf-8")
                    st["links_unlinked"] += n
                    st["pages_edited"] += 1
                front = True
                st["pages"] += 1
            c.add_item(Copy(e.path, e.title, mt, content, front))
            st["items"] += 1
        log("  finishing: building search index and writing (this part can take a while)...")
    os.replace(tmp, out)
    st["minutes"] = int((time.time() - t0) / 60)
    return st


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", nargs="?", default="report", choices=["report", "build"])
    ap.add_argument("--input", type=Path)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--rules", type=Path, default=RULES)
    ap.add_argument("--threads", type=int, default=max(2, (os.cpu_count() or 4) - 1))
    ap.add_argument("--delete-original", action="store_true",
                    help="build: delete the input .zim after the filtered one is written and opens")
    args = ap.parse_args()

    src = args.input
    if src is None:
        WIKI = prepper_drive.root() / "wikipedia"    # the drive in drive.conf (PREPPER_DRIVE=local: this folder)
        cands = sorted(WIKI.glob("wikipedia_en_all_maxi_*.zim"))
        if not cands:
            sys.exit(f"No wikipedia_en_all_maxi_*.zim in {WIKI}. Download it first:\n"
                     "  python3 wikipedia/scripts/download_zims.py --only wikipedia_en_all")
        src = cands[-1]
    src = src.resolve()
    date = re.search(r"_(\d{4}-\d{2}[a-z]?)\.zim$", src.name)
    out = (args.output or src.with_name(
        re.sub(r"_(maxi|nopic|mini)_", "_", src.name).replace(".zim", "").rsplit("_", 1)[0]
        + f"_filtered_{date.group(1) if date else 'undated'}.zim")).resolve()
    if out == src:
        sys.exit("Output would overwrite the input; pass --output.")

    ensure_libzim()
    from libzim.reader import Archive
    rules = Rules(args.rules)
    arch = Archive(str(src))
    log(f"Input:  {src.name}  ({gb(src.stat().st_size)}, {arch.all_entry_count:,} entries)")
    log(f"Rules:  {args.rules}")

    log("Pass 1: reading every page to apply the rules...")
    dropped, used_assets, st, kept_proj, dropped_proj, by_rule, dropped_titles = scan(arch, rules, True)

    unused_bytes = unused_count = 0
    for e in arch.iter_efficient():                      # size of pictures no kept page uses
        if not e.is_redirect and e.path.startswith("_assets_/") and e.path not in used_assets:
            it = e.get_item()
            if it.mimetype.startswith("image/"):
                unused_bytes += it.size
                unused_count += 1

    report = out.with_name("FILTER-REPORT.txt")
    listing = out.with_name("FILTER-DROPPED.txt")
    write_report(report, listing, src, args.rules, st, kept_proj, dropped_proj, by_rule,
                 dropped_titles, unused_bytes, unused_count)
    log("")
    log("\n".join(report.read_text(encoding="utf-8").splitlines()[:10]))
    log(f"\nFull report: {report}\nDropped titles: {listing}")

    if args.step == "report":
        log("\nReport only. Run with 'build' to write the filtered .zim.")
        return

    import shutil
    need = src.stat().st_size - unused_bytes
    free = shutil.disk_usage(out.parent).free
    if need > free:
        sys.exit(f"Not enough space: need up to {gb(need)}, have {gb(free)} on {out.parent}.")
    log(f"\nPass 2: writing {out.name} with {args.threads} threads...")
    bst = build(arch, out, dropped, used_assets, args.threads)
    check = Archive(str(out))
    log(f"\nWrote {out}  ({gb(out.stat().st_size)}, was {gb(src.stat().st_size)})")
    log(f"  {bst['pages']:,} pages, {bst['redirects']:,} redirects, {bst['links_unlinked']:,} links to dropped "
        f"pages turned into text, {bst['images_skipped']:,} unused pictures left out. {bst['minutes']} min.")
    log(f"  opens OK: {check.article_count:,} articles, search index: {check.has_fulltext_index}")
    if args.delete_original:
        log(f"Deleting the original {src.name}")
        src.unlink()
    else:
        log(f"The original is still at {src}. Delete it once you're happy with the filtered copy.")


if __name__ == "__main__":
    main()
