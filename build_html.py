# -*- coding: utf-8 -*-
"""Build a single-file, self-contained HTML study guide from docs/*.md."""
import os, re, html, json, glob
import texrender

BASE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(BASE, "docs")
OUT = os.path.join(BASE, "流体输配管网_第4版_全知识点学习资料.html")

def inline(s):
    s = html.escape(s, quote=False)
    # inline code
    s = re.sub(r"`([^`]+)`", lambda m: f'<code>{m.group(1)}</code>', s)
    # math $...$
    s = re.sub(r"\$([^$]+)\$", lambda m: '<span class="math">' + texrender.render_inline(m.group(1)) + '</span>', s)
    # highlight ==...==
    s = re.sub(r"==([^=]+)==", lambda m: f'<mark>{m.group(1)}</mark>', s)
    # bold / italic
    s = re.sub(r"\*\*([^*]+)\*\*", lambda m: f'<strong>{m.group(1)}</strong>', s)
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", lambda m: f'<em>{m.group(1)}</em>', s)
    # images then links
    s = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", lambda m: f'<img class="inline-img" src="{m.group(2).replace("../images/", "images/")}" alt="{m.group(1)}">', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', s)
    return s

def md_to_html(md, slug_prefix=""):
    lines = md.splitlines()
    out = []
    i = 0
    n = len(lines)
    headings = []
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1; continue
        # fenced code / formula block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1
            cls = "formula" if lang in ("math", "formula", "") else "code"
            out.append(f'<pre class="{cls}"><code>{html.escape(chr(10).join(buf))}</code></pre>')
            continue
        # headings
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            lvl = len(m.group(1)); text = m.group(2).strip()
            slug = slug_prefix + "h" + str(len(headings) + 1)
            headings.append((lvl, text, slug))
            out.append(f'<h{lvl} id="{slug}">{inline(text)}</h{lvl}>')
            i += 1; continue
        # display math $$ ... $$
        if stripped.startswith("$$"):
            buf = [stripped]
            i += 1
            while not (buf[-1].rstrip().endswith("$$") and (len(buf) > 1 or buf[0].count("$$") >= 2)) and i < n:
                buf.append(lines[i].strip()); i += 1
            tex = "\n".join(buf)
            out.append('<div class="math-block">' + texrender.render(tex, escape=True, display=True) + '</div>')
            continue
        # standalone image line
        im = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if im:
            alt, src = im.group(1), im.group(2).replace("../images/", "images/")
            cap = f'<figcaption>{inline(alt)}</figcaption>' if alt else ""
            out.append(f'<figure class="fig"><img src="{src}" alt="{html.escape(alt, quote=True)}" loading="lazy">{cap}</figure>')
            i += 1; continue
        # hr
        if re.match(r"^-{3,}\s*$", stripped):
            out.append('<hr>'); i += 1; continue
        # table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i+1].strip()):
            header = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th = "".join(f"<th>{inline(c)}</th>" for c in header)
            body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows)
            out.append(f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')
            continue
        # blockquote
        if stripped.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip()); i += 1
            out.append('<blockquote>' + "<br>".join(inline(x) for x in buf) + '</blockquote>')
            continue
        # lists
        if re.match(r"^\s*([-*+]|\d+\.)\s+", line):
            ordered = bool(re.match(r"^\s*\d+\.\s+", line))
            tag = "ol" if ordered else "ul"
            items = []
            while i < n and re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*+]|\d+\.)\s+", "", lines[i]))
                i += 1
            out.append(f'<{tag}>' + "".join(f"<li>{inline(x)}</li>" for x in items) + f'</{tag}>')
            continue
        # paragraph
        buf = [stripped]; i += 1
        while i < n and lines[i].strip() and not re.match(r"^(#{1,4}\s|\||>|```|\$\$|\s*([-*+]|\d+\.)\s+|-{3,}\s*$)", lines[i]):
            buf.append(lines[i].strip()); i += 1
        out.append("<p>" + "<br>".join(inline(x) for x in buf) + "</p>")
    return "\n".join(out), headings

files = sorted(glob.glob(os.path.join(DOCS, "*.md")))
sections = []
all_toc = []
for idx, fp in enumerate(files):
    name = os.path.basename(fp)[:-3]
    md = open(fp, encoding="utf-8").read()
    body, hs = md_to_html(md, slug_prefix=f"s{idx}-")
    sections.append((name, body))
    # only top-level chapters in sidebar to keep compact; add subitems for first 2 levels
    all_toc.append((f"s{idx}", name, [(lvl, text, slug) for lvl, text, slug in hs]))

