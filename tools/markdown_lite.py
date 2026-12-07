"""Small Markdown -> HTML converter for LEXICA posts (standard library only).

Supported:
  # Heading 1   ## Heading 2   ### Heading 3   #### Heading 4
  paragraphs (separated by a blank line)
  - bullet list / * bullet list        1. numbered list
  > script line (one blockquote; each quote gets a Copy button on the site)
  | table | rows |   (first row = header, second row = |---|---|)
  ---  (horizontal line)
  **bold**  *italic*  `code`  [link text](/work/some-post/)
  Lines that start with an HTML tag are kept as they are.
"""
import html
import re

_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)")
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_ITAL = re.compile(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])|(?<![\w_])_(?=\S)([^_\n]+?)(?<=\S)_(?![\w_])")
_CODE = re.compile(r"`([^`]+)`")


def inline(text):
    codes = []

    def keep_code(m):
        codes.append("<code>" + html.escape(m.group(1), quote=False) + "</code>")
        return f"\x00{len(codes) - 1}\x00"

    t = _CODE.sub(keep_code, text)
    t = html.escape(t, quote=False)

    def link(m):
        label, url, title = m.group(1), m.group(2), m.group(3)
        url = html.escape(html.unescape(url), quote=True)
        if url.lower().startswith(("javascript:", "data:", "vbscript:")):
            return label
        ext = url.startswith(("http://", "https://")) and "lexicascripts.com" not in url
        attrs = f' href="{url}"' + (f' title="{html.escape(title)}"' if title else "") + (' rel="noopener"' if ext else "")
        return f"<a{attrs}>{label}</a>"

    t = _LINK.sub(link, t)
    t = _BOLD.sub(r"<strong>\1</strong>", t)
    t = _ITAL.sub(lambda m: f"<em>{m.group(1) or m.group(2)}</em>", t)
    return re.sub("\x00(\\d+)\x00", lambda m: codes[int(m.group(1))], t)


def _cells(row):
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|"):
        row = row[:-1]
    return [c.strip() for c in row.split("|")]


def to_html(md):
    lines = md.replace("\r\n", "\n").replace("\t", "    ").split("\n")
    out, i, n = [], 0, len(lines)
    para = []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(s.strip() for s in para)) + "</p>")
            para.clear()

    while i < n:
        line = lines[i]
        s = line.strip()
        if not s:
            flush(); i += 1; continue
        m = re.match(r"(#{1,4})\s+(.*?)\s*#*$", s)
        if m:
            flush()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            i += 1; continue
        if re.fullmatch(r"(-\s*){3,}|(\*\s*){3,}", s):
            flush(); out.append("<hr>"); i += 1; continue
        if s.startswith("<"):
            flush()
            block = []
            while i < n and lines[i].strip():
                block.append(lines[i]); i += 1
            out.append("\n".join(block))
            continue
        if s.startswith(">"):
            flush()
            q = []
            while i < n and lines[i].strip().startswith(">"):
                q.append(lines[i].strip()[1:].strip()); i += 1
            parts = [inline(x) for x in " ".join(q).split("  ") if x.strip()] or [""]
            out.append("<blockquote>" + "<br>".join(parts) + "</blockquote>")
            continue
        if re.match(r"[-*+]\s+", s) or re.match(r"\d+[.)]\s+", s):
            flush()
            ordered = bool(re.match(r"\d+[.)]\s+", s))
            pat = r"\d+[.)]\s+" if ordered else r"[-*+]\s+"
            items = []
            while i < n and lines[i].strip():
                t = lines[i].strip()
                if re.match(pat, t):
                    items.append(re.sub("^" + pat, "", t))
                elif items:
                    items[-1] += " " + t
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
            continue
        if s.startswith("|") and i + 1 < n and re.fullmatch(r"\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?", lines[i + 1].strip()):
            flush()
            head = _cells(s)
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(_cells(lines[i])); i += 1
            th = "".join(f"<th>{inline(c)}</th>" for c in head)
            body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows)
            out.append(f'<div class="lx2-table"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')
            continue
        para.append(line)
        i += 1
    flush()
    return "\n".join(out)
