#!/usr/bin/env python3
"""Read-only validation of rendered files, citation metadata, links and hashes."""
import json
from html.parser import HTMLParser
from pathlib import Path
from datetime import date
import re
from urllib.parse import urljoin, urlsplit, unquote, quote
from xml.etree import ElementTree as ET
import shutil
import subprocess

from build import BASE, AUTHOR, ROOT, catalogue_fingerprint, homepage, paper_page, notes_index, note_page
from discovery import INDEXNOW_KEY, STATE_FILE, rss_feed, manifest_text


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
    notes = json.loads((ROOT / "research-notes" / "notes.json").read_text(encoding="utf-8"))
    try:
        state = json.loads((ROOT / STATE_FILE).read_text(encoding="utf-8"))
        catalogue_date = date.fromisoformat(state["updated"]).isoformat()
        if state["sha256"] != catalogue_fingerprint(ROOT, papers, notes):
            raise SystemExit(f"Stale {STATE_FILE}. Run python3 build.py.")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise SystemExit(f"Cannot verify the catalogue date: {exc}. Run python3 build.py.") from exc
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
    check(len({n["slug"] for n in notes}) == len(notes), "Duplicate research-note slug")
    section = "research-notes/index.html"
    section_url = BASE + "/research-notes/"
    note_urls = {section_url + n["slug"] + "/" for n in notes}
    paper_urls = {BASE + f"/papers/{p['slug']}/" for p in papers}
    expected_urls = {BASE + "/", section_url} | paper_urls | note_urls
    exact("index.html", homepage(papers, catalogue_date))
    exact(section, notes_index(notes, catalogue_date))
    exact("rss.xml", rss_feed(BASE, papers, notes))
    sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    urls = [item.findtext(ns + "loc") for item in sitemap.findall(ns + "url")]
    check(sitemap.tag == ns + "urlset" and len(urls) == len(expected_urls)
          and set(urls) == expected_urls, "Missing, duplicate or unexpected sitemap URL")
    exact("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    exact(INDEXNOW_KEY + ".txt", INDEXNOW_KEY + "\n")
    exact("SHA256SUMS", manifest_text(ROOT))
    feed = ET.parse(ROOT / "rss.xml").getroot()
    items = feed.findall("./channel/item")
    guids = [item.findtext("guid") for item in items]
    check(len(guids) == len(papers) + len(notes) == len(set(guids)), "RSS entries or GUIDs incorrect")
    check({item.findtext("link") for item in items} == paper_urls | note_urls, "RSS article links incorrect")

    expected = {"index.html": (BASE + "/", None, None), section: (section_url, None, None)}
    for note in notes:
        slug = note["slug"]
        check(bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)), f"{slug}: invalid note slug")
        check(bool(note["title"].strip() and note["description"].strip()), f"{slug}: empty title or description")
        published = date.fromisoformat(note["published"])
        updated = date.fromisoformat(note["updated"])
        check(updated >= published, f"{slug}: note update predates publication")
        path = f"research-notes/{slug}/index.html"
        expected[path] = (section_url + slug + "/", None, note)
        exact(path, note_page(note, catalogue_date))
    for p in papers:
        slug = p["slug"]
        path = f"papers/{slug}/index.html"
        canonical = BASE + f"/papers/{slug}/"
        expected[path] = (canonical, p, None)
        exact(path, paper_page(p, catalogue_date))
        editions = p["editions"]
        check(editions[0]["doi"] == p["doi"] and editions[0]["date"] == p["version_date"]
              and editions[0]["version"] == p.get("version", ""), f"{slug}: current edition mismatch")
        ids = [e["doi"] for e in editions]
        check(len(ids) == len(set(ids)) and p["concept_doi"] not in ids, f"{slug}: duplicate DOI")
        pdf = p.get("pdf")
        if p.get("zenodo_only"):
            check(not {"pdf", "abstract", "abstract_tex"}.intersection(p),
                  f"{slug}: no local PDF or abstract allowed for a Zenodo-only entry")
            check(bool(p.get("teaser", "").strip()), f"{slug}: missing catalogue description")
            match = re.fullmatch(r"10\.5281/zenodo\.([0-9]+)", p["doi"])
            check(match and p["record"] == f"https://zenodo.org/records/{match[1]}",
                  f"{slug}: Zenodo link does not match the edition DOI")
            directory = ROOT / "papers" / slug
            check(not any(f.is_file() and f != directory / "index.html" for f in directory.rglob("*")),
                  f"{slug}: only the catalogue page may be stored locally")
        else:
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
    actual_pages = {"index.html"}
    for directory in ("papers", "research-notes"):
        actual_pages.update(p.relative_to(ROOT).as_posix()
                            for p in (ROOT / directory).rglob("index.html"))
    check(actual_pages == set(expected), "Generated pages differ from paper or note catalogues")
    for path, (canonical, paper, note) in expected.items():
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
            if note:
                check(schema.get("@type") == "BlogPosting" and schema.get("headline") == note["title"]
                      and schema.get("author", {}).get("name") == AUTHOR
                      and schema.get("datePublished") == note["published"]
                      and schema.get("dateModified") == note["updated"], f"{path}: research-note metadata mismatch")
                check("citation_doi" not in page.meta and "citation_pdf_url" not in page.meta,
                      f"{path}: unexpected DOI or PDF citation metadata for a note")
            if path == section:
                check(schema.get("@type") == "CollectionPage", f"{path}: section metadata mismatch")
        if path in ("index.html", section):
            links = {urljoin(canonical, href) for href in page.links}
            if path == section:
                check(note_urls.issubset(links), "Research-note index is missing an article link")
            else:
                check(section_url in links or BASE + "/#research-notes" in links and note_urls.issubset(links),
                      "Homepage has no link to research notes")
        if paper:
            check(page.meta.get("citation_title") == paper["title"], f"{path}: citation title mismatch")
            check(page.meta.get("citation_author") == AUTHOR, f"{path}: citation author mismatch")
            check(page.meta.get("citation_publication_date") == paper["version_date"].replace("-", "/"),
                  f"{path}: citation date mismatch")
            if paper.get("doi"):
                check(page.meta.get("citation_doi") == paper["doi"], f"{path}: DOI mismatch")
            if paper.get("zenodo_only"):
                check(paper["record"] in page.links and "citation_pdf_url" not in page.meta
                      and not any("encoding" in s for s in page.schemas),
                      f"{path}: expected a Zenodo record link without local full-text metadata")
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
    print(f"PASS: {len(papers)} catalogue entries; {len(notes)} research notes; {len(expected)} pages; RSS, sitemap, metadata, internal links, PDF checks and SHA256 manifest.")
    if not shutil.which("pdftotext"):
        print("NOTE: PDF searchable-text check skipped (pdftotext unavailable).")


if __name__ == "__main__":
    main()
