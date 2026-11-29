#!/usr/bin/env python3
"""Read-only validation of rendered files, citation metadata, links and hashes."""
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote, quote
from xml.etree import ElementTree as ET
import shutil
import subprocess

from build import BASE, AUTHOR, ROOT, homepage, paper_page, esc
from discovery import INDEXNOW_KEY, rss_feed, manifest_text


class Page(HTMLParser):
    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.links, self.meta, self.canonicals, self.ids, self.schemas = [], {}, [], set(), []
        self._json = None
        self.feed(content)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "meta" and "name" in attrs:
            self.meta[attrs["name"]] = attrs.get("content", "")
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))
        if tag in {"a", "link", "script", "img"}:
            for attribute in ("href", "src"):
                if attrs.get(attribute):
                    self.links.append(attrs[attribute])
        if tag == "script" and attrs.get("type") == "application/ld+json":
            self._json = ""

    def handle_data(self, data):
        if self._json is not None:
            self._json += data

    def handle_endtag(self, tag):
        if tag == "script" and self._json is not None:
            self.schemas.append(json.loads(self._json))
            self._json = None


def main():
    papers = json.loads((ROOT / "papers.json").read_text(encoding="utf-8"))
    errors = []

    def check(condition, message):
        if not condition:
            errors.append(message)

    def exact(path, expected):
        p = ROOT / path
        check(p.is_file(), f"Missing {path}")
        if p.is_file():
            check(p.read_text(encoding="utf-8") == expected, f"Stale generated file: {path}")

    check(bool(papers), "Empty catalogue")
    check(len({p["slug"] for p in papers}) == len(papers), "Duplicate paper slug")
    dois = [p["doi"] for p in papers if p.get("doi")]
    check(len(set(dois)) == len(dois), "Duplicate version DOI")
    urls = [BASE + "/"] + [BASE + f"/papers/{p['slug']}/" for p in papers]
    exact("index.html", homepage(papers))
    exact("rss.xml", rss_feed(BASE, papers))
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"  <url><loc>{esc(u)}</loc></url>\n" for u in urls) + "</urlset>\n"
    exact("sitemap.xml", sitemap)
    exact("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    exact(INDEXNOW_KEY + ".txt", INDEXNOW_KEY + "\n")
    exact("SHA256SUMS", manifest_text(ROOT))
    feed = ET.parse(ROOT / "rss.xml").getroot()
    guids = [item.findtext("guid") for item in feed.findall("./channel/item")]
    check(len(guids) == len(papers) == len(set(guids)), "RSS entries or GUIDs incorrect")

    expected = {"index.html": (BASE + "/", None)}
    for p in papers:
        slug = p["slug"]
        path = f"papers/{slug}/index.html"
        canonical = BASE + f"/papers/{slug}/"
        expected[path] = (canonical, p)
        exact(path, paper_page(p))
        pdf = p.get("pdf")
        check(bool(pdf), f"{slug}: no local PDF")
        if pdf:
            target = ROOT / "papers" / slug / pdf
            check(Path(pdf).name == pdf and pdf.endswith(".pdf"), f"{slug}: invalid PDF filename")
            check(target.is_file(), f"{slug}: PDF missing")
            if target.is_file():
                data = target.read_bytes()
                check(data.startswith(b"%PDF-"), f"{slug}: invalid PDF header")
                check(len(data) <= 5_000_000, f"{slug}: PDF exceeds Scholar's 5 MB limit")
                if shutil.which("pdftotext"):
                    result = subprocess.run(["pdftotext", "-f", "1", "-l", "1", str(target), "-"],
                                            capture_output=True, timeout=30)
                    check(result.returncode == 0 and bool(result.stdout.strip()),
                          f"{slug}: first-page searchable text missing")
    actual_pages = {"index.html"} | {p.relative_to(ROOT).as_posix() for p in (ROOT / "papers").glob("*/index.html")}
    check(actual_pages == set(expected), "Generated pages differ from catalogue")
    for path, (canonical, paper) in expected.items():
        html = (ROOT / path).read_text(encoding="utf-8")
        page = Page(html)
        check(page.canonicals == [canonical], f"{path}: canonical mismatch")
        check("noindex" not in page.meta.get("robots", "").lower(), f"{path}: blocked from indexing")
        check(html.count("static.cloudflareinsights.com/beacon.min.js") == 1, f"{path}: analytics count")
        check(len(page.schemas) == 1, f"{path}: structured metadata count")
        if page.schemas:
            schema = page.schemas[0]
            check(schema["url"] == canonical, f"{path}: structured canonical mismatch")
            if paper:
                check(schema["headline"] == paper["title"] and schema["author"]["name"] == AUTHOR,
                      f"{path}: structured authorship/title mismatch")
        if paper:
            check(page.meta.get("citation_title") == paper["title"], f"{path}: citation title mismatch")
            check(page.meta.get("citation_author") == AUTHOR, f"{path}: citation author mismatch")
            check(page.meta.get("citation_publication_date") == paper["version_date"].replace("-", "/"),
                  f"{path}: citation date mismatch")
            if paper.get("doi"):
                check(page.meta.get("citation_doi") == paper["doi"], f"{path}: DOI mismatch")
            if paper.get("pdf"):
                check(page.meta.get("citation_pdf_url") == canonical + quote(paper["pdf"]),
                      f"{path}: citation PDF mismatch")
        for href in page.links:
            target = urlsplit(urljoin(canonical, href))
            if target.netloc != urlsplit(BASE).netloc or target.scheme not in {"http", "https"}:
                continue
            local = ROOT / unquote(target.path).lstrip("/")
            if target.path.endswith("/") or local.is_dir():
                local /= "index.html"
            check(local.is_file(), f"{path}: broken internal link {href}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"PASS: {len(papers)} catalogue entries; {len(expected)} pages; RSS, sitemap, metadata, internal links, PDF checks and SHA256 manifest.")
    if not shutil.which("pdftotext"):
        print("NOTE: PDF searchable-text check skipped (pdftotext unavailable).")


if __name__ == "__main__":
    main()
