#!/usr/bin/env python3
"""LEXICA Scripts static site builder.

Reads the Blogger export (source/feed.atom) and writes the full site to public/.
Run:  python3 tools/build.py
Keeps every old Blogger URL (e.g. /2026/06/slug.html, /p/dating.html).
"""
import collections, csv, hashlib, html, json, os, re, shutil, sys
from urllib.parse import quote, unquote
from collections import defaultdict
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge  # noqa: E402
import markdown_lite  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "source")
TPL = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "public")
SITE = "https://www.lexicascripts.com"
BLOG_TITLE = "LEXICA Scripts | The Art and Psychology of Communication"
BLOG_DESC = ("LEXICA Scripts helps you master social intelligence with high-EQ scripts, "
             "psychology breakdowns, charisma, dating, and digital communication.")
ADSENSE_CLIENT = "ca-pub-2769577563100568"
GA_IMMEDIATE = False       # False = same as the old Blogger theme (gtag loads after first scroll/touch/mouse move); True = load on page open
ENABLE_ADS = True          # set False to drop the AdSense loader while waiting for review result
# Author details: one place for the byline, author box, author page, schema and feed.
# Google asks for accurate authorship and warns against invented names or credentials, so keep this factual.
AUTHOR_NAME = "The Verbal Architect"          # pen name; replace with your real name if you are happy to use it
AUTHOR_URL = "/author/the-verbal-architect/"   # the author page (content/pages/author.html); don't change after launch
AUTHOR_ROLE = "Founder and editor of LEXICA Scripts · Japanese-language teacher"
AUTHOR_BIO = ("A Japanese-language teacher who writes and edits every guide on LEXICA. Each script is reviewed by hand "
              "against our editorial standards before it is published or updated.")
CONTACT_EMAIL = "theverbalarchitect@lexicascripts.com"   # forwarded to your Gmail by Cloudflare Email Routing (README)
IMAGES = False   # False = text-only site: no photos/illustrations are published (much lighter pages). True = use downloaded images.
BING_SITE_VERIFY = "AD81C3E913B023398C27EA63FD8D9CBC"   # Bing Webmaster Tools ownership check: keep it, even after verifying
OG_IMAGE = "/assets/og-default.jpg"   # one small shared preview image for social shares
VISUAL_BASE = "https://lexica-image-assets.thuhienmaytinh.chatgpt.site/images/"

SECTIONS_CFG = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "pillars.json"), encoding="utf8"))
SECTIONS = SECTIONS_CFG["sections"]
# Line icons (same on every device, unlike emoji). They inherit the section colour via currentColor.
ICON_PATHS = {
    "home": '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v9.5h13V10"/><path d="M10 19.5v-5h4v5"/>',
    "dating": '<path d="M12 20.5s-7.5-4.6-9.3-9.4A5.2 5.2 0 0 1 12 6.4a5.2 5.2 0 0 1 9.3 4.7c-1.8 4.8-9.3 9.4-9.3 9.4z"/>',
    "work": '<rect x="3" y="7" width="18" height="13" rx="2.5"/><path d="M8.5 7V5.5a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2V7M3 13h18"/>',
    "social-life": '<circle cx="9" cy="8.5" r="3.3"/><path d="M3 19.5a6 6 0 0 1 12 0"/><path d="M15.5 5.3a3.3 3.3 0 0 1 0 6.4M17.5 14a6 6 0 0 1 3.5 5.5"/>',
    "charisma": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/>',
    "psychology": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.6 10.8c.7.5 1.1 1.3 1.1 2.2h5c0-.9.4-1.7 1.1-2.2A6 6 0 0 0 12 3z"/>',
    "culture": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/>',
    "guides": '<path d="M4 5.5h16M4 12h16M4 18.5h16" opacity=".35"/><path d="M4 5.5h3M4 12h3M4 18.5h3"/>',
    "messages": '<path d="M20.5 12a8.5 8.5 0 0 1-12.3 7.6L3.5 20.5l1-4.4A8.5 8.5 0 1 1 20.5 12z"/><path d="M8.5 11h7M8.5 14h4.5"/>',
}


def icon(name, cls="lx-ic"):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
            f'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{ICON_PATHS.get(name, ICON_PATHS["home"])}</svg>')


for _k, _v in SECTIONS.items():
    _v["emoji"] = icon(_k)
# old Blogger label -> (hub page, display name, emoji, color); replaced by sections in main()
CATS = {
    "Networking": ("/p/networking.html", "Networking", "💼", "#38bdf8"),
    "SocialLife": ("/p/social-life.html", "Social Life", "🥂", "#f0abfc"),
    "Dating": ("/p/dating.html", "Dating", "💘", "#fb7185"),
    "Digital": ("/p/digital.html", "Digital", "📱", "#22d3ee"),
    "Psychology": ("/p/psychology.html", "Psychology", "🧠", "#4ade80"),
    "Charisma": ("/p/charisma.html", "Charisma", "🎭", "#d8a84f"),
    "Self-Growth": ("/p/self-growth.html", "Self-Growth", "🚀", "#2dd4bf"),
    "Cultural": ("/p/cultural.html", "Cultural", "🌍", "#facc15"),
    "Wishes and Greetings": ("/p/wishes-and-greetings.html", "Wishes and Greetings", "✦", "#a78bfa"),
    "Text Messages": ("/p/text-messages.html", "Text Messages", "↗", "#00e5ff"),
}
NAV = [("Home", "/"), ("About", "/p/about-us.html"),
       ("✦ Wishes and Greetings", "/p/wishes-and-greetings.html"), ("↗ Text Messages", "/p/text-messages.html")]
STOP = set("a an the to of and or for in on at with your you how what when who why is are be it this that "
           "from by as into about without while do does ask say tell can not no yes my me we our their they "
           "i if so than then over after before out up down one more".split())


# ----------------------------------------------------------------- helpers
def esc(s):
    return html.escape(s or "", quote=True)


def read(p):
    with open(p, encoding="utf8") as f:
        return f.read()


RELINK = lambda s: s


