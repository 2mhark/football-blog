#!/usr/bin/env python3
"""Static, SEO-friendly football blog generator. Run: python build.py"""
import datetime as dt
import json
import re
import shutil
import sys
from email.utils import format_datetime
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import markdown

ROOT = Path(__file__).parent
OUT = ROOT / "public"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
BASE = CFG["base_url"].rstrip("/")
PREFIX = urlsplit(BASE).path  # supports hosting in a sub-folder


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def url(path):
    return PREFIX + path


def read_doc(path):
    """Read a Markdown file with 'key: value' front matter between --- lines."""
    raw = path.read_text(encoding="utf-8-sig")
    match = re.match(r"---\s*\n(.*?)\n---\s*\n(.*)", raw, re.S)
    if not match:
        sys.exit(f"{path.name}: missing front matter")
    meta = {}
    for line in match[1].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    for key in ("title", "description"):
        if not meta.get(key):
            sys.exit(f"{path.name}: '{key}' is required")
    md = markdown.Markdown(extensions=["extra", "toc", "sane_lists"])
    meta["html"] = md.convert(match[2])
    meta["slug"] = meta.get("slug") or slugify(path.stem)
    meta["words"] = len(match[2].split())
    return meta


def load_posts():
    posts = []
    for path in sorted((ROOT / "content/posts").glob("*.md")):
        post = read_doc(path)
        if post.get("draft", "").lower() == "true":
            continue
        try:
            post["date"] = dt.date.fromisoformat(post["date"])
            post["updated"] = dt.date.fromisoformat(post.get("updated") or post["date"].isoformat())
        except (KeyError, ValueError):
            sys.exit(f"{path.name}: dates must look like 2026-12-17")
        post["category"] = post.get("category") or "News"
        post["path"] = f"/posts/{post['slug']}/"
        if len(post["title"]) > 60:
            print(f"SEO warning: {path.name} title is over 60 characters")
        if not 70 <= len(post["description"]) <= 160:
            print(f"SEO warning: {path.name} description should be 70-160 characters")
        posts.append(post)
    slugs = [p["slug"] for p in posts]
    if len(slugs) != len(set(slugs)):
        sys.exit("Two posts share the same slug")
    return sorted(posts, key=lambda p: p["date"], reverse=True)


def json_ld(data):
    return '<script type="application/ld+json">' + json.dumps(data).replace("<", "\\u003c") + "</script>"


def crumbs(items):
    """items: list of (name, path). Returns visible breadcrumbs and matching schema."""
    links = []
    for i, (name, path) in enumerate(items):
        if i == len(items) - 1:
            links.append(f'<li aria-current="page">{escape(name)}</li>')
        else:
            links.append(f'<li><a href="{url(path)}">{escape(name)}</a></li>')
    schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + p}
            for i, (n, p) in enumerate(items)
        ],
    }
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{"".join(links)}</ol></nav>', json_ld(schema)


def page(path, title, description, body, categories, schema="", og_type="website",
         image="/og-default.png", noindex=False, extra_head=""):
    name = CFG["site_name"]
    full_title = f"{name} | {CFG['tagline']}" if path == "/" else f"{title} | {name}"
    canonical = BASE + path
    image_url = image if image.startswith("http") else BASE + image
    nav = "".join(f'<a href="{url(f"/category/{slugify(c)}/")}">{escape(c)}</a>' for c in categories)
    robots = "noindex,follow" if noindex else "index,follow,max-image-preview:large"
    canonical_tag = "" if noindex else f'<link rel="canonical" href="{canonical}">'
    return f"""<!doctype html>
<html lang="{CFG['language']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(full_title)}</title>
<meta name="description" content="{escape(description)}">
<meta name="robots" content="{robots}">
{canonical_tag}
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{escape(name)}">
<meta property="og:locale" content="{CFG['locale']}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{escape(image_url)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{url('/favicon.svg')}" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="{escape(name)}" href="{url('/feed.xml')}">
<link rel="stylesheet" href="{url('/style.css')}">
{extra_head}{schema}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header><div class="wrap">
<a class="brand" href="{url('/')}">{escape(name)}</a>
<nav aria-label="Categories">{nav}<a href="{url('/about/')}">About</a></nav>
</div></header>
<main id="main" class="wrap">
{body}
</main>
<footer><div class="wrap">
<p>&copy; {dt.date.today().year} {escape(name)}</p>
<p><a href="{url('/about/')}">About</a> &middot; <a href="{url('/privacy/')}">Privacy</a> &middot; <a href="{url('/feed.xml')}">RSS</a></p>
</div></footer>
</body>
</html>"""


def card(post):
    return f"""<article class="card">
<p class="meta">{escape(post['category'])} &middot; <time datetime="{post['date']}">{post['date']:%d %B %Y}</time></p>
<h2><a href="{url(post['path'])}">{escape(post['title'])}</a></h2>
<p>{escape(post['description'])}</p>
</article>"""


