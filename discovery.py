"""Static discovery metadata, version-aware RSS, and preservation manifest."""
from datetime import datetime, time, timezone, date
from email.utils import format_datetime
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from urllib.parse import quote

SITE = "MKCP — Research papers"
STATE_FILE = "catalogue-state.json"
INDEXNOW_KEY = "178c9847eb73a2eac78eb75ddc3c20ca"


def markup(base, author_name, orcid, title, description, canonical, paper=None, *, note=None):
    author = {"@type": "Person", "name": author_name,
              "url": base + "/#about", "sameAs": orcid}
    if paper:
        schema = {
            "@context": "https://schema.org",
            "@type": "ScholarlyArticle" if paper["kind"] == "Research preprint" else "Article",
            "@id": canonical + "#article", "url": canonical,
            "headline": paper["title"], "description": paper.get("abstract") or paper["teaser"],
            "author": author, "inLanguage": "en", "keywords": paper["keywords"],
            "creativeWorkStatus": paper["kind"], "dateModified": paper["version_date"],
            "isAccessibleForFree": True,
        }
        # The catalogue records the cited version date; do not invent an original
        # publication date for a revised version.
        if paper.get("version") == "1.0":
            schema["datePublished"] = paper["version_date"]
        if paper.get("version"):
            schema["version"] = paper["version"]
        if paper.get("doi"):
            schema["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI", "value": paper["doi"]}
            schema["sameAs"] = "https://doi.org/" + paper["doi"]
        if paper.get("pdf"):
            schema["encoding"] = {"@type": "MediaObject",
                                  "contentUrl": canonical + quote(paper["pdf"]),
                                  "encodingFormat": "application/pdf"}
    elif note is not None:
        schema = {
            "@context": "https://schema.org", "@type": "BlogPosting",
            "@id": canonical + "#article", "url": canonical,
            "headline": note["title"], "description": note["description"],
            "datePublished": note["published"], "dateModified": note["updated"],
            "keywords": note["keywords"], "author": author, "inLanguage": "en",
            "isAccessibleForFree": True, "isPartOf": {"@id": base + "/research-notes/#collection"},
        }
    elif canonical == base + "/research-notes/":
        schema = {"@context": "https://schema.org", "@type": "CollectionPage",
                  "@id": canonical + "#collection", "url": canonical, "name": title,
                  "description": description, "author": author, "inLanguage": "en"}
    else:
        schema = {"@context": "https://schema.org", "@type": "WebSite",
                  "@id": canonical + "#website", "url": canonical,
                  "name": SITE, "description": description,
                  "author": author, "inLanguage": "en"}
    serialized = json.dumps(schema, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    work = paper or note
    og_type = "article" if work else "website"
    og_title = work["title"] if work else title
    return "\n  ".join([
        f'<link rel="alternate" type="application/rss+xml" title="{escape(SITE)}" href="{base}/rss.xml">',
        f'<meta property="og:type" content="{og_type}">',
        f'<meta property="og:site_name" content="{escape(SITE)}">',
        f'<meta property="og:title" content="{escape(og_title)}">',
        f'<meta property="og:description" content="{escape(description)}">',
        f'<meta property="og:url" content="{escape(canonical)}">',
        f'<script type="application/ld+json">{serialized}</script>',
    ])


def rss_feed(base, papers, notes=()):
    head = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
  <title>{escape(SITE)}</title>
  <link>{base}/</link>
  <description>Research preprints, explanatory companions, research notes and version updates from MKCP.</description>
  <language>en</language>
  <atom:link href="{base}/rss.xml" rel="self" type="application/rss+xml"/>
"""
    records = []
    for p in papers:
        url = f"{base}/papers/{p['slug']}/"
        guid = "doi:" + p["doi"] if p.get("doi") else url + "#" + (p.get("version") or p["version_date"])
        version = " · Version " + p["version"] if p.get("version") else ""
        desc = p["kind"] + version + " — " + (p.get("teaser") or p["abstract"])
        records.append((p["version_date"], p["slug"], p["title"], url, guid, desc, p["group"]))
    for note in notes:
        url = f"{base}/research-notes/{note['slug']}/"
        records.append((note["published"], note["slug"], note["title"], url, url,
                        note["description"], "Research notes"))
    records.sort(key=lambda row: row[1])
    records.sort(key=lambda row: row[0], reverse=True)
    items = []
    for stamp, _, title, url, guid, desc, category in records:
        pubdate = format_datetime(datetime.combine(date.fromisoformat(stamp),
                                                   time.min, tzinfo=timezone.utc), usegmt=True)
        items.append(f"""  <item>
    <title>{escape(title)}</title>
    <link>{escape(url)}</link>
    <guid isPermaLink="false">{escape(guid)}</guid>
    <pubDate>{pubdate}</pubDate>
    <description>{escape(desc)}</description>
    <category>{escape(category)}</category>
  </item>
""")
    return head + "".join(items) + "</channel></rss>\n"


def manifest_text(root):
    root = Path(root)
    names = {".nojekyll", "README.md", "build.py", "discovery.py",
             "validate_site.py", "notify_indexnow.py", "test_catalogue.py", "index.html",
             "papers.json", STATE_FILE, "robots.txt", "sitemap.xml", "rss.xml",
             INDEXNOW_KEY + ".txt", ".github/workflows/site-discovery.yml"}
    names.update(p.name for p in root.glob("google*.html") if p.is_file())
    for directory in ("assets", "papers", "research-notes"):
        names.update(p.relative_to(root).as_posix()
                     for p in (root / directory).rglob("*")
                     if p.is_file() and all(not part.startswith(".")
                                            for part in p.relative_to(root).parts)
                     and "__pycache__" not in p.parts)
    return "".join(f"{sha256((root / name).read_bytes()).hexdigest()}  {name}\n"
                   for name in sorted(names))


def update_manifest(root):
    (Path(root) / "SHA256SUMS").write_text(manifest_text(root), encoding="utf-8")