nav_html = []
for sid, name, hs in all_toc:
    sub = "".join(
        f'<a class="sub" href="#{slug}" data-text="{html.escape(text, quote=True)}">'
        + ("&nbsp;&nbsp;" if lvl >= 3 else "") + inline(text) + "</a>"
        for lvl, text, slug in hs if lvl in (2, 3)
    )
    nav_html.append(f'<div class="nav-group"><a class="nav-title" href="#{sid}">{inline(name)}</a><div class="nav-subs">{sub}</div></div>')

content_html = []
for (name, body), (sid, _, _) in zip(sections, all_toc):
    content_html.append(f'<section class="chapter" id="{sid}"><div class="chapter-banner">{inline(name)}</div>{body}</section>')

page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>流体输配管网 第4版 · 全知识点学习资料</title>
<style>
:root{{--bg:#f7f8fa;--panel:#fff;--ink:#1f2937;--muted:#6b7280;--line:#e5e7eb;--accent:#1d4ed8;--accent-bg:#eff6ff;--mark:#fef3c7;--code:#f3f4f6;--shadow:0 1px 3px rgba(15,23,42,.06)}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;line-height:1.75;font-size:15px}}
#layout{{display:flex;min-height:100vh}}
#sidebar{{width:300px;flex:none;background:var(--panel);border-right:1px solid var(--line);position:sticky;top:0;height:100vh;overflow-y:auto;padding:20px 14px}}
.brand{{font-weight:700;font-size:17px;color:var(--accent);padding:4px 8px 12px;border-bottom:1px solid var(--line);margin-bottom:12px}}
.brand small{{display:block;font-weight:400;color:var(--muted);font-size:12px;margin-top:4px}}
#search{{width:100%;padding:9px 12px;border:1px solid var(--line);border-radius:8px;font-size:13px;outline:none;margin-bottom:14px;background:#fafbfc}}
#search:focus{{border-color:var(--accent);background:#fff}}
.nav-group{{margin-bottom:10px}}
.nav-title{{display:block;padding:7px 9px;font-weight:600;font-size:13.5px;color:var(--ink);text-decoration:none;border-radius:6px}}
.nav-title:hover{{background:var(--accent-bg);color:var(--accent)}}
.nav-subs{{display:flex;flex-direction:column}}
.nav-subs a{{display:block;padding:3px 9px 3px 18px;font-size:12.5px;color:var(--muted);text-decoration:none;border-left:2px solid transparent;line-height:1.5}}
.nav-subs a:hover,.nav-subs a.active{{color:var(--accent);border-left-color:var(--accent);background:var(--accent-bg)}}
#main{{flex:1;min-width:0;padding:0 40px 80px;max-width:1080px;margin:0 auto}}
.chapter{{background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:var(--shadow);padding:32px 42px;margin:28px 0}}
.chapter-banner{{font-size:13px;letter-spacing:.04em;color:var(--accent);font-weight:700;border-bottom:2px solid var(--accent);padding-bottom:10px;margin-bottom:24px}}
h1{{font-size:26px;margin:10px 0 18px;color:#111827}}
h2{{font-size:20px;margin:32px 0 12px;padding-left:12px;border-left:4px solid var(--accent);color:#111827}}
h3{{font-size:16.5px;margin:24px 0 10px;color:#1e3a8a}}
h4{{font-size:15px;margin:18px 0 8px;color:#374151}}
p{{margin:9px 0}}
ul,ol{{margin:8px 0 12px;padding-left:24px}}
li{{margin:4px 0}}
strong{{color:#111827}}
mark{{background:var(--mark);padding:0 3px;border-radius:3px}}
code{{font-family:"Cascadia Code",Consolas,monospace;background:var(--code);padding:1px 5px;border-radius:4px;font-size:0.9em}}
.math{{font-family:"Cambria Math","Times New Roman",serif;padding:0 1px}}
.math-block{{font-family:"Cambria Math","Times New Roman",serif;font-size:16px;line-height:2.2;background:#fbfcfe;border:1px solid var(--line);border-left:3px solid var(--accent);border-radius:8px;padding:12px 18px;margin:12px 0;overflow-x:auto}}
.frac{{display:inline-block;vertical-align:middle;text-align:center;margin:0 .15em;line-height:1.25}}
.frac .num{{display:block;border-bottom:1px solid currentColor;padding:0 .3em}}
.frac .den{{display:block;padding:0 .3em}}
.sqrt .rad{{border-top:1px solid currentColor;padding:0 .12em}}
.bar{{text-decoration:overline}}
.underline{{text-decoration:underline}}
.tex-text{{font-style:normal}}
.tex-op{{font-style:normal;margin:0 .08em}}
sup,sub{{font-size:.72em;line-height:0}}
.cases{{display:inline-flex;align-items:center;vertical-align:middle}}
.cases .brace{{font-size:2.4em;line-height:1;font-weight:300;margin-right:.1em}}
.cases-body{{display:inline-flex;flex-direction:column;gap:2px;text-align:left}}
.case-row{{display:flex;gap:1.2em}}
.case-cell:first-child{{min-width:1.4em}}
.matrix{{display:inline-flex;align-items:center;vertical-align:middle}}
.matrix .m-open,.matrix .m-close{{font-size:2.2em;line-height:1;font-weight:300}}
.m-body{{display:inline-flex;flex-direction:column;gap:2px;padding:0 .2em;text-align:center}}
.matrix-row{{display:flex;gap:1em;justify-content:center}}
.math{{font-family:"Cambria Math","Times New Roman",serif;font-style:italic;background:#f8fafc;padding:0 2px}}
pre{{background:#f8fafc;border:1px solid var(--line);border-left:3px solid var(--accent);border-radius:8px;padding:14px 18px;overflow-x:auto;margin:14px 0}}
pre.formula{{font-family:"Cambria Math","Times New Roman",serif;font-size:15.5px;line-height:1.9;background:#fbfcfe}}
pre code{{background:none;padding:0;font-size:inherit}}
.table-wrap{{overflow-x:auto;margin:14px 0}}
table{{border-collapse:collapse;width:100%;font-size:13.5px}}
th,td{{border:1px solid var(--line);padding:8px 11px;text-align:left;vertical-align:top}}
th{{background:var(--accent-bg);color:#1e3a8a;font-weight:600;white-space:nowrap}}
tr:nth-child(even) td{{background:#fafbfc}}
blockquote{{margin:14px 0;padding:10px 16px;background:#fffbeb;border-left:4px solid #f59e0b;border-radius:0 6px 6px 0;color:#78350f;font-size:14px}}
.fig{{margin:18px 0;padding:12px;border:1px solid var(--line);border-radius:8px;background:#fff;text-align:center}}
.fig img{{max-width:100%;height:auto;display:block;margin:0 auto;border-radius:4px}}
.fig figcaption{{font-size:13px;color:var(--muted);margin-top:8px}}
.inline-img{{max-width:100%;height:auto;vertical-align:middle}}
hr{{border:none;border-top:1px solid var(--line);margin:26px 0}}
a{{color:var(--accent)}}
.hidden{{display:none!important}}
::-webkit-scrollbar{{width:8px;height:8px}}
::-webkit-scrollbar-thumb{{background:#d1d5db;border-radius:4px}}
@media(max-width:900px){{#layout{{display:block}}#sidebar{{position:static;width:auto;height:auto;max-height:300px;border-right:none;border-bottom:1px solid var(--line)}}#main{{padding:0 14px 40px}}.chapter{{padding:20px 16px}}}}
@media print{{#sidebar{{display:none}}#main{{padding:0;max-width:none}}.chapter{{break-before:page;box-shadow:none;border:none;margin:0;padding:0}}}}
</style>
</head>
<body>
<div id="layout">
<aside id="sidebar">
<div class="brand">流体输配管网 · 第4版<small>付祥钊、肖益民主编 ｜ 全知识点学习资料</small></div>
<input id="search" placeholder="搜索知识点 / 公式 / 章节…" autocomplete="off">
<nav id="nav">{''.join(nav_html)}</nav>
</aside>
<main id="main">
{''.join(content_html)}
</main>
</div>
<script>
const search=document.getElementById('search');
search.addEventListener('input',()=>{{
  const q=search.value.trim().toLowerCase();
  document.querySelectorAll('#nav .nav-group').forEach(g=>{{
    let any=false;
    g.querySelectorAll('a').forEach(a=>{{
      const t=(a.getAttribute('data-text')||a.textContent||'').toLowerCase();
      const hit=!q||t.includes(q);
      a.classList.toggle('hidden',!hit);
      if(a.classList.contains('sub')&&hit)any=true;
    }});
    g.classList.toggle('hidden',!!q&&!any&&!(g.querySelector('.nav-title').textContent.toLowerCase().includes(q)));
  }});
}});
// scroll spy for subs
const links=[...document.querySelectorAll('#nav a.sub')];
const obs=new IntersectionObserver(es=>{{
  es.forEach(e=>{{if(e.isIntersecting){{
    links.forEach(a=>a.classList.toggle('active',a.getAttribute('href')==='#'+e.target.id));
  }}}});
}},{{rootMargin:'-15% 0px -75% 0px'}});
document.querySelectorAll('h2[id],h3[id]').forEach(h=>obs.observe(h));
</script>
</body>
</html>
"""
open(OUT, "w", encoding="utf-8").write(page)
print("WROTE", OUT, len(page), "chars,", len(files), "docs")