def write(rel, data):
    if not rel.endswith("_redirects"):
        data = RELINK(data)
    if rel.endswith("/"):
        rel += "index.html"
    p = os.path.join(OUT, rel.lstrip("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf8") as f:
        f.write(data)


SEARCH_SKIP = set("say said says can could would should will just like also one two get got make want need know think "
                  "them they their there then than been being were was has have had did does doing very more most much "
                  "some something someone other into about over only even still really thing things way time".split())


def seo_title(t):
    """Add the brand only when the title still fits in a search result (about 65 characters)."""
    return f"{t} | LEXICA" if len(t) + 9 <= 65 else t


TITLE_MAX = 70   # Bing Site Scan warns about <title> longer than 70 characters; the visible H1 keeps the full title


def fit_title(t, limit=TITLE_MAX):
    """Shorten a long <title> for search results: drop the brand, then trailing items of the subtitle
    ("Topic: A, B, C and D" -> "Topic: A and B"), then the subtitle, then the last clause, then cut at a word."""
    if len(t) <= limit:
        return t
    base = t[:-len(" | LEXICA")] if t.endswith(" | LEXICA") else t
    if len(base) <= limit:
        return base
    if ":" in base:
        lead, sub = (x.strip() for x in base.split(":", 1))
        parts = [x for x in re.split(r",\s*(?:and\s+)?|\s+and\s+", sub) if x]
        for n in range(len(parts) - 1, 0, -1):
            tail = parts[0] if n == 1 else ", ".join(parts[:n - 1]) + " and " + parts[n - 1]
            if len(f"{lead}: {tail}") <= limit:
                return f"{lead}: {tail}"
        if len(lead) <= limit:
            return lead
    # cut before the last clause that still fits ("... When Everyone Is on Their Phone" -> "...")
    for words in ("When|Without|While|Before|After|Because|If|Who|That|Until", "in|at|on|for|from|From|with|With"):
        for m in reversed(list(re.finditer(rf"\s(?:{words})\s", base))):
            if 35 <= m.start() <= limit:
                return base[:m.start()].rstrip(",;:-–— ")
    return base[:limit + 1].rsplit(" ", 1)[0].rstrip(",;:-–— ")


def meta_desc(d, limit=158):
    """Keep meta descriptions inside what search results show, ending on a full sentence when possible."""
    d = re.sub(r"\s+", " ", d or "").strip()
    if len(d) <= limit + 2:
        return d
    out = ""
    for sent in re.split(r"(?<=[.!?])\s+", d):
        if len(out) + len(sent) + 1 > limit:
            break
        out = (out + " " + sent).strip()
    return out if len(out) >= 70 else trim(d, limit)


def text_of(h):
    h = re.sub(r"<(style|script)\b.*?</\1>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h)).strip()


def trim(t, n):
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= n:
        return t
    cut = t[:n]
    sp = cut.rfind(" ")
    if sp > 80:
        cut = cut[:sp]
    return re.sub(r"[,.!?:;\-–—]+$", "", cut) + "…"


def make_excerpt(content):
    m = re.search(r'class="lexica-excerpt"[^>]*>(.*?)</(?:p|div)>', content, re.S)
    if m:
        t = text_of(m.group(1))
        if len(t) > 40:
            return trim(t, 155)
    for p in re.findall(r"<p[^>]*>(.*?)</p>", content, re.S):
        t = text_of(p)
        if len(t) > 70 and not re.search(r"COPY SCRIPT|VIEW MORE|Join the Discussion", t):
            return trim(t, 155)
    return trim(text_of(content), 155)


_ACR = {"AI", "EQ", "DM", "DMS", "US", "UK", "B2B", "CTA", "LLM", "SEO", "IG", "ROI", "HR", "OK", "EQ:", "AI-TEXT"}
_SMALL = {"a", "an", "the", "to", "of", "and", "or", "for", "in", "on", "at", "by", "with", "vs", "as", "but", "nor", "per", "via"}


def fix_caps(title):
    """Turn shouty ALL-CAPS runs into Title Case (keeps acronyms such as AI, DM, B2B)."""
    words = title.split(" ")
    up = [bool(re.search(r"[A-Z]{2,}", w)) and w == w.upper() and re.sub(r"\W", "", w).upper() not in _ACR for w in words]
    if sum(up) < 3:
        return title
    up = [u or (w == "A" and 0 < i < len(words) - 1 and up[i - 1]) for i, (w, u) in enumerate(zip(words, up))]
    out = []
    for i, (w, u) in enumerate(zip(words, up)):
        if not u:
            out.append(w)
            continue
        core = w.lower()
        prev = out[-1] if out else ""
        start = i == 0 or prev.endswith((":", "—", "–", "-")) or w.startswith("(")
        if core.strip("()") in _SMALL and not start:
            out.append(core)
        else:
            out.append(re.sub(r"(^|[(\-/])([a-z])", lambda m: m.group(1) + m.group(2).upper(), core))
    t = " ".join(out)
    t = t.replace("Linkedin", "LinkedIn")
    for a in ("Ai", "Eq", "Dm", "Us", "Uk"):
        t = re.sub(rf"\b{a}\b", a.upper(), t)
    return t


def fmt_date(iso):
    return datetime.fromisoformat(iso[:19]).strftime("%b %-d, %Y")


def tokens(s):
    return {w for w in re.findall(r"[a-z]{3,}", s.lower()) if w not in STOP}


def asset_ver(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()[:8]


# ----------------------------------------------------------------- parse feed
def parse_feed():
    t = read(os.path.join(SRC, "feed.atom"))
    items = []
    for e in re.findall(r"<entry>(.*?)</entry>", t, re.S):
        typ = re.search(r"<blogger:type>(.*?)</blogger:type>", e).group(1)
        st = re.search(r"<blogger:status>(.*?)</blogger:status>", e).group(1)
        fn = re.search(r"<blogger:filename>(.*?)</blogger:filename>", e)
        if typ not in ("POST", "PAGE") or st != "LIVE" or not fn:
            continue
        cm = re.search(r"<content[^>]*>(.*?)</content>", e, re.S)
        content = html.unescape(cm.group(1)) if cm else ""
        title = html.unescape(re.search(r"<title[^>]*>(.*?)</title>", e, re.S).group(1)).strip()
        pub = re.search(r"<published>(.*?)</published>", e).group(1)
        upd = re.search(r"<updated>(.*?)</updated>", e).group(1)
        eid = re.search(r"<id>(.*?)</id>", e).group(1)
        pid = re.search(r"(?:post|page)-(\d+)", eid).group(1)
        labels = [html.unescape(x) for x in re.findall(r"<category[^>]*term=['\"]([^'\"]+)['\"]", e)]
        items.append(dict(type=typ, path=fn.group(1), title=title, pub=pub, upd=upd, id=pid,
                          labels=labels, content=content))
    return items


def load_live_posts(known):
    """Posts downloaded from the live blog by tools/fetch_live.py that are missing from the backup file."""
    p = os.path.join(SRC, "live-posts.json")
    if not os.path.exists(p):
        return []
    return [x for x in json.load(open(p, encoding="utf8")) if x["path"] not in known]


# ----------------------------------------------------------------- scheduling
KST = timezone(timedelta(hours=9))     # times without a time zone are Korea time
_now_env = os.environ.get("BLOG_NOW")  # preview the site as of another moment: BLOG_NOW=2027-01-01T09:00 python3 tools/build.py
SCHEDULE = {"published": 0, "drafts": [], "scheduled": [], "upgrades_scheduled": [], "warnings": [], "errors": []}


def parse_when(value):
    """'2026-12-20', '2026-12-20 09:00', '2026-12-20T09:00:00+09:00' -> aware datetime (Korea time if no zone)."""
    v = (value or "").strip().strip('"').strip("'")
    if not v:
        return None
    v = v.replace(" ", "T", 1) if re.match(r"\d{4}-\d{2}-\d{2} \d", v) else v
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        v += "T00:00"
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=KST)


NOW = parse_when(_now_env) if _now_env else datetime.now(timezone.utc)
if _now_env and not NOW:
    raise SystemExit(f"BLOG_NOW='{_now_env}' is not a valid date/time")


def iso(d):
    return d.astimezone(KST).isoformat(timespec="seconds")


def read_front(path):
    """Split '--- header --- body'. Header lines are 'key: value'; quotes and '# comment' lines are ignored."""
    m = re.match(r"﻿?---\s*\n(.*?)\n---\s*\n?(.*)", read(path), re.S)
    if not m:
        return None, None
    meta = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1].replace('\\"', '"').replace("\\'", "'")
        else:
            v = re.sub(r"\s+#.*$", "", v)
        meta[k.strip()] = v.strip()
    return meta, m.group(2)


def is_true(v):
    return str(v).strip().lower() in ("true", "yes", "1")


def body_html(fn, body):
    """Markdown files (.md) are converted; the first paragraph becomes the 'In short' box."""
    if fn.endswith(".md"):
        h = markdown_lite.to_html(body)
        return re.sub(r"<p>", '<p class="lexica-excerpt">', h, count=1) if "lexica-excerpt" not in h else h
    return body


def load_local_posts():
    """New posts: content/posts/<slug>.md or .html with a front-matter header.
    draft: true -> never shown.  date in the future -> scheduled (appears by itself when the time comes)."""
    d = os.path.join(ROOT, "content", "posts")
    out = []
    if not os.path.isdir(d):
        return out
    seen = {}
    for fn in sorted(os.listdir(d)):
        if not fn.endswith((".html", ".md")) or fn.startswith("_"):
            continue
        meta, body = read_front(os.path.join(d, fn))
        problems = []
        if meta is None:
            SCHEDULE["errors"].append(f"content/posts/{fn}: missing the header between two '---' lines")
            continue
        draft = is_true(meta.get("draft", "false"))
        title = meta.get("title", "")
        when = parse_when(meta.get("date") or meta.get("publishedAt"))
        upd = parse_when(meta.get("updated") or meta.get("updatedAt")) if (meta.get("updated") or meta.get("updatedAt")) else None
        stem = fn.rsplit(".", 1)[0]
        slug = meta.get("slug") or stem
        labels = [x.strip() for x in meta.get("labels", "").split(",") if x.strip()]
        sec = meta.get("section") or next((l for l in labels if l in SECTIONS), None)
        if not title:
            problems.append("missing 'title'")
        if not when:
            problems.append("missing or invalid 'date' (use 2026-12-20 or 2026-12-20 09:00)")
        if (meta.get("updated") or meta.get("updatedAt")) and not upd:
            problems.append("invalid 'updated' date")
        if not sec or sec not in SECTIONS:
            problems.append(f"'section' must be one of: {', '.join(SECTIONS)}")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            problems.append(f"address '{slug}' may only use a-z, 0-9 and '-' (it comes from 'slug' or the file name)")
        if len(text_of(body_html(fn, body or "")).split()) < 50:
            problems.append("the post body is almost empty (under 50 words)")
        if not draft and (sec, slug) in seen:
            problems.append(f"same address as {seen[(sec, slug)]}")
        if draft:
            SCHEDULE["drafts"].append((fn, title))
            if problems:
                SCHEDULE["warnings"].append(f"content/posts/{fn} (draft): " + "; ".join(problems))
            continue
        if problems:
            SCHEDULE["errors"].append(f"content/posts/{fn}: " + "; ".join(problems))
            continue
        seen[(sec, slug)] = fn
        if when > NOW:
            SCHEDULE["scheduled"].append((when, fn, title, sec))
            continue
        path = meta.get("path") or f"/new/{stem}"          # internal key only; the public URL is /<section>/<slug>/
        upd_iso = iso(upd) if upd and NOW >= upd > when else iso(when)
        if upd and upd > NOW:
            SCHEDULE["upgrades_scheduled"].append((upd, fn, title + " (Updated date)"))
        SCHEDULE["published"] += 1
        out.append(dict(type="POST", path=path, title=title, pub=iso(when), upd=upd_iso,
                        id=str(int(hashlib.md5(path.encode()).hexdigest()[:12], 16)),
                        labels=labels, content=body_html(fn, body), excerpt=meta.get("excerpt") or meta.get("description") or None,
                        new=True, slug=slug, force_sec=sec,
                        redirect_from=[x.strip() for x in meta.get("redirect_from", "").split(",") if x.strip()]))
    return out


def load_local_pages():
    """Extra static pages: content/pages/<name>.html with front matter (title, path, description)."""
    d = os.path.join(ROOT, "content", "pages")
    out = []
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".html") or fn.startswith("_"):
            continue
        m = re.match(r"---\s*\n(.*?)\n---\s*\n(.*)", read(os.path.join(d, fn)), re.S)
        if not m:
            continue
        meta = {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in m.group(1).splitlines() if ":" in l)}
        iso = meta.get("date", "2026-12-07") + "T08:00:00+09:00"
        out.append(dict(type="PAGE", path=meta.get("path") or f"/p/{fn}", title=meta["title"], pub=iso, upd=iso,
                        id=str(int(hashlib.md5(fn.encode()).hexdigest()[:12], 16)), labels=[], content=m.group(2),
                        desc=meta.get("description"), excerpt=meta.get("description", "")))
    return out


