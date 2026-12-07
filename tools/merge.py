"""Fold thin posts into longer ones, following src/merge-plan.json.

- "into":     each member becomes an extra section at the end of an existing long post.
- "clusters": the host URL becomes a combined guide with a new title and intro; every member is a section.
Every member URL gets a 301 to <host>#<old-slug>, and links to member URLs anywhere on the site are rewritten.
"""
import html, json, os, re

_WRAP = re.compile(r'^\s*<(article|div)\b([^>]*)>(.*)</\1>\s*$', re.S)


def slug_of(path):
    return re.sub(r"[^a-z0-9-]+", "-", path.rsplit("/", 1)[-1].replace(".html", "").lower()).strip("-")


def section_body(content, shift=1):
    """Turn a whole thin post body into a section: drop wrapper, H1, topic tags and footer links; demote headings."""
    c = content.strip()
    m = _WRAP.match(c)
    if m and ("style=" in m.group(2) or m.group(1) == "article"):
        c = m.group(3)
    c = re.sub(r"<h1\b[^>]*>.*?</h1>", "", c, flags=re.S)
    c = re.sub(r'<span class="tag-premium">.*?</span>', "", c, flags=re.S)
    c = re.sub(r"<p>\s*(?:Related reading:|More [\w\- ]+ practice:)[^<]*<a[^>]*>.*?</a>\.?\s*</p>", "", c, flags=re.S)
    c = re.sub(r'<p>\s*<a href="https://www\.lexicascripts\.com/p/[^"]+"[^>]*>Explore [^<]+</a>\s*</p>', "", c, flags=re.S)
    c = c.replace('class="lexica-excerpt"', 'class="lx2-sec-lead"')
    for lvl in (5, 4, 3, 2):
        n = min(6, lvl + shift)
        c = re.sub(rf"<h{lvl}\b", f"<h{n}", c)
        c = re.sub(rf"</h{lvl}>", f"</h{n}>", c)
    return c.strip()


def apply(posts, plan_path, visual_img, today):
    """Mutates host posts, returns (kept_posts, redirects{old_path: new_url_path_with_anchor}, report_rows)."""
    if not os.path.exists(plan_path):
        return posts, {}, []
    plan = json.load(open(plan_path, encoding="utf8"))
    by_path = {p["path"]: p for p in posts}
    redirects, report, gone = {}, [], set()

    def sec(p, level, shift):
        img = visual_img(p)
        return (f'<section class="lx2-scn" id="{slug_of(p["path"])}"><h{level}>{html.escape(p["title"])}</h{level}>'
                f'{section_body(p["content"], shift)}{img}</section>')

    for g in plan.get("into", []):
        host = by_path.get(g["host"])
        mem = [by_path[m] for m in g["members"] if m in by_path]
        if not host or not mem:
            continue
        add = "".join(sec(p, 2, 1) for p in mem)
        host["content"] += f'<div class="lx2-addon"><p class="lx2-addon-kicker">More situations like this</p>{add}</div>'
        host["upd"] = today
        for p in mem:
            redirects[p["path"]] = f'{host["path"]}#{slug_of(p["path"])}'
            gone.add(p["path"])
            report.append((p["path"], p["title"], host["path"], host["title"], "into"))

    for g in plan.get("clusters", []):
        host = by_path.get(g["host"])
        mem = [host] + [by_path[m] for m in g["members"] if m in by_path]
        if not host or len(mem) < 2:
            continue
        toc = "".join(f'<li><a href="#{slug_of(p["path"])}">{html.escape(p["title"])}</a></li>' for p in mem)
        body = "".join(sec(p, 2, 1) for p in mem)
        old_title = host["title"]
        host["content"] = (f'<div class="lx2-guide"><h1>{html.escape(g["title"])}</h1>'
                           f'<p class="lexica-excerpt" data-label="About this guide">{html.escape(g["intro"])}</p>'
                           f'<nav class="lx2-toc" aria-label="In this guide"><p class="lx2-toc-h">In this guide · {len(mem)} situations</p><ol>{toc}</ol></nav>'
                           f'{body}</div>')
        host["title"], host["labels"] = g["title"], [g["label"]]
        host["excerpt"] = None
        host["upd"], host["merged"] = today, True
        report.append((host["path"], old_title, host["path"], g["title"], "cluster host"))
        for p in mem[1:]:
            redirects[p["path"]] = f'{host["path"]}#{slug_of(p["path"])}'
            gone.add(p["path"])
            report.append((p["path"], p["title"], host["path"], g["title"], "cluster"))
    # "retire": a post that duplicates a better one is removed and its URL 301-redirects to that post
    for old, target in plan.get("retire", {}).items():
        if old in by_path and target in by_path and target not in gone and old != target:
            redirects[old] = target
            gone.add(old)
            report.append((old, by_path[old]["title"], target, by_path[target]["title"], "retire"))
    # a retired post may itself have been a host: send its members (and chains of retirements) to the final target
    retired = {o: t for o, t in plan.get("retire", {}).items() if o in gone}
    for k, v in list(redirects.items()):
        host, _, anc = v.partition("#")
        seen = set()
        while host in retired and host not in seen:
            seen.add(host)
            host, anc = retired[host], ""
        redirects[k] = host + ("#" + anc if anc else "")
    return [p for p in posts if p["path"] not in gone], redirects, report


def relinker(redirects, site):
    if not redirects:
        return lambda s: s
    pat = re.compile(r'(href=["\'])(%s)?(/\d{4}/\d{2}/[^"\'#?]+\.html)(?=["\'])' % re.escape(site))

    def fix(text):
        return pat.sub(lambda m: m.group(1) + (m.group(2) or "") + redirects[m.group(3)] if m.group(3) in redirects else m.group(0), text)
    return fix