def write(rel, text):
    target = OUT / rel.lstrip("/")
    if rel.endswith("/"):
        target = target / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def build():
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "static", OUT)
    posts = load_posts()
    categories = sorted({p["category"] for p in posts})
    urls = []  # (path, lastmod)

    # Home page and pagination
    size = CFG["posts_per_page"]
    chunks = [posts[i:i + size] for i in range(0, len(posts), size)] or [[]]
    for number, chunk in enumerate(chunks, 1):
        path = "/" if number == 1 else f"/page/{number}/"
        heading = CFG["tagline"] if number == 1 else f"Latest posts, page {number}"
        pager = ""
        if number > 1:
            prev = "/" if number == 2 else f"/page/{number - 1}/"
            pager += f'<a href="{url(prev)}" rel="prev">&larr; Newer</a>'
        if number < len(chunks):
            pager += f'<a href="{url(f"/page/{number + 1}/")}" rel="next">Older &rarr;</a>'
        body = (f'<h1>{escape(heading)}</h1><p class="lead">{escape(CFG["description"])}</p>'
                + "".join(map(card, chunk)) + f'<nav class="pager">{pager}</nav>')
        schema = json_ld({"@context": "https://schema.org", "@type": "WebSite",
                          "name": CFG["site_name"], "url": BASE + "/"}) if number == 1 else ""
        write(path, page(path, heading, CFG["description"], body, categories, schema))
        urls.append((path, max((p["updated"] for p in chunk), default=None)))

    # Posts
    for post in posts:
        cat_path = f"/category/{slugify(post['category'])}/"
        trail, trail_schema = crumbs([("Home", "/"), (post["category"], cat_path), (post["title"], post["path"])])
        related = [p for p in posts if p is not post and p["category"] == post["category"]]
        related += [p for p in posts if p is not post and p not in related]
        related_html = "".join(f'<li><a href="{url(p["path"])}">{escape(p["title"])}</a></li>' for p in related[:3])
        image = post.get("image") or "/og-default.png"
        figure = ""
        if post.get("image"):
            src = image if image.startswith("http") else url(image)
            figure = (f'<img class="hero" src="{escape(src)}" alt="{escape(post.get("image_alt", ""))}" '
                      'width="1200" height="630" fetchpriority="high">')
        minutes = max(1, round(post["words"] / 220))
        updated = ""
        if post["updated"] != post["date"]:
            updated = f' &middot; Updated <time datetime="{post["updated"]}">{post["updated"]:%d %B %Y}</time>'
        body = f"""{trail}
<article>
<h1>{escape(post['title'])}</h1>
<p class="meta">By {escape(CFG['author'])} &middot; <time datetime="{post['date']}">{post['date']:%d %B %Y}</time>{updated} &middot; {minutes} min read</p>
{figure}
{post['html']}
</article>
<aside><h2>Read next</h2><ul>{related_html}</ul></aside>"""
        schema = json_ld({
            "@context": "https://schema.org", "@type": "BlogPosting",
            "headline": post["title"], "description": post["description"],
            "datePublished": post["date"].isoformat(), "dateModified": post["updated"].isoformat(),
            "author": {"@type": "Person", "name": CFG["author"], "url": BASE + "/about/"},
            "publisher": {"@type": "Organization", "name": CFG["site_name"]},
            "image": image if image.startswith("http") else BASE + image,
            "mainEntityOfPage": BASE + post["path"],
            "articleSection": post["category"],
        }) + trail_schema
        write(post["path"], page(post["path"], post["title"], post["description"], body, categories,
                                 schema, "article", image))
        urls.append((post["path"], post["updated"]))

    # Category pages
    for category in categories:
        path = f"/category/{slugify(category)}/"
        items = [p for p in posts if p["category"] == category]
        trail, schema = crumbs([("Home", "/"), (category, path)])
        desc = f"All {category.lower()} articles from {CFG['site_name']}: {CFG['tagline'].lower()}."
        body = f"{trail}<h1>{escape(category)}</h1>" + "".join(map(card, items))
        write(path, page(path, f"{category} articles", desc, body, categories, schema))
        urls.append((path, max(p["updated"] for p in items)))

    # Standalone pages (About, Privacy)
    for file in sorted((ROOT / "content/pages").glob("*.md")):
        doc = read_doc(file)
        path = f"/{doc['slug']}/"
        body = f"<article><h1>{escape(doc['title'])}</h1>{doc['html']}</article>"
        write(path, page(path, doc["title"], doc["description"], body, categories))
        urls.append((path, None))

    write("/404.html", page("/404.html", "Page not found", "This page does not exist.",
                            f'<h1>Offside! Page not found</h1><p><a href="{url("/")}">Back to the home page</a></p>',
                            categories, noindex=True))

    entries = "".join(
        f"<url><loc>{escape(BASE + p)}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>"
        for p, d in urls)
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>'
          f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>')
    write("/robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n")

    items = ""
    for p in posts[:20]:
        when = dt.datetime.combine(p["date"], dt.time(), dt.timezone.utc)
        items += (f"<item><title>{escape(p['title'])}</title><link>{BASE + p['path']}</link>"
                  f"<guid>{BASE + p['path']}</guid><pubDate>{format_datetime(when)}</pubDate>"
                  f"<description>{escape(p['description'])}</description></item>")
    write("/feed.xml", '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
          f"<title>{escape(CFG['site_name'])}</title><link>{BASE}/</link>"
          f"<description>{escape(CFG['description'])}</description>{items}</channel></rss>")
    print(f"Built {len(posts)} posts into {OUT}")


if __name__ == "__main__":
    build()