def faq_jsonld(content, url):
    """FAQPage data from an existing 'FAQ / Common Questions' section (question headings or bold questions + answer)."""
    if "FAQPage" in content:
        return None
    m = re.search(r"<h([23])[^>]*>[^<]*(?:FAQ|Common Questions|Frequently Asked|Quick Questions)[^<]*</h\1>(.*?)(?=<h[12]\b|$)", content, re.S | re.I)
    if not m:
        return None
    seg = m.group(2)
    pairs = []
    for q, a in re.findall(r"<h[3-5][^>]*>(.*?\?)\s*</h[3-5]>(.*?)(?=<h[2-5]\b|$)", seg, re.S):
        pairs.append((text_of(q), text_of(a)))
    if not pairs:
        for q, a in re.findall(r"<summary[^>]*>(.*?)</summary>(.*?)</details>", seg, re.S):
            pairs.append((text_of(q), text_of(a)))
    if not pairs:
        for q, a in re.findall(r"<p[^>]*>\s*<(?:strong|b)>(.*?\?)</(?:strong|b)>(.*?)</p>\s*(?:<p[^>]*>(.*?)</p>)?", seg, re.S):
            pairs.append((text_of(q), text_of(a) or ""))
        pairs = [(q, a) for q, a in pairs if a]
    pairs = [(q, trim(a, 600)) for q, a in pairs if len(q) > 8 and len(a) > 20][:10]
    if len(pairs) < 2:
        return None
    return {"@context": "https://schema.org", "@type": "FAQPage", "url": url,
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def parse_theme_seo():
    """Per-page <title>/<meta description> that the Blogger theme hard-coded."""
    p = os.path.join(TPL, "theme-seo.json")
    return json.load(open(p, encoding="utf8")) if os.path.exists(p) else {}


def load_json(name, default):
    p = os.path.join(TPL, name)
    return json.load(open(p, encoding="utf8")) if os.path.exists(p) else default


def parse_visual_posts():
    """URLs for which the theme injected an illustration image (hosted off Blogger)."""
    p = os.path.join(TPL, "visual-urls.json")
    return set(json.load(open(p, encoding="utf8"))) if os.path.exists(p) else set()


# ----------------------------------------------------------------- templates
def img_map():
    p = os.path.join(ROOT, "tools", "image-map.json")
    return json.load(open(p, encoding="utf8")) if os.path.exists(p) else {}


IMGMAP = img_map()


def _failed_images():
    p = os.path.join(ROOT, "tools", "image-failures.txt")
    return {l.split("\t")[0] for l in open(p, encoding="utf8").read().splitlines() if l.strip()} if os.path.exists(p) else set()


BROKEN_IMG = _failed_images()
MERGE_DATE = "2026-12-07T12:00:00+09:00"   # editorial date of the merge; fixed so dateModified/lastmod don't change on every build
FAQ_COUNT = [0]
V = {}


def head(title, desc, canon, kind="website", extra="", image=None, noindex=False, jsonld=None, ads=True):
    ads = "" if not ads else (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" '
           f'crossorigin="anonymous"></script>') if ENABLE_ADS else ""
    image = image or SITE + OG_IMAGE
    img = (f'<meta property="og:image" content="{esc(image)}"><meta name="twitter:image" content="{esc(image)}">'
           + ('<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">' if image.endswith(OG_IMAGE) else ""))
    ld = "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in (jsonld or []))
    title = fit_title(title)
    robots = "noindex,follow" if noindex else "index,follow,max-image-preview:large"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{esc(canon)}">
<meta name="msvalidate.01" content="{BING_SITE_VERIFY}">
<link rel="icon" href="/favicon.ico">
<link rel="alternate" type="application/atom+xml" title="LEXICA Scripts" href="/feed.xml">
<meta name="theme-color" content="#050507">
<meta name="color-scheme" content="dark light">
<script>try{{var t=localStorage.getItem("lx-theme");if(t!=="light"&&t!=="dark")t=matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";document.documentElement.dataset.theme=t}}catch(e){{document.documentElement.dataset.theme="dark"}}</script>
<meta property="og:site_name" content="LEXICA Scripts"><meta property="og:type" content="{kind}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canon)}"><meta name="twitter:card" content="summary_large_image">
{img}
<link rel="stylesheet" href="/assets/lexica.css?v={V['lexica.css']}">
{ads}{extra}{ld}
</head>"""


def header_html():
    nav = [(icon("home") + "<span>Home</span>", "/", "#d8a84f")] + [
        (f'{v["emoji"]}<span>{esc(v["short"])}</span>', f"/{k}/", v["color"]) for k, v in SECTIONS.items()]
    cats = "".join(f'<a class="cat-item" href="{u}" style="--c:{c}">{n}</a>' for n, u, c in nav)
    theme_btn = ('<button class="lx2-theme" type="button" aria-label="Switch between light and dark theme" title="Light or dark theme">'
                 '<svg class="lx-ic lx-sun" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round">'
                 '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/></svg>'
                 '<svg class="lx-ic lx-moon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
                 '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg></button>')
    return f"""<body>
<a class="lx2-skip" href="#main">Skip to content</a>
<header class="lx2-header">
 <div class="lx2-bar">
  <a class="lx2-logo" href="/">LEXICA<span>.</span></a>
  <form class="lx2-search" action="/search/" method="get" role="search">
   <input name="q" type="search" placeholder="Search…" aria-label="Search scripts" autocomplete="off">
   <button type="submit" aria-label="Search">⌕</button>
  </form>
  {theme_btn}
  <details class="lx2-menu"><summary aria-label="Menu"><svg class="lx-ic" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg><span class="lx2-menu-txt">Menu</span></summary><nav aria-label="Menu">{cats}<a class="cat-item lx2-menu-all" href="/archive/" style="--c:#d8a84f">{icon("guides")}<span>All Guides</span></a><a class="cat-item lx2-menu-about" href="/about/"><span>About LEXICA</span></a></nav></details>
 </div>
 <nav class="lx2-cats" aria-label="Main sections"><div class="lx2-cats-in">{cats}</div></nav>
</header>"""


def footer_html():
    secs = "".join(f'<a href="/{k}/">{esc(v["name"])}</a>' for k, v in SECTIONS.items())
    return f"""<footer class="lx2-footer"><div class="lx2-footer-in">
<div><a class="lx2-logo" href="/">LEXICA<span>.</span></a><p>Communication scripts for real life.</p>
<p class="lx2-slogan">Clear words for <span>awkward moments.</span></p></div>
<nav aria-label="Sections"><h2 class="lx2-fh">Sections</h2>{secs}</nav>
<nav aria-label="Library"><h2 class="lx2-fh">Library</h2><a href="/archive/">All guides</a><a href="/search/">Search</a><a href="/feed.xml">Feed</a></nav>
<nav aria-label="About"><h2 class="lx2-fh">About</h2><a href="/about/">About</a><a href="/editorial-standards/">Editorial standards</a><a href="/contact/">Contact</a><a href="/feedback/">Send feedback</a><a href="/privacy-policy/">Privacy Policy</a><a href="/terms/">Terms of Service</a></nav>
</div></div><p class="lx2-copy">© LEXICA Scripts. All rights reserved.</p></footer><button type="button" class="lx-vc" id="lx-vc" hidden aria-expanded="false" aria-controls="lx-vc-more" data-show-from="{COUNTER_SHOW_FROM}"><span class="lx-vc-dot" aria-hidden="true"></span><span><b data-k="online">0</b> online</span><span class="lx-vc-sep" aria-hidden="true">·</span><span><b data-k="today">0</b> today</span></button><div class="lx-vc-panel" id="lx-vc-more" role="region" aria-label="Visitor counter" hidden><p><b data-k="online">0</b> <span data-pl="online|person|people">people</span> active on LEXICA in the last 3 minutes</p><p><b data-k="today">0</b> <span data-pl="today|visitor|visitors">visitors</span> today (the day starts at midnight, Korea time)</p><p><b data-k="total">0</b> <span data-pl="total|visit|visits">visits</span> in total since the counter started (each browser counts once a day)</p><p class="lx-vc-note"><a href="/privacy-policy/#visitor-counter">How the counter works</a></p></div>
<script src="/assets/site.js?v={V['site.js']}" defer></script>
{"<script>window.LEXICA_GA_IMMEDIATE=true</script>" if GA_IMMEDIATE else ""}<script src="/assets/analytics.js?v={V['analytics.js']}" defer></script>"""


def li(q):
    return f'<li><a href="{esc(q["path"])}">{esc(q["title"])}</a><time>{fmt_date(q["pub"])}</time></li>'


def card(p, with_cat=True):
    cat = primary(p)
    chip = ""
    if with_cat and cat:
        u, n, e, c = CATS.get(cat, (None, cat, "•", "#d8a84f"))
        chip = f'<span class="lx2-chip" style="--c:{c}">{e} {esc(n)}</span>'
    return (f'<a class="lx2-card" href="{esc(p["path"])}">{chip}<h3>{esc(p["title"])}</h3>'
            f'<p>{esc(p["excerpt"])}</p><span class="lx2-more">Read script →</span></a>')


def primary(p):
    for l in p["labels"]:
        if l in CATS:
            return l
    return p["labels"][0] if p["labels"] else None


def strip_article_ld(content):
    """Drop old hand-written Article/BlogPosting JSON-LD from post bodies (the builder emits one correct BlogPosting)."""
    def keep(m):
        try:
            j = json.loads(m.group(1))
        except ValueError:
            return m.group(0)
        objs = j if isinstance(j, list) else j.get("@graph", [j])
        types = {str(t) for o in objs if isinstance(o, dict) for t in (o.get("@type") if isinstance(o.get("@type"), list) else [o.get("@type")])}
        return "" if types & {"Article", "BlogPosting", "NewsArticle"} else m.group(0)
    return re.sub(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', keep, content, flags=re.S)


_MD_STRONG = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_MD_EM = re.compile(r"(?<![\w*])\*(?=[^\s*])([^*\n]{1,200}?)(?<=[^\s*])\*(?![\w*])")


def fix_markdown(content):
    """Turn leftover Markdown emphasis (*text*, **text**) in text nodes into <em>/<strong>."""
    parts = re.split(r"(<script\b.*?</script>|<style\b.*?</style>|<pre\b.*?</pre>|<code\b.*?</code>|<[^>]+>)", content, flags=re.S | re.I)
    for i in range(0, len(parts), 2):
        if "*" in parts[i]:
            parts[i] = _MD_EM.sub(r"<em>\1</em>", _MD_STRONG.sub(r"<strong>\1</strong>", parts[i]))
    return "".join(parts)


def strip_images(content):
    """Remove every image (and the wrappers left empty without it)."""
    c = re.sub(r"<a\b[^>]*>\s*(<img\b[^>]*>\s*)+</a>", "", content, flags=re.I)
    c = re.sub(r"<img\b[^>]*>", "", c, flags=re.I)
    # keep figures that hold text (figcaption, blockquote, paragraphs); drop only the ones left empty
    c = re.sub(r"<figure\b[^>]*>(?:\s|<figcaption\b[^>]*>\s*</figcaption>)*</figure>", "", c, flags=re.I)
    c = re.sub(r"<(div|p|span)\b[^>]*class=\"[^\"]*separator[^\"]*\"[^>]*>\s*</\1>", "", c, flags=re.I)
    c = re.sub(r"<p\b[^>]*>\s*(?:&nbsp;)?\s*</p>", "", c)
    return c


def fix_images(content, slug):
    if not IMAGES:
        return strip_images(content)
    content = re.sub(r'<img\b[^>]*\bsrc="([^"]+)"[^>]*>', lambda m: "" if m.group(1) in BROKEN_IMG else m.group(0), content)

    def rep(m):
        url = m.group(1)
        return m.group(0).replace(url, IMGMAP.get(url, url))
    content = re.sub(r'<img[^>]+src="([^"]+)"', rep, content)

    def lazy(m):
        tag = m.group(0)
        if "loading=" not in tag:
            tag = tag.replace("<img", '<img loading="lazy" decoding="async"', 1)
        return tag
    return re.sub(r"<img\b[^>]*>", lazy, content)


# ----------------------------------------------------------------- pages
AUTHOR_BOX = (f'<aside class="lx2-author" aria-label="About the author"><span class="lx2-author-mark" aria-hidden="true">{esc("".join(w[0] for w in AUTHOR_NAME.split()[-2:]).upper())}</span>'
              f'<div><h2>Written by <a href="{AUTHOR_URL}" rel="author">{esc(AUTHOR_NAME)}</a></h2><small>{esc(AUTHOR_ROLE)}</small><p>{esc(AUTHOR_BIO)} '
              f'<a href="{AUTHOR_URL}">About the author</a> · <a href="/editorial-standards/">Editorial standards</a> · '
              f'<a href="/feedback/?kind=bug">Report a mistake</a></p></div></aside>')


EXAMPLE_JUMP_WORDS = 120   # words between "In short" and the first sample lines before a jump link is worth it
JUMPS = [0]


def stack_tables(content):
    """Label each table cell with its column name so phones can show rows as small cards."""
    def one(t):
        t = t.group(0)
        h = re.search(r"<thead>(.*?)</thead>", t, re.S)
        if not h:
            return t
        heads = [text_of(x).strip() for x in re.findall(r"<th\b[^>]*>(.*?)</th>", h.group(1), re.S)]

        def row(r):
            i = [0]

            def cell(c):
                lab = heads[i[0]] if i[0] < len(heads) else ""
                i[0] += 1
                return f'<{c.group(1)} data-label="{esc(lab)}"' if lab and "data-label" not in c.group(0) else c.group(0)
            return re.sub(r"<(td|th)\b", cell, r.group(0))
        body = re.sub(r"<tbody>.*?</tbody>", lambda b: re.sub(r"<tr\b.*?</tr>", row, b.group(0), flags=re.S), t, flags=re.S)
        return body.replace("<table", '<table class="lx-stack"', 1) if 'class="' not in body.split(">", 1)[0] else body
    return re.sub(r"<table\b.*?</table>", one, content, flags=re.S)


def add_example_jump(content):
    """Add 'Jump to examples' under the In short box when the first sample lines sit deep in the post."""
    if "lx2-toc" in content or "lexica-excerpt" not in content:
        return content
    m = re.search(r'<p class="lexica-excerpt"[^>]*>.*?</p>', content, re.S)
    if not m:
        return content
    rest = content[m.end():]
    parts = re.split(r'(<h2\b[^>]*>.*?</h2>)', rest, flags=re.S)
    words = len(text_of(parts[0]).split())
    for i in range(1, len(parts), 2):
        sec = parts[i + 1] if i + 1 < len(parts) else ""
        if "<blockquote" in sec:
            if words < EXAMPLE_JUMP_WORDS:
                return content
            h = parts[i]
            idm = re.search(r'\bid="([^"]+)"', h)
            anchor = idm.group(1) if idm else "examples"
            if not idm:
                parts[i] = h.replace("<h2", '<h2 id="examples"', 1)
            JUMPS[0] += 1
            link = f'<p class="lx2-jump"><a href="#{anchor}">Jump to examples <span aria-hidden="true">↓</span></a></p>'
            return content[:m.end()] + link + "".join(parts)
        words += len(text_of(parts[i] + sec).split())
    return content


def build_post(p, posts_by_cat, all_posts, visuals):
    cat = primary(p)
    cu, cn, ce, cc = CATS.get(cat, ("/", cat or "Scripts", "•", "#d8a84f"))
    canon = SITE + p["path"]
    content = fix_markdown(strip_article_ld(fix_images(p["content"], p["path"])))
    msg_urls = set(load_json("message-title-urls.json", []))
    if SITE + p.get("old", p["path"]) in msg_urls:
        content = f"<h1 class='lx-message-title'>{esc(p['title'])}</h1>" + content
    for lab, cls in (("Wishes and Greetings", "lx-tone-wishes"), ("Text Messages", "lx-tone-texts")):
        if lab in p["labels"]:
            content = f"<span aria-hidden='true' class='lx-post-marker {cls}' hidden='hidden'></span>" + content
    if "<h1" not in content:
        content = f'<h1 class="lx2-title">{esc(p["title"])}</h1>' + content
    content = add_example_jump(stack_tables(content))
    visual = ""
    if IMAGES and canon in visuals and (VISUAL_BASE + p["id"] + ".webp") not in BROKEN_IMG:
        src = IMGMAP.get(VISUAL_BASE + p["id"] + ".webp", VISUAL_BASE + p["id"] + ".webp")
        visual = (f'<img class="lexica-script-visual" decoding="async" loading="lazy" alt="Illustrated example for {esc(p["title"])}" '
                  f'src="{esc(src)}" width="1120" height="664" '
                  'style="display:block;width:100%;max-width:620px;height:auto;margin:16px auto 22px;border-radius:14px">')
    if visual and '<div class="lx2-addon">' in content:
        content = content.replace('<div class="lx2-addon">', visual + '<div class="lx2-addon">', 1)
        visual = ""
    if p.get("merged"):
        visual = ""
    im = re.search(r'<img\b[^>]*\bsrc="([^"]+)"', content + visual)
    image = SITE + OG_IMAGE
    if im:
        image = im.group(1) if im.group(1).startswith("http") else SITE + im.group(1)
    words = len(text_of(p["content"]).split())
    mins = max(1, round(words / 220))
    crumbs = [("Home", SITE + "/"), (cn, SITE + cu), (p["title"], canon)]
    bc_html = ('<nav aria-label="Breadcrumb" class="lexica-breadcrumb"><ol>'
               f'<li><a href="/">Home</a></li><li><a href="{cu}">{esc(cn)}</a></li>'
               f'<li><span aria-current="page">{esc(p["title"])}</span></li></ol></nav>')
    upd = (f'<span class="lx2-updated">Updated <time datetime="{p["upd"][:10]}">{fmt_date(p["upd"])}</time></span>'
           if p.get("upd", "")[:10] > p["pub"][:10] and p.get("upd", "")[:4] >= "2026" and p["upd"][:10] >= "2026-12-01" else "")
    meta = (f'<div class="lx2-meta"><a class="lx2-chip" style="--c:{cc}" href="{cu}">{ce} {esc(cn)}</a>'
            f'<span class="lx2-byline">By <a href="{AUTHOR_URL}" rel="author">{esc(AUTHOR_NAME)}</a></span>'
            f'<time datetime="{p["pub"][:10]}">{fmt_date(p["pub"])}</time>{upd}<span>{mins} min read</span></div>')
    author = AUTHOR_BOX
    # related + prev/next
    mine = tokens(p["title"])
    cands = []
    for q in all_posts:
        if q is p:
            continue
        sc = len(mine & tokens(q["title"])) / (len(mine | tokens(q["title"])) or 1)
        if primary(q) == cat:
            sc += 0.15
        cands.append((sc, q["pub"], q))
    cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
    related = [q for _, _, q in cands[:4]]
    seq = posts_by_cat.get(cat, [])
    idx = seq.index(p) if p in seq else -1
    prev = seq[idx - 1] if idx > 0 else None
    nxt = seq[idx + 1] if 0 <= idx < len(seq) - 1 else None
    pn = ""
    if prev or nxt:
        pn = '<nav class="lx2-pn" aria-label="More in this topic">'
        pn += (f'<a href="{esc(prev["path"])}"><small>← Earlier in {esc(cn)}</small><span>{esc(prev["title"])}</span></a>' if prev else "<span></span>")
        pn += (f'<a class="r" href="{esc(nxt["path"])}"><small>Later in {esc(cn)} →</small><span>{esc(nxt["title"])}</span></a>' if nxt else "<span></span>")
        pn += "</nav>"
    after = (f'<section class="lx2-after"><h2>Related scripts</h2><div class="lx2-grid">{"".join(card(q) for q in related)}</div>'
             f'{pn}<p class="lx2-hub"><a href="{cu}">← {esc(cn)}: all {len(seq)} guides</a></p></section>')
    ld = [{"@context": "https://schema.org", "@type": "BlogPosting",
           "mainEntityOfPage": {"@type": "WebPage", "@id": canon}, "headline": p["title"],
           "description": p["excerpt"], "datePublished": p["pub"], "dateModified": p["upd"],
           "author": {"@type": "Person", "name": AUTHOR_NAME, "url": SITE + AUTHOR_URL},
           "publisher": {"@type": "Organization", "name": "LEXICA", "url": SITE + "/"},
           "isAccessibleForFree": True, **({"image": image} if image else {})},
          {"@context": "https://schema.org", "@type": "BreadcrumbList",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]}]
    faq = faq_jsonld(content, canon)
    if faq:
        ld.append(faq)
        FAQ_COUNT[0] += 1
    extra = f'<meta property="article:published_time" content="{p["pub"]}"><meta property="article:section" content="{esc(cn)}">'
    doc = head(seo_title(p["title"]), meta_desc(p["excerpt"]), canon, "article", extra, image=image, jsonld=ld)
    doc += header_html()
    doc += (f'<main id="main" class="main-grid lx2-main"><article class="post-wrapper" id="post-{p["id"]}">{bc_html}{meta}'
            f'<div class="post-body entry-content">{content}{visual}</div>{author}{after}</article></main>')
    doc += footer_html() + (f'<script src="/assets/post-visual.js?v={V["post-visual.js"]}" defer></script>' if IMAGES else "") + "</body></html>"
    write(p["path"], doc)


SITE_CONFIG = json.load(open(os.path.join(ROOT, "site.config.json"), encoding="utf8")) if os.path.exists(os.path.join(ROOT, "site.config.json")) else {}
# The visitor counter button appears only once today's visitors reach this number (counting always runs).
COUNTER_SHOW_FROM = max(0, int(SITE_CONFIG.get("visitorCounterShowFrom", 200)))

PRIVACY_COUNTER = ('<h2 id="visitor-counter">Visitor counter</h2><p>We count visits anonymously to see how many people read LEXICA. On days with at least ' + f'{COUNTER_SHOW_FROM:,}' + ' visitors, a small button at the bottom left of each page shows the "online now" and "visitors today" numbers, and the running total when you tap it. On quieter days the button stays hidden, but visits are still counted in the same anonymous way. When a page is open, your browser asks our server for the numbers about once a minute. The server turns your IP address and browser type, together with a random key that changes every day, into a one-way code, and counts each code once per day. We do not store IP addresses, set cookies or use local storage for this counter, the daily key is thrown away, and the codes are deleted after two days, so they cannot identify you or follow you from one day to the next. Search engine crawlers, automated browsers and speed tests are not counted.</p>')

PRIVACY_FEEDBACK = ('<h2 id="feedback-form">Feedback form</h2><p>When you send a message through our <a href="/feedback/">feedback form</a>, we store what you write, the type of feedback and topic you choose, the page address and any screenshot link you add, and your email address or name only if you choose to give one. We also store your browser type and the country your connection comes from, so we can understand and fix display problems. We do not store your IP address: to stop spam, the server turns it into a one-way code that is kept for one hour. Each message is also sent to the editor by email. We use feedback only to improve LEXICA and, if you left an email address, to reply to you. We never sell it or use it for marketing. To ask us to delete a message you sent, please <a href="/contact/">contact us</a>.</p>')

CONTACT_FEEDBACK = ('<h2 id="feedback">Quick feedback</h2><p>Spotted a mistake, a broken link or a script that doesn\'t sound right? Have an idea for a new guide? '
                    'Use the short feedback form. It takes less than a minute, and an email address is optional.</p>'
                    '<p><a class="lx2-btn" href="/feedback/">Send feedback</a></p>')

PRIVACY_CLARITY = ('<h2 id="microsoft-clarity">Microsoft Clarity</h2><p>We use Microsoft Clarity to see how visitors use LEXICA, for example where people tap, how far they scroll and where a page is confusing, so we can improve the design and content. Clarity and Microsoft Advertising collect usage data through first-party and third-party cookies and similar technologies, and may record anonymised sessions of how a page is used. Text you type into forms is masked. This data is used for site optimisation and, by Microsoft, for advertising and other purposes described in the <a href="https://privacy.microsoft.com/privacystatement" rel="nofollow noopener">Microsoft Privacy Statement</a>. Clarity starts only after you first scroll, tap or move the mouse on a page.</p>')

PAGE_MAP = {
    "/p/about-us.html": "/about/", "/p/contact-us.html": "/contact/", "/p/privacy-policy.html": "/privacy-policy/",
    "/p/terms-of-service.html": "/terms/", "/p/chathub.html": "/contact/", "/p/editorial-standards.html": "/editorial-standards/",
    "/p/wishes-and-greetings.html": "/messages/wishes-and-greetings/", "/p/text-messages.html": "/messages/text-messages/",
    "/p/llmstxt.html": "/llms.txt", "/p/about.html": "/about/",
    "/p/dating.html": "/dating/", "/p/digital.html": "/work/", "/p/networking.html": "/work/", "/p/social-life.html": "/social-life/",
    "/p/charisma.html": "/charisma/", "/p/self-growth.html": "/charisma/", "/p/psychology.html": "/psychology/", "/p/cultural.html": "/culture/",
}
NOINDEX_PAGES = set()
# Pages taken down for good: old address -> where visitors are sent instead (permanent 301).
RETIRED_PAGES = {"/p/chathub.html": "/contact/", "/chat-hub/": "/contact/", "/chat-hub": "/contact/"}


def build_page(p, seo):
    canon = SITE + p["path"]
    s = seo.get(SITE + p["old"], {})
    title = p.get("seo_title") or s.get("title") or seo_title(p["title"])
    desc = p.get("desc") or s.get("desc") or trim(text_of(p["content"]), 155) or BLOG_DESC
    ex = load_json("page-extras.json", {}).get(SITE + p["old"], {})
    content = fix_images(ex.get("collection") or p["content"], p["path"])
    if p["path"] == "/privacy-policy/":
        content += PRIVACY_COUNTER + PRIVACY_FEEDBACK + PRIVACY_CLARITY
    if p["path"] == "/contact/":
        content = content.replace("<h2>What you can write about</h2>", CONTACT_FEEDBACK + "<h2>What you can write about</h2>", 1) \
            if "<h2>What you can write about</h2>" in content else content + CONTACT_FEEDBACK
    parent = ("Message Templates", "/messages/") if p["path"].startswith("/messages/") else ("About", "/about/") if p["path"] == AUTHOR_URL else None
    crumbs = [("Home", "/")] + ([parent] if parent else []) + [(p["title"], p["path"])]
    bc = ('<nav aria-label="Breadcrumb" class="lexica-breadcrumb"><ol>' + "".join(
        f'<li><a href="{u}">{esc(n)}</a></li>' for n, u in crumbs[:-1]) + f'<li><span aria-current="page">{esc(p["title"])}</span></li></ol></nav>')
    ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(crumbs)]}]
    if p["path"] == AUTHOR_URL:
        ld.append({"@context": "https://schema.org", "@type": "ProfilePage", "url": canon, "dateModified": p["upd"],
                   "mainEntity": {"@type": "Person", "@id": canon + "#person", "name": AUTHOR_NAME, "url": canon,
                                  "jobTitle": "Founder and editor", "description": AUTHOR_BIO, "email": "mailto:" + CONTACT_EMAIL,
                                  "worksFor": {"@type": "Organization", "name": "LEXICA Scripts", "url": SITE + "/"},
                                  "knowsAbout": ["Interpersonal communication", "Conversation scripts", "Japanese language teaching",
                                                 "Cross-cultural communication", "Workplace communication"]}})
    extra_js = f'<script src="/assets/collection.js?v={V["collection.js"]}" defer></script>' if "lx-collection" in content else ""
    doc = head(title, desc, canon, "website", jsonld=ld, noindex=p["path"] in NOINDEX_PAGES)
    doc += header_html()
    doc += (f'<main id="main" class="main-grid lx2-main"><article class="post-wrapper page-wrapper" id="page-{p["id"]}">'
            f'{bc}<div class="post-body entry-content">{content}</div></article></main>')
    doc += footer_html() + extra_js + "</body></html>"
    write(p["path"], doc)


def post_li(q):
    return (f'<li><a href="{esc(q["path"])}">{esc(q["title"])}</a>'
            f'<span class="lx2-li-ex">{esc(trim(q["excerpt"], 120))}</span></li>')


def build_section(key, plist, all_posts):
    cfg = SECTIONS[key]
    path = f"/{key}/"
    canon = SITE + path
    src = os.path.join(ROOT, "content", "pillars", f"{key}.html")
    meta, body = {}, ""
    if os.path.exists(src):
        m = re.match(r"---\s*\n(.*?)\n---\s*\n(.*)", read(src), re.S)
        meta = {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in m.group(1).splitlines() if ":" in l)}
        body = m.group(2)
    title = meta.get("title") or cfg["name"]
    desc = meta.get("description") or cfg["desc"]
    used = set()
    plist = sorted(plist, key=lambda q: q["title"])

    def start(_):
        top = sorted(plist, key=lambda q: -q["w"])[:4]
        return f'<div class="lx2-grid lx2-start">{"".join(card(q, False) for q in top)}</div>'

    def lst(m):
        rx = m.group(1).strip()
        sel = [q for q in plist if q["path"] not in used and (rx == "rest" or re.search(rx, q["title"], re.I))]
        used.update(q["path"] for q in sel)
        return f'<ul class="lx2-list lx2-list-ex">{"".join(post_li(q) for q in sel)}</ul>' if sel else ""
    body = re.sub(r"<h2>", '<h2 id="guides">', body, count=1) if "<h2>" in body else body
    body = re.sub(r"<!--start-->", start, body)
    body = re.sub(r"<!--list:(.*?)-->", lst, body)
    rest = [q for q in plist if q["path"] not in used]
    if rest:
        body += (f'<h2 id="more">More {esc(cfg["short"])} guides</h2>'
                 f'<ul class="lx2-list lx2-list-ex">{"".join(post_li(q) for q in rest)}</ul>')
    crumbs = [("Home", SITE + "/"), (cfg["name"], canon)]
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "description": desc, "url": canon,
           "isPartOf": {"@type": "WebSite", "name": "LEXICA Scripts", "url": SITE + "/"},
           "mainEntity": {"@type": "ItemList", "numberOfItems": len(plist),
                          "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + q["path"], "name": q["title"]}
                                              for i, q in enumerate(plist)]}},
          {"@context": "https://schema.org", "@type": "BreadcrumbList",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]}]
    faq = faq_jsonld(body, canon)
    if faq:
        ld.append(faq)
    bc = (f'<nav aria-label="Breadcrumb" class="lexica-breadcrumb"><ol><li><a href="/">Home</a></li>'
          f'<li><span aria-current="page">{esc(cfg["name"])}</span></li></ol></nav>')
    hero = (f'<header class="lx2-pillar-hero" style="--c:{cfg["color"]}"><span class="lx2-chip" style="--c:{cfg["color"]}">{cfg["emoji"]} {len(plist)} guides</span>'
            f'<h1>{esc(title)}</h1><p class="lx2-pillar-desc">{esc(desc)}</p>'
            + ('<a class="lx2-browse" href="#guides">Browse guides <span aria-hidden="true">↓</span></a>' if 'id="guides"' in body else '')
            + '</header>')
    doc = head(seo_title(title), meta_desc(desc), canon, jsonld=ld)
    doc += header_html()
    doc += (f'<main id="main" class="main-grid lx2-main"><article class="post-wrapper page-wrapper lx2-pillar">{bc}{hero}'
            f'<div class="post-body entry-content">{body}</div>{AUTHOR_BOX}</article></main>')
    doc += footer_html() + "</body></html>"
    write(path, doc)
    return title


def listing(title, intro, canon, plist, crumb_label, noindex=False, kicker="LEXICA LIBRARY"):
    body = (f'<section class="label-seo-hero"><span class="tag-premium">{esc(kicker)}</span><h1>{esc(title)}</h1><p>{esc(intro)}</p></section>'
            f'<div class="lx2-grid">{"".join(card(q) for q in plist)}</div>')
    doc = head(f"{title} | LEXICA", intro, canon, noindex=noindex)
    doc += header_html() + f'<main id="main" class="main-grid lx2-main">{body}</main>' + footer_html() + "</body></html>"
    return doc


def apply_upgrades(items):
    """Expanded rewrites of existing posts: content/upgrades/*.html (front matter 'path' = old Blogger URL)."""
    d = os.path.join(ROOT, "content", "upgrades")
    if not os.path.isdir(d):
        return
    by_path = {p["path"]: p for p in items}
    for fn in sorted(os.listdir(d)):
        if not fn.endswith((".html", ".md")) or fn.startswith("_"):
            continue
        meta, body = read_front(os.path.join(d, fn))
        if meta is None or not meta.get("path"):
            SCHEDULE["errors"].append(f"content/upgrades/{fn}: needs a header with 'path:' (the old Blogger address)")
            continue
        p = by_path.get(meta["path"])
        if not p:
            SCHEDULE["errors"].append(f"content/upgrades/{fn}: no post has the address {meta['path']} (see tools/url-map.csv)")
            continue
        when = parse_when(meta.get("updated") or meta.get("updatedAt") or "2026-12-07T12:00")
        if not when:
            SCHEDULE["errors"].append(f"content/upgrades/{fn}: invalid 'updated' date")
            continue
        if is_true(meta.get("draft", "false")):
            SCHEDULE["drafts"].append((fn, meta.get("title") or p["title"]))
            continue
        if when > NOW:                       # scheduled rewrite: the old version stays online until then
            SCHEDULE["upgrades_scheduled"].append((when, fn, meta.get("title") or p["title"]))
            continue
        p["content"] = body_html(fn, body)
        p["title"] = meta.get("title", p["title"])
        p["excerpt"] = meta.get("excerpt") or meta.get("description") or None
        p["upd"] = iso(when)
        if meta.get("description"):
            p["desc"] = meta["description"]
        if meta.get("seo_title"):
            p["seo_title"] = meta["seo_title"]
        p["upgraded"] = True
        if meta.get("slug"):
            p["slug"] = meta["slug"]
        if meta.get("section"):
            if meta["section"] not in SECTIONS:
                raise SystemExit(f"{fn}: section '{meta['section']}' must be one of: {', '.join(SECTIONS)}")
            p["force_sec"] = meta["section"]
        p["redirect_from"] = [x.strip() for x in meta.get("redirect_from", "").split(",") if x.strip()]


def section_of(p):
    """Old Blogger label + title -> new section key (rules in src/pillars.json)."""
    cfg = SECTIONS_CFG
    if p.get("force_sec"):
        return p["force_sec"]
    if p["path"] in cfg.get("paths", {}):
        return cfg["paths"][p["path"]]
    for l in p["labels"]:
        if l in SECTIONS:          # new posts can name the section directly (labels: dating)
            return l
    label = next((l for l in p["labels"] if l in cfg["labels"]), p["labels"][0] if p["labels"] else "")
    for sec, rx in cfg.get("keywords", {}).get(label, []):
        if re.search(rx, p["title"]):
            return sec
    return cfg["labels"].get(label, "social-life")


def make_slug(title, limit=76):
    t = re.sub(r"\(.*?\)", " ", title)
    if ":" in t and not t.lower().startswith(("how ", "what ")):
        t = t.split(":")[0]
    t = t.replace("’", "").replace("'", "").replace("&", " and ").lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    if len(t) > limit:
        t = t[:limit].rsplit("-", 1)[0]
    words = t.split("-")
    while len(words) > 3 and words[-1] in {"a", "an", "the", "to", "of", "and", "or", "for", "in", "on", "at", "with", "your", "you"}:
        words.pop()
    return "-".join(words) or "guide"


def make_relinker(mapping):
    """Rewrite internal links that point at old Blogger URLs to the new URLs (keeps #fragments)."""
    pat = re.compile(r'(href=["\'])(?:%s)?(/[^"\'#?]*)([?#][^"\']*)?(["\'])' % re.escape(SITE))

    def fix(text):
        def rep(m):
            path = m.group(2)
            new = mapping.get(path) or mapping.get(unquote(path))
            if not new or new == path:
                return m.group(0)
            frag = m.group(3) or ""
            frag = frag[frag.index("#"):] if "#" in frag and "#" not in new else ""
            return f"{m.group(1)}{new}{frag}{m.group(4)}"
        return pat.sub(rep, text)
    return fix


FEEDBACK_KINDS = [("bug", "Mistake or problem"), ("idea", "Suggestion or topic idea"), ("praise", "Praise or something else")]
FEEDBACK_AREAS = ["A script or guide", "Site design or display", "Speed or loading", "Search or navigation", "Other"]


def build_feedback():
    """/feedback/ (reader form, posts to the Worker at /api/feedback) and /admin/feedback/ (admin page, password ADMIN_KEY)."""
    kinds = "".join(f'<label><input type="radio" name="kind" value="{k}"{" checked" if i == 0 else ""}> {esc(n)}</label>'
                    for i, (k, n) in enumerate(FEEDBACK_KINDS))
    areas = '<option value="">Choose (optional)</option>' + "".join(f'<option>{esc(a)}</option>' for a in FEEDBACK_AREAS)
    body = (
        '<main id="main" class="main-grid lx2-main"><section class="label-seo-hero lx-fb-wrap"><span class="tag-premium">FEEDBACK</span>'
        '<h1>Send feedback</h1><p>Found a mistake, a broken link or a script that doesn\'t sound right? Have an idea for a guide? '
        'Tell us here. The editor reads every message.</p>'
        '<form id="lx-fb" class="lx-fb" novalidate>'
        f'<fieldset><legend>What is it about?</legend><div class="lx-fb-kinds">{kinds}</div></fieldset>'
        '<label for="lx-fb-desc">Your feedback <span aria-hidden="true">*</span></label>'
        '<textarea id="lx-fb-desc" required maxlength="10000" rows="6" placeholder="What did you notice? Quote the line or describe the problem, or tell us your idea."></textarea>'
        '<label for="lx-fb-page">Page (optional)</label>'
        '<input id="lx-fb-page" type="url" maxlength="500" placeholder="https://www.lexicascripts.com/…" inputmode="url">'
        f'<label for="lx-fb-area">Topic (optional)</label><select id="lx-fb-area">{areas}</select>'
        '<label for="lx-fb-media">Screenshot link (optional)</label>'
        '<input id="lx-fb-media" type="url" maxlength="2000" placeholder="https://" inputmode="url">'
        '<label for="lx-fb-contact">Your email or name (optional, only if you\'d like a reply)</label>'
        '<input id="lx-fb-contact" type="text" maxlength="200" autocomplete="email">'
        '<div class="lx-fb-trap" aria-hidden="true"><label for="lx-fb-website">Website</label><input id="lx-fb-website" tabindex="-1" autocomplete="off"></div>'
        '<button type="submit" class="lx2-btn" id="lx-fb-send">Send feedback</button>'
        '<p id="lx-fb-result" class="lx-fb-msg" role="status" tabindex="-1" hidden></p>'
        '<p class="lx-fb-note">Please don\'t include passwords or other sensitive personal details. LEXICA can\'t offer counselling or crisis support. '
        'See how we handle feedback in our <a href="/privacy-policy/#feedback-form">Privacy Policy</a>, or <a href="/contact/">email us</a> instead.</p>'
        '</form></section></main>')
    doc = head("Send Feedback | LEXICA", "Report a mistake, a broken link or a script that doesn't sound right, or suggest a new LEXICA guide.",
               SITE + "/feedback/", noindex=True, ads=False)
    write("feedback/", doc + header_html() + body + footer_html()
          + f'<script src="/assets/feedback.js?v={V["feedback.js"]}" defer></script></body></html>')
    write("admin/feedback/", read(os.path.join(TPL, "feedback-admin.html")))


def main():
    global V
    # read every post first: if a published or scheduled post has an error, stop before touching public/
    # (on Cloudflare the build then fails and the live site keeps the previous version)
    items = parse_feed()
    items += load_live_posts({i["path"] for i in items})
    items += load_local_posts()
    apply_upgrades(items)
    for w in SCHEDULE["warnings"]:
        print("WARNING:", w)
    if SCHEDULE["errors"]:
        print("\nBUILD STOPPED – please fix:")
        for e in SCHEDULE["errors"]:
            print("  ERROR:", e)
        sys.exit(1)
    if os.path.exists(OUT):
        for name in os.listdir(OUT):
            if name in ("assets", "favicon.ico"):
                continue
            shutil.rmtree(os.path.join(OUT, name)) if os.path.isdir(os.path.join(OUT, name)) else os.remove(os.path.join(OUT, name))
    A = os.path.join(OUT, "assets")
    os.makedirs(A, exist_ok=True)
    bundle = []
    for n in ("legacy.css", "site.css", "theme.css"):
        css = re.sub(r"/\*.*?\*/", "", read(os.path.join(TPL, n)), flags=re.S)   # small minify: comments + whitespace
        css = re.sub(r"\s*([{};,>])\s*", r"\1", re.sub(r"\s+", " ", css)).replace(";}", "}")
        bundle.append(css.strip())
        if os.path.exists(os.path.join(A, n)):
            os.remove(os.path.join(A, n))
    with open(os.path.join(A, "lexica.css"), "w", encoding="utf8") as f:   # one stylesheet = one blocking request
        f.write("\n".join(bundle))
    for old in ("og-default.png",):
        if os.path.exists(os.path.join(A, old)):
            os.remove(os.path.join(A, old))
    for n in ("site.js", "analytics.js", "post-visual.js", "collection.js", "search.js", "feedback.js"):
        if n == "post-visual.js" and not IMAGES:
            if os.path.exists(os.path.join(A, n)):
                os.remove(os.path.join(A, n))
            continue
        shutil.copy(os.path.join(TPL, n), os.path.join(A, n))
    shutil.copy(os.path.join(TPL, "og-default.jpg"), os.path.join(A, "og-default.jpg"))
    if not IMAGES and os.path.isdir(os.path.join(A, "img")):
        shutil.rmtree(os.path.join(A, "img"))
    V.update({n: asset_ver(os.path.join(A, n)) for n in os.listdir(A) if n.endswith((".css", ".js"))})

    global RELINK
    seo = parse_theme_seo()
    visuals = parse_visual_posts()
    posts = [i for i in items if i["type"] == "POST"]
    pages = [i for i in items if i["type"] == "PAGE"] + load_local_pages()
    original_images = {p["path"]: p["content"] for p in items}

    def visual_img(p):
        if not IMAGES or SITE + p["path"] not in visuals:
            return ""
        src = IMGMAP.get(VISUAL_BASE + p["id"] + ".webp", VISUAL_BASE + p["id"] + ".webp")
        return (f'<img class="lexica-script-visual" decoding="async" loading="lazy" alt="Illustrated example for {esc(p["title"])}" '
                f'src="{esc(src)}" width="1120" height="664">')
    today = MERGE_DATE
    posts, redirects, merge_report = merge.apply(posts, os.path.join(TPL, "merge-plan.json"), visual_img, today)
    for p in items:
        p["excerpt"] = p.get("excerpt") or make_excerpt(p["content"])
    for p in posts:
        t = fix_caps(p["title"])
        if t != p["title"]:
            p["content"] = re.sub(r"(<h1\b[^>]*>)\s*%s\s*(</h1>)" % re.escape(esc(p["title"]).replace("&#x27;", "'")), lambda m: m.group(1) + esc(t) + m.group(2), p["content"], count=1)
            p["content"] = re.sub(r"(<h1\b[^>]*>)\s*%s\s*(</h1>)" % re.escape(p["title"]), lambda m: m.group(1) + esc(t) + m.group(2), p["content"], count=1)
            p["title"] = t
    for p in posts:  # one editorial headline: <h1>, <title>, cards and JSON-LD all use the same text
        p["title"] = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", re.sub(r"\s+", " ", p["title"]))).strip()
        m = re.search(r"(<h1\b[^>]*>)(.*?)(</h1>)", p["content"], re.S)
        if not m:
            continue
        h1 = re.sub(r"\s+", " ", text_of(m.group(2))).strip()
        if h1 == p["title"]:
            continue
        if re.match(r"(How|What|When|Why)\b", h1) and not re.match(r"(How|What|When|Why)\b", p["title"]):
            p["title"] = fix_caps(h1)
        p["content"] = p["content"][:m.start()] + m.group(1) + esc(p["title"]) + m.group(3) + p["content"][m.end():]
    # ---- new structure: every post gets a section and a clean URL /<section>/<slug>/
    global CATS
    CATS = {k: (f"/{k}/", v["name"], v["emoji"], v["color"]) for k, v in SECTIONS.items()}
    taken = set(CATS) | {"about", "contact", "privacy-policy", "terms", "chat-hub", "editorial-standards", "archive", "search", "assets", "messages", "api", "author", "feedback", "admin"}
    lock_file = os.path.join(TPL, "url-lock.json")
    lock = json.load(open(lock_file, encoding="utf8")) if os.path.exists(lock_file) else {"paths": {}}
    locked = lock["paths"]
    # moved: every clean URL that ever existed -> the post (its source key) that should now receive its visitors.
    # Kept forever, so a 301 survives later builds even after url-lock.json has been updated.
    history = lock.setdefault("moved", {})
    present = {p["path"] for p in posts}
    used_paths = {v for k, v in locked.items() if k in present}
    old_to_new = {}
    moved = {}
    for p in sorted(posts, key=lambda x: x["pub"]):
        p["old"] = p["path"]
        prev = locked.get(p["old"])
        if prev:
            lsec, lslug = prev.strip("/").split("/", 1)
            sec, slug = p.get("force_sec") or lsec, p.get("slug") or lslug
        else:
            sec, slug = section_of(p), p.get("slug") or make_slug(p["title"])
        path, n = f"/{sec}/{slug}/", 2
        while path != prev and path in used_paths:
            path, n = f"/{sec}/{slug}-{n}/", n + 1
        used_paths.add(path)
        if prev and prev != path:
            history[prev] = p["old"]                 # URL changed on purpose (slug:/section:) -> 301 from the old one, forever
        p["sec"], p["path"] = sec, path
        p["labels"] = [sec]
        locked[p["old"]] = path
        if not p.get("new"):
            old_to_new[p["old"]] = path
        for r in p.get("redirect_from", []):
            moved[r if r.startswith("/") else "/" + r] = path
    live = {p["path"] for p in posts}
    for key, old_clean in locked.items():            # posts that were merged or retired: their clean URL keeps working
        if key not in present and old_clean not in live:
            history.setdefault(old_clean, key)
    for a in list(moved):
        if a in live:
            del moved[a]
    for a in moved:                                   # follow chains a -> b -> c
        seen = {a}
        while moved[a] in moved and moved[a] not in seen:
            seen.add(moved[a])
            moved[a] = moved[moved[a]]
    lock["paths"] = dict(sorted(locked.items()))
    lock["moved"] = dict(sorted(history.items()))
    with open(lock_file, "w", encoding="utf8") as f:
        json.dump(lock, f, ensure_ascii=False, indent=1)
        f.write("\n")
    for old, dest in list(redirects.items()):          # merged posts: old URL -> new host URL + #section
        host_old, _, anc = dest.partition("#")
        redirects[old] = old_to_new[host_old] + ("#" + anc if anc else "")
    old_to_new.update(redirects)
    by_key = {q["old"]: q["path"] for q in posts}
    for old_clean, key in history.items():          # resolve the history against today's URLs (follows merges and retirements)
        target = by_key.get(key) or old_to_new.get(key) or (key if key in live else None)
        if target and old_clean not in live and target != old_clean:
            moved.setdefault(old_clean, target)
    old_to_new.update(moved)
    for p in pages:
        p["old"] = p["path"]
        p["path"] = PAGE_MAP.get(p["path"], p["path"])
        old_to_new[p["old"]] = p["path"]
    pages = [p for p in pages if p["old"] not in RETIRED_PAGES and p["path"].endswith("/") and p["path"].strip("/") not in SECTIONS]
    old_to_new.update(RETIRED_PAGES)
    for old, new in PAGE_MAP.items():
        old_to_new.setdefault(old, new)
    for label, sec in SECTIONS_CFG["labels"].items():
        for v in {label, quote(label)}:
            old_to_new[f"/search/label/{v}"] = f"/{sec}/"
            old_to_new[f"/search/label/{v}/"] = f"/{sec}/"
    for p in posts:
        ym = p["old"][:9]
        if re.match(r"/\d{4}/\d{2}/", ym):
            old_to_new[ym] = "/archive/"
            old_to_new[ym.rstrip("/")] = "/archive/"
    old_to_new.update({"/search": "/search/", "/feeds/posts/default": "/feed.xml", "/feeds/posts/summary": "/feed.xml"})
    RELINK = make_relinker(old_to_new)

    posts.sort(key=lambda x: x["pub"], reverse=True)
    for q in posts:
        q["w"] = len(text_of(q["content"]).split())
    by_cat = defaultdict(list)
    for p in sorted(posts, key=lambda x: x["pub"]):
        by_cat[p["sec"]].append(p)

    if os.environ.get("DUMP_POSTS"):        # developer aid: python3 tools/build.py with DUMP_POSTS=/tmp/posts.json
        json.dump([{k: q.get(k) for k in ("old", "path", "title", "sec", "w", "upgraded", "merged", "content")} for q in posts],
                  open(os.environ["DUMP_POSTS"], "w", encoding="utf8"), ensure_ascii=False)
    for p in posts:
        build_post(p, by_cat, posts, visuals)
    for p in pages:
        build_page(p, seo)
    sec_titles = {k: build_section(k, by_cat.get(k, []), posts) for k in SECTIONS}

    # ---- home
    feat, seen = [], set()
    for q in sorted(posts, key=lambda x: -x["w"]):
        if q["sec"] not in seen and q["sec"] != "messages":
            feat.append(q)
            seen.add(q["sec"])
    sec_cards = "".join(
        f'<a class="lx2-sec-card" href="/{k}/" style="--c:{v["color"]}"><span class="lx2-sec-emoji" aria-hidden="true">{v["emoji"]}</span>'
        f'<h3>{esc(v["name"])}</h3><p>{esc(v["desc"])}</p><span class="lx2-more">{len(by_cat.get(k, []))} guides →</span></a>'
        for k, v in SECTIONS.items())
    recent = [q for q in sorted(posts, key=lambda x: (x["upd"], x["pub"]), reverse=True) if q not in feat][:6]
    home = (f'<main id="main" class="lx2-home">'
            f'<section class="lx2-hero"><span class="lx2-chip">LEXICA SCRIPTS</span>'
            f'<h1>Communication scripts <span>for real life</span></h1>'
            f'<p>Practical wording for dating, work, friendships and difficult messages — with the psychology behind each line, so you can adapt it to sound like you.</p>'
            f'<form class="lx2-bigsearch" action="/search/" method="get" role="search"><label class="lx2-sr" for="hq">Search scripts</label>'
            f'<input id="hq" name="q" type="search" placeholder="Try: first date, say no, follow up" autocomplete="off"><button>Search</button></form></section>'
            f'<section class="lx2-home-sec"><h2>Start with a topic</h2><div class="lx2-sec-grid">{sec_cards}</div></section>'
            f'<section class="lx2-home-sec"><h2>In-depth guides</h2><p class="lx2-home-intro">Our most complete guides: the situation, the psychology, several scripts and how to practise them.</p>'
            f'<div class="lx2-grid">{"".join(card(q) for q in feat)}</div></section>'
            f'<section class="lx2-home-sec"><h2>Recently updated</h2><div class="lx2-grid">{"".join(card(q) for q in recent)}</div>'
            f'<p class="lx2-hub lx2-hub-btn"><a href="/archive/">Browse all {len(posts)} guides →</a></p></section>'
            f'<section class="lx2-home-sec lx2-how"><h2>How every LEXICA guide works</h2><ol class="lx2-steps">'
            f'<li><b>The situation</b><span>A specific moment you might actually face, and why it feels hard.</span></li>'
            f'<li><b>The psychology</b><span>What the other person is likely to hear, and why some wording lands better.</span></li>'
            f'<li><b>The script</b><span>Wording you can copy and adapt, often in more than one tone.</span></li>'
            f'<li><b>The practice</b><span>How to use it, when not to, and what to say next.</span></li></ol>'
            f'<p class="lx2-hub"><a href="/editorial-standards/">Read our editorial standards →</a></p></section></main>')
    home_ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "LEXICA Scripts", "url": SITE + "/",
                "potentialAction": {"@type": "SearchAction", "target": SITE + "/search/?q={search_term_string}",
                                    "query-input": "required name=search_term_string"}},
               {"@context": "https://schema.org", "@type": "Organization", "name": "LEXICA Scripts", "url": SITE + "/",
                "logo": SITE + OG_IMAGE, "email": CONTACT_EMAIL,
                "founder": {"@type": "Person", "name": AUTHOR_NAME, "url": SITE + AUTHOR_URL},
                "contactPoint": {"@type": "ContactPoint", "contactType": "editorial and corrections", "email": CONTACT_EMAIL,
                                 "url": SITE + "/contact/", "availableLanguage": ["English"]}}]
    write("index.html", head(BLOG_TITLE, BLOG_DESC, SITE + "/", jsonld=home_ld) + header_html() + home + footer_html() + "</body></html>")

    # ---- archive (by section) and search
    arch = "".join(
        f'<section class="lx2-after lx2-index" id="{k}" style="--c:{v["color"]}"><h2><span class="lx2-index-ic">{v["emoji"]}</span><a href="/{k}/">{esc(v["name"])}</a> <small>{len(by_cat.get(k, []))} guides</small>'
        f'</h2><ul class="lx2-list">{"".join(li(q) for q in sorted(by_cat.get(k, []), key=lambda x: x["title"]))}</ul>'
        f'<p class="lx2-top-row"><a class="lx2-top" href="#top">↑ Back to topics</a></p></section>'
        for k, v in SECTIONS.items())
    jumps = ('<nav class="lx2-jumps" id="top" aria-label="Jump to a topic">' + "".join(
        f'<a href="#{k}" style="--c:{v["color"]}">{v["emoji"]}<span>{esc(v["short"])}</span><small>{len(by_cat.get(k, []))}</small></a>'
        for k, v in SECTIONS.items()) + '</nav>')
    doc = head("All Guides | LEXICA", f"All {len(posts)} LEXICA guides in one list, grouped by topic: dating, work, social life, charisma, psychology, culture and message templates.", SITE + "/archive/") + header_html()
    doc += (f'<main id="main" class="main-grid lx2-main"><section class="label-seo-hero"><span class="tag-premium">ARCHIVE</span><h1>All guides</h1>'
            f'<p>{len(posts)} communication guides, grouped by topic. Pick a topic to jump to its list.</p>{jumps}</section>{arch}</main>') + footer_html() + "</body></html>"
    write("archive/", doc)
    doc = head("Search | LEXICA", "Search LEXICA scripts by situation.", SITE + "/search/", noindex=True, ads=False) + header_html()
    doc += ('<main id="main" class="main-grid lx2-main"><section class="label-seo-hero"><span class="tag-premium">SEARCH</span><h1>Search scripts</h1>'
            '<form class="lx2-bigsearch" action="/search/" method="get" role="search"><label class="lx2-sr" for="q">Search scripts</label><input id="q" name="q" type="search" placeholder="Try: first date, follow-up, boundary" autocomplete="off"><button>Search</button></form>'
            '<p id="lx2-status" role="status"></p></section><div id="lx2-results" class="lx2-grid"></div></main>')
    doc += footer_html() + f'<script src="/assets/search.js?v={V["search.js"]}" defer></script></body></html>'
    write("search/", doc)
    build_feedback()
    def search_terms(p):
        """Headings and frequent words, so search finds a guide by what it covers, not only by its title."""
        heads = " ".join(dict.fromkeys(text_of(x).strip() for x in re.findall(r"<h[23][^>]*>(.*?)</h[23]>", p["content"], re.S)))
        words = re.findall(r"[a-z][a-z'-]{2,}", text_of(p["content"]).lower())
        freq = collections.Counter(w.strip("'-") for w in words if w not in STOP and w not in SEARCH_SKIP)
        title = set(re.findall(r"[a-z]+", (p["title"] + " " + (p["excerpt"] or "")).lower()))
        keys = [w for w, n in freq.most_common(80) if n >= 2 and w not in title][:30]
        return trim(heads, 400), " ".join(keys)
    idx = []
    for p in posts:
        h, k = search_terms(p)
        idx.append({"t": p["title"], "u": p["path"], "e": p["excerpt"], "c": SECTIONS[p["sec"]]["short"], "d": p["pub"][:10], "h": h, "k": k})
    host_of = {p["path"]: p for p in posts}
    for old, dest in redirects.items():
        pth, _, anc = dest.partition("#")
        h = host_of.get(pth)
        m = anc and h and re.search(r'<section class="lx2-scn" id="%s"><h\d>(.*?)</h\d>(.*?)</section>' % re.escape(anc), h["content"], re.S)
        if m:
            idx.append({"t": html.unescape(m.group(1)), "u": dest, "e": trim(text_of(m.group(2)), 150),
                        "c": SECTIONS[h["sec"]]["short"], "d": h["pub"][:10], "in": h["title"]})
    idx += [{"t": v["name"], "u": f"/{k}/", "e": v["desc"], "c": "Topic", "d": ""} for k, v in SECTIONS.items()]
    write("search-index.json", json.dumps(idx, ensure_ascii=False, separators=(",", ":")))

    # ---- feed, sitemaps, robots, llms.txt, ads.txt, headers, redirects, 404
    feedp = sorted(posts, key=lambda x: x["pub"], reverse=True)[:50]
    ent = "".join(
        f"<entry><title>{esc(p['title'])}</title><link rel='alternate' href='{SITE}{p['path']}'/><id>{SITE}{p['path']}</id>"
        f"<published>{p['pub']}</published><updated>{p['upd']}</updated><summary>{esc(p['excerpt'])}</summary></entry>" for p in feedp)
    write("feed.xml", f"<?xml version='1.0' encoding='utf-8'?><feed xmlns='http://www.w3.org/2005/Atom'><title>LEXICA Scripts</title>"
                      f"<link href='{SITE}/'/><link rel='self' href='{SITE}/feed.xml'/><id>{SITE}/</id><updated>{max(p['upd'] for p in feedp)}</updated>"
                      f"<author><name>{esc(AUTHOR_NAME)}</name><uri>{SITE}{AUTHOR_URL}</uri></author>{ent}</feed>")

    def sm(urls):
        return ("<?xml version='1.0' encoding='UTF-8'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
                + "".join(f"<url><loc>{esc(u)}</loc><lastmod>{d[:10]}</lastmod></url>" for u, d in urls) + "</urlset>")
    newest = max(p["upd"] for p in posts)
    write("sitemap.xml", sm([(SITE + p["path"], p["upd"]) for p in sorted(posts, key=lambda x: x["path"])]))
    pg = [(SITE + "/", newest)] + [(f"{SITE}/{k}/", max([x["upd"] for x in by_cat.get(k, [])] or [newest])) for k in SECTIONS]
    pg += [(SITE + p["path"], p["upd"]) for p in pages if p["path"] not in NOINDEX_PAGES] + [(SITE + "/archive/", newest)]
    write("sitemap-pages.xml", sm(pg))
    write("robots.txt", "User-agent: *\nAllow: /\nDisallow: /search/?q=\nDisallow: /search?q=\nDisallow: /admin/\n\n"
                        f"Sitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/sitemap-pages.xml\n")
    sec_lines = "\n".join(f"- [{v['name']}]({SITE}/{k}/): {v['desc']} ({len(by_cat.get(k, []))} guides)" for k, v in SECTIONS.items())
    top = "\n".join(f"- [{q['title']}]({SITE}{q['path']})" for q in feat)
    write("llms.txt", f"""# LEXICA Scripts

> {BLOG_DESC}

LEXICA publishes English communication scripts for dating, work, social life and digital messages, with short explanations of the psychology behind them. Content is for general education, not clinical, legal or medical advice.

## Topics
{sec_lines}

## In-depth guides
{top}

## About
- [About LEXICA]({SITE}/about/)
- [Editorial standards]({SITE}/editorial-standards/)
- [Contact]({SITE}/contact/)
- [All guides]({SITE}/archive/)

## Optional
- [Sitemap (articles)]({SITE}/sitemap.xml)
- [Sitemap (pages)]({SITE}/sitemap-pages.xml)
- [Atom feed]({SITE}/feed.xml)
""")
    write("ads.txt", "google.com, pub-2769577563100568, DIRECT, f08c47fec0942fa0\n")
    write("_headers", "/llms.txt\n  Content-Type: text/plain; charset=utf-8\n"
                      "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n"
                      "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n"
                      "/admin/*\n  X-Robots-Tag: noindex, nofollow\n  Cache-Control: no-store\n  Referrer-Policy: no-referrer\n  X-Frame-Options: DENY\n")
    lines = [f"{o} {n} 301" for o, n in sorted(old_to_new.items()) if o != n and " " not in o]
    write("_redirects", "\n".join(lines) + "\n")
    nf = ('<section class="label-seo-hero" style="text-align:center"><span class="tag-premium">404</span><h1>Page not found</h1>'
          '<p>That page may have moved. Try search, or start from a topic.</p>'
          '<p class="lx2-nf-links"><a class="lx2-btn" href="/">Home</a><a class="lx2-btn lx2-btn-ghost" href="/search/">Search</a><a class="lx2-btn lx2-btn-ghost" href="/archive/">All guides</a></p></section>')
    write("404.html", head("Page not found | LEXICA", "Page not found", SITE + "/404.html", noindex=True, ads=False) + header_html()
          + f'<main id="main" class="main-grid lx2-main">{nf}</main>' + footer_html() + "</body></html>")

    # ---- reports
    with open(os.path.join(ROOT, "tools", "merge-report.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["URL cũ", "Tiêu đề cũ", "Nay nằm ở", "Tiêu đề bài đích", "Kiểu gộp"])
        for old, ot, host, ht, kind in merge_report:
            w.writerow([SITE + old, ot, SITE + old_to_new.get(old, ""), fix_caps(ht),
                        {"into": "Thêm vào bài dài", "cluster": "Gộp thành bài hướng dẫn", "cluster host": "Bài hướng dẫn mới", "retire": "Bài trùng, chuyển sang bài tốt hơn"}[kind]])
    with open(os.path.join(ROOT, "tools", "url-map.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["URL cũ (Blogger)", "URL mới", "Tiêu đề", "Chủ đề"])
        titles = {p["old"]: (p["title"], SECTIONS[p["sec"]]["name"]) for p in posts}
        for o in sorted(old_to_new):
            n = old_to_new[o]
            t, sname = titles.get(o, ("", ""))
            if not t and n.split("#")[0] in host_of:
                h = host_of[n.split("#")[0]]
                t, sname = "(đã gộp) " + h["title"], SECTIONS[h["sec"]]["name"]
            w.writerow([SITE + o, SITE + n, t, sname])
    write_schedule()
    print(f"jump-to-examples={JUMPS[0]} faq={FAQ_COUNT[0]} redirects={len(lines)} posts={len(posts)} pages={len(pages)} sections={ {k: len(v) for k, v in by_cat.items()} }")


def write_schedule():
    """next-publish.json tells the Worker's 15-minute check when to rebuild; POSTING-SCHEDULE.txt is for you."""
    future = sorted([(w, f, t) for w, f, t, _ in SCHEDULE["scheduled"]] + SCHEDULE["upgrades_scheduled"])
    nxt = future[0][0].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if future else None
    write("next-publish.json", json.dumps({"next": nxt}) + "\n")
    def kst(d):
        return d.astimezone(KST).strftime("%a, %b %d, %Y  %H:%M")
    lines = ["LEXICA SCRIPTS – POSTING SCHEDULE (Korea time)",
             f"Made by tools/build.py on {kst(NOW)}. It is rewritten on every build.", ""]
    lines.append(f"Scheduled new posts: {len(SCHEDULE['scheduled'])}")
    for w, f, t, sec in sorted(SCHEDULE["scheduled"]):
        lines.append(f"  {kst(w)}  [{sec}]  {t}\n      content/posts/{f}")
    lines.append(f"\nScheduled rewrites / updates: {len(SCHEDULE['upgrades_scheduled'])}")
    for w, f, t in sorted(SCHEDULE["upgrades_scheduled"]):
        lines.append(f"  {kst(w)}  {t}\n      {f}")
    lines.append(f"\nDrafts (never shown until draft: false): {len(SCHEDULE['drafts'])}")
    for f, t in SCHEDULE["drafts"]:
        lines.append(f"  {t or '(no title)'}  –  {f}")
    with open(os.path.join(ROOT, "POSTING-SCHEDULE.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"Posts: {SCHEDULE['published']} new post(s) published, {len(SCHEDULE['drafts'])} draft(s), "
          f"{len(SCHEDULE['scheduled'])} scheduled, {len(SCHEDULE['upgrades_scheduled'])} scheduled rewrite(s)"
          + (f"; next at {kst(future[0][0])} Korea time" if future else ""))


if __name__ == "__main__":
    main()
