#!/usr/bin/env python3
"""One-off: pull the SEO titles/descriptions and illustration-injection URL lists out of the old Blogger theme."""
import html, json, re, sys
theme = sys.argv[1]
t = html.unescape(open(theme, encoding="utf8").read())
head = re.findall(r'<script[^>]*>(.*?)</script>', t, re.S)[0]
seo = {}
for url, title in re.findall(r'canonicalUrl == "([^"]+)"\'/?>\s*<title>(.*?)</title>', head, re.S):
    seo.setdefault(url, {})["title"] = title.strip()
for url, desc in re.findall(r'canonicalUrl == "([^"]+)"\'/?>\s*(?:<title>.*?</title>\s*)?<meta content=\'([^\']+)\' name=\'description\'', head, re.S):
    seo.setdefault(url, {})["desc"] = desc.strip()
vis = []
for m in re.finditer(r"canonicalUrl in \{(.*?)\}'>\s*<img class='lexica-script-visual'", t, re.S):
    vis += re.findall(r'"(https://[^"]+)"', m.group(1))
json.dump(seo, open("src/theme-seo.json", "w"), indent=1, ensure_ascii=False)
json.dump(sorted(set(vis)), open("src/visual-urls.json", "w"), indent=1)
print(len(seo), "seo entries;", len(set(vis)), "illustrated posts")

# ---- blocks the theme injected around page/post bodies (not stored in the Blogger posts themselves)
b = t[t.find("</header>"):]
b = re.sub(r"<style.*?</style>", "", b, flags=re.S)
b = re.sub(r"<script.*?</script>", "", b, flags=re.S)
SITE = "https://www.lexicascripts.com"
clean = lambda x: re.sub(r"</?b:[^>]*>", "", x).strip()
extras = {}
for name, path, end in [("Wishes and Greetings", "/p/wishes-and-greetings.html", "<b:elseif"), ("Text Messages", "/p/text-messages.html", "<b:else/>")]:
    i = b.find("<section aria-label='%s' class='lx-collection" % name)
    j = b.find(end, i)
    extras.setdefault(SITE + path, {})["collection"] = clean(b[i:j])
for key, marker in [("more_guides", "lexica-more-guides-title"), ("topic_guides", "lexica-topic-guides-title")]:
    for m in re.finditer(r"canonicalUrl == \"([^\"]+)\"'/?>\s*(<section aria-labelledby='%s'.*?</section>)" % marker, b, re.S):
        extras.setdefault(m.group(1), {})[key] = clean(m.group(2))
for m in re.finditer(r"canonicalUrl == \"([^\"]+)\"'/?>\s*(<nav aria-label='Breadcrumb'.*?</nav>)", b, re.S):
    extras.setdefault(m.group(1), {})["breadcrumb"] = clean(m.group(2))
json.dump(extras, open("src/page-extras.json", "w"), indent=1, ensure_ascii=False)
mt = re.search(r"isPost and data:blog.canonicalUrl in \{(.*?)\}'><h1 class='lx-message-title'>", b, re.S)
msg = re.findall(r'"(https://[^"]+)"', mt.group(1)) if mt else []
json.dump(msg, open("src/message-title-urls.json", "w"), indent=1)
print({k: sorted(v) for k, v in extras.items()})
print(len(msg), "posts with lx-message-title;", "expr: leftovers:", sum("expr:" in json.dumps(v) for v in extras.values()))
