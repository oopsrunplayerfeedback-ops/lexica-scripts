#!/usr/bin/env python3
"""Download every remote image used by the posts into public/assets/img and write tools/image-map.json.

Run:
    python3 tools/download_images.py
    python3 tools/build.py          # rewrites the posts to use the local copies
Safe to re-run: files that already exist are skipped, failures are listed in tools/image-failures.txt.
"""
import argparse, json, os, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--manifest", default=os.path.join(ROOT, "tools", "images.json"))
ap.add_argument("--map", default=os.path.join(ROOT, "tools", "image-map.json"))
ap.add_argument("--out", default=os.path.join(ROOT, "public", "assets", "img"))
ap.add_argument("--workers", type=int, default=8)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
items = json.load(open(a.manifest))
mapping = json.load(open(a.map)) if os.path.exists(a.map) else {}
fails = []


MAGIC = [(b"\x89PNG", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF8", ".gif")]


def sniff(data, ctype):
    """Return the real file extension, or None when the response is not an image (e.g. an HTML error page)."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    for sig, ext in MAGIC:
        if data.startswith(sig):
            return ext
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return ".avif"
    head = data[:300].lstrip().lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in head):
        return ".svg"
    return None


def get(it):
    url, name = it["url"], it["name"]
    if url in mapping:
        f = os.path.join(ROOT, "public", mapping[url].lstrip("/"))
        if os.path.exists(f) and sniff(open(f, "rb").read(64), ""):
            return
        mapping.pop(url, None)
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (LEXICA migration)"})
            with urllib.request.urlopen(req, timeout=45) as r:
                data = r.read()
                ctype = r.headers.get("Content-Type", "")
            ext = sniff(data, ctype)
            if not ext:
                fails.append(f"{url}\tnot an image ({ctype}, {len(data)} bytes)")
                return
            fn = name + ext
            open(os.path.join(a.out, fn), "wb").write(data)
            mapping[url] = "/assets/img/" + fn
            return
        except Exception as e:  # noqa
            last = e
            time.sleep(1.5 * (attempt + 1))
    fails.append(f"{url}\t{last}")


with ThreadPoolExecutor(a.workers) as ex:
    for i, _ in enumerate(ex.map(get, items), 1):
        if i % 50 == 0:
            print(f"{i}/{len(items)}", flush=True)
json.dump(mapping, open(a.map, "w"), indent=1)
open(os.path.join(ROOT, "tools", "image-failures.txt"), "w").write("\n".join(fails))
print(f"done: {len(items) - len(fails)} ok, {len(fails)} failed (see tools/image-failures.txt)")
