#!/usr/bin/env python3
"""Draft a merge plan for thin posts (run once; the result tools/merge-plan.json is meant to be reviewed by hand).

Step A: a thin post (< THIN words) that closely matches a longer post in the same topic is folded into it.
Step B: remaining thin posts in the same topic are clustered into combined guides hosted at the
        URL of the cluster's longest member. Every other member URL gets a 301 to the host.
Needs scikit-learn (pip install scikit-learn).
"""
import json, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.cluster import AgglomerativeClustering

THIN, STRONG_SIM, CLUSTER_DIST, MAX_INTO, MAX_CLUSTER = 200, 0.17, 0.86, 2, 6

items = build.parse_feed() + build.load_local_posts()
posts = [i for i in items if i["type"] == "POST"]
for p in posts:
    p["w"] = len(build.text_of(p["content"]).split())
    p["cat"] = build.primary(p)


def doc(p):
    h = " ".join(re.findall(r"<h[1-3][^>]*>(.*?)</h[1-3]>", p["content"], re.S))
    return (p["title"] + " ") * 3 + build.text_of(h) + " " + build.text_of(p["content"])


X = TfidfVectorizer(stop_words="english", sublinear_tf=True, min_df=2, ngram_range=(1, 2)).fit_transform([doc(p) for p in posts])
S = cosine_similarity(X)
idx = {id(p): i for i, p in enumerate(posts)}
thin = [p for p in posts if p["w"] < THIN]
targets = [p for p in posts if p["w"] >= 400]
used = defaultdict(list)
groups, left = [], []
for p in sorted(thin, key=lambda p: -max((S[idx[id(p)], idx[id(q)]] for q in targets if q["cat"] == p["cat"]), default=0)):
    i = idx[id(p)]
    cands = sorted((S[i, idx[id(q)]], q) for q in targets if q["cat"] == p["cat"] and len(used[q["path"]]) < MAX_INTO)
    if cands and cands[-1][0] >= STRONG_SIM:
        used[cands[-1][1]["path"]].append(p["path"])
    else:
        left.append(p)
for host, mem in [(h, m) for h, m in used.items() if m]:
    groups.append({"kind": "into", "host": host, "members": mem, "title": None, "intro": None})

bycat = defaultdict(list)
for p in left:
    bycat[p["cat"]].append(p)
singles = []
for cat, lst in bycat.items():
    if len(lst) < 2:
        singles += lst
        continue
    D = 1 - S[[idx[id(p)] for p in lst]][:, [idx[id(p)] for p in lst]]
    lab = AgglomerativeClustering(n_clusters=None, metric="precomputed", linkage="average", distance_threshold=CLUSTER_DIST).fit(D).labels_
    cl = defaultdict(list)
    for p, l in zip(lst, lab):
        cl[l].append(p)
    for mem in cl.values():
        if len(mem) == 1:
            singles += mem
            continue
        mem.sort(key=lambda p: -p["w"])
        for k in range(0, len(mem), MAX_CLUSTER):
            chunk = mem[k:k + MAX_CLUSTER]
            if len(chunk) == 1:
                singles += chunk
                continue
            groups.append({"kind": "cluster", "cat": cat, "host": chunk[0]["path"], "members": [p["path"] for p in chunk[1:]],
                           "title": None, "intro": None,
                           "_titles": [p["title"] for p in chunk], "_words": sum(p["w"] for p in chunk)})
out = {"groups": groups, "unmerged": [p["path"] for p in singles]}
json.dump(out, open(os.path.join(os.path.dirname(__file__), "merge-plan.json"), "w"), indent=1, ensure_ascii=False)
print("into:", sum(g["kind"] == "into" for g in groups), "clusters:", sum(g["kind"] == "cluster" for g in groups),
      "merged posts:", sum(len(g["members"]) + (g["kind"] == "cluster") for g in groups), "unmerged thin:", len(singles))
