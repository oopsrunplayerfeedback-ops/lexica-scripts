#!/usr/bin/env python3
"""Download every post from the live Blogger blog (JSON feed) into source/live-posts.json.
build.py adds any live post that is missing from source/feed.atom (the backup file).
Run:  python3 tools/fetch_live.py
      python3 tools/fetch_live.py --base https://lexicascripts.blogspot.com   (after the domain points to the new site)
"""
import argparse, json, os, re, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--base", default="https://www.lexicascripts.com", help="address of the Blogger blog")
BASE = ap.parse_args().base.rstrip("/")
FEED = BASE + "/feeds/posts/default?alt=json&max-results=150&start-index={}"


def main():
    out, start = [], 1
    while True:
        with urllib.request.urlopen(FEED.format(start), timeout=60) as r:
            entries = json.load(r)["feed"].get("entry", [])
        if not entries:
            break
        for e in entries:
            href = next(l["href"] for l in e["link"] if l["rel"] == "alternate")
            pid = re.search(r"post-(\d+)", e["id"]["$t"]).group(1)
            out.append({"type": "POST", "path": "/" + href.split("://", 1)[1].split("/", 1)[1], "title": e["title"]["$t"],
                        "pub": e["published"]["$t"], "upd": e["updated"]["$t"], "id": pid,
                        "labels": [c["term"] for c in e.get("category", [])], "content": e["content"]["$t"]})
        start += len(entries)
    json.dump(out, open(os.path.join(ROOT, "source", "live-posts.json"), "w"), ensure_ascii=False)
    print("live posts:", len(out))


if __name__ == "__main__":
    main()
