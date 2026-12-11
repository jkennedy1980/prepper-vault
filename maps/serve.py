#!/usr/bin/env python3
"""Offline map server. Standard library only, no installs needed.

Serves the viewer at /  and the tile data folder at /data/.
Supports HTTP Range requests, which PMTiles needs (python -m http.server does not).

Usage:
  python3 serve.py                          # http://localhost:47080
  python3 serve.py --data /Volumes/Drive/maps-data
  python3 serve.py --lan                    # let phones/laptops on your local network connect
"""
import argparse
import mimetypes
import os
import re
import shutil
import socket
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

ROOT = os.path.dirname(os.path.abspath(__file__))
VIEWER_DIR = os.path.join(ROOT, "viewer")

mimetypes.add_type("application/x-protobuf", ".pbf")
mimetypes.add_type("application/octet-stream", ".pmtiles")
mimetypes.add_type("application/geo+json", ".geojson")
mimetypes.add_type("text/javascript", ".js")

RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")
CHUNK = 1024 * 1024


def safe_join(base, rel):
    """Resolve rel under base; return None if it escapes base."""
    path = os.path.realpath(os.path.join(base, rel.lstrip("/")))
    base = os.path.realpath(base)
    if path != base and not path.startswith(base + os.sep):
        return None
    return path


class Handler(BaseHTTPRequestHandler):
    data_dir = None
    server_version = "OfflineMaps/1.0"

    def resolve(self):
        path = unquote(urlsplit(self.path).path)
        if path == "/data" or path.startswith("/data/"):
            fs = safe_join(self.data_dir, path[len("/data"):])
        else:
            fs = safe_join(VIEWER_DIR, path)
        if fs and os.path.isdir(fs):
            fs = os.path.join(fs, "index.html")
        return fs

    def do_HEAD(self):
        self.serve(head=True)

    def do_GET(self):
        self.serve(head=False)

    def serve(self, head):
        fs = self.resolve()
        if not fs or not os.path.isfile(fs):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        size = os.path.getsize(fs)
        ctype = mimetypes.guess_type(fs)[0] or "application/octet-stream"
        start, end, status = 0, size - 1, HTTPStatus.OK

        rng = self.headers.get("Range")
        if rng:
            m = RANGE_RE.match(rng.strip())
            if not m or (m.group(1) == "" and m.group(2) == ""):
                return self.range_error(size)
            if m.group(1) == "":  # suffix: last N bytes
                n = int(m.group(2))
                start = max(0, size - n)
            else:
                start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
            if start >= size or start > end:
                return self.range_error(size)
            status = HTTPStatus.PARTIAL_CONTENT

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Access-Control-Allow-Origin", "*")
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if head:
            return
        with open(fs, "rb") as f:
            f.seek(start)
            remaining = length
            try:
                while remaining > 0:
                    buf = f.read(min(CHUNK, remaining))
                    if not buf:
                        break
                    self.wfile.write(buf)
                    remaining -= len(buf)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def range_error(self, size):
        self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
        self.send_header("Content-Range", f"bytes */{size}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, fmt, *args):
        if os.environ.get("MAPS_VERBOSE"):
            super().log_message(fmt, *args)


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no packets sent
            return s.getsockname()[0]
    except OSError:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=os.environ.get("MAPS_DATA", os.path.join(ROOT, "data")),
                    help="folder holding tiles/us.pmtiles (default: $MAPS_DATA or ./data)")
    ap.add_argument("--port", type=int, default=47080)
    ap.add_argument("--lan", action="store_true", help="listen on all interfaces, not just this computer")
    args = ap.parse_args()

    Handler.data_dir = os.path.abspath(args.data)
    tiles = os.path.join(Handler.data_dir, "tiles")
    found = sorted(f for f in os.listdir(tiles) if f.endswith(".pmtiles")) if os.path.isdir(tiles) else []
    if not os.path.isdir(os.path.join(VIEWER_DIR, "vendor")):
        print("WARNING: viewer/vendor missing. Run scripts/fetch-viewer-assets.sh while online.")
    print(f"Data folder: {Handler.data_dir}")
    print(f"Tile files:  {', '.join(found) or 'NONE (run scripts/extract-us-pmtiles.sh)'}")

    host = "0.0.0.0" if args.lan else "127.0.0.1"
    httpd = ThreadingHTTPServer((host, args.port), Handler)
    print(f"Open:        http://localhost:{args.port}/")
    if args.lan and (ip := lan_ip()):
        print(f"On your LAN: http://{ip}:{args.port}/")
    print("Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
