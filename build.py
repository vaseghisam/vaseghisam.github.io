#!/usr/bin/env python3
"""Render the portable publication catalogue from papers.json."""

from __future__ import annotations

import html
import json
import os
import re
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from discovery import STATE_FILE, markup, rss_feed, update_manifest

ROOT = Path(__file__).resolve().parent
BASE = "https://vaseghisam.github.io"
AUTHOR = "Sam Vaseghi"
ORCID = "https://orcid.org/0009-0006-4105-1949"
EMAIL = "sam.vaseghi@wisehouse-publishing.com"
CATALOGUE_DESCRIPTION = (
    "A catalogue of research in mathematics and theoretical physics by Sam Vaseghi, "
    "with abstracts and links to archived preprints and explanatory companions."
)


CLOUDFLARE_WEB_ANALYTICS = """<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "9c5fe64b9b3540b8a53dc37d15382e63"}'></script><!-- End Cloudflare Web Analytics -->"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def formatted_day(value: str) -> str:
    return date.fromisoformat(value).strftime("%-d %B %Y")


def check_catalogue_sources(root: Path, papers: list[dict]) -> None:
    """Keep manuscript files off the site and link each edition to its own record."""
    for paper in papers:
        if not isinstance(paper.get("abstract"), str) or not paper["abstract"].strip():
            raise ValueError(f"{paper['slug']}: a catalogue entry requires the published edition's abstract")
        if "pdf" in paper:
            raise ValueError(f"{paper['slug']} must link to Zenodo without a PDF field")
        match = re.fullmatch(r"10\.5281/zenodo\.([0-9]+)", paper.get("doi", ""))
        if not match or paper.get("record") != f"https://zenodo.org/records/{match[1]}":
            raise ValueError(f"{paper['slug']} has a Zenodo link inconsistent with the edition DOI")
        for key, fields in (("accepted", ("journal", "confirmed_date")),
                            ("published", ("journal", "date", "citation", "doi"))):
            if key not in paper:
                continue
            milestone = paper[key]
            if not isinstance(milestone, dict) or any(
                not isinstance(milestone.get(field), str) or not milestone[field].strip() for field in fields
            ):
                raise ValueError(f"{paper['slug']}: incomplete {key} milestone")
            if key == "published" and "in_press" in milestone:
                if not isinstance(milestone["in_press"], str) or not milestone["in_press"].strip():
                    raise ValueError(f"{paper['slug']}: missing in-press version label")
            stamp = milestone["confirmed_date" if key == "accepted" else "date"]
            if date.fromisoformat(stamp).isoformat() != stamp:
                raise ValueError(f"{paper['slug']}: invalid {key} date")
            if key == "published" and (not re.fullmatch(r"10\.\d{4,9}/\S+", milestone["doi"])
                                       or milestone["doi"].startswith("10.5281/zenodo.")):
                raise ValueError(f"{paper['slug']}: publication requires the journal DOI")
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {".git", "__pycache__"}]
        for name in names:
            path = Path(folder) / name
            if name == ".git" or not path.is_file():
                continue
            with path.open("rb") as stream:
                if name.lower().endswith(".pdf") or stream.read(5) == b"%PDF-":
                    raise ValueError(f"Store {path.relative_to(root)} on Zenodo only")


def catalogue_fingerprint(root: Path, papers: list[dict], notes: list[dict]) -> str:
    """Track the catalogue's inputs independently of formatting and file times."""
    contents = {
        "papers": papers,
        "notes": notes,
        "bodies": [
            (root / "research-notes" / n["slug"] / "body.html.inc").read_text(encoding="utf-8")
            for n in notes
        ],
    }
    return sha256(json.dumps(contents, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def catalogue_state(path: Path, fingerprint: str) -> dict:
    """Keep the original Stockholm build date for as long as the contents match."""
    if path.is_file():
        previous = json.loads(path.read_text(encoding="utf-8"))
        if previous["sha256"] == fingerprint:
            return previous
    today = datetime.now(ZoneInfo("Europe/Stockholm")).date()
    return {"updated": today.isoformat(), "sha256": fingerprint}


def head(title: str, description: str, canonical: str, extra: str = "", paper: dict | None = None, *, note: dict | None = None) -> str:
    extra_line = f"  {extra}\n" if extra else ""
    style_revision = "?v=" + sha256((ROOT / "assets/style.css").read_bytes()).hexdigest()[:12] if canonical == BASE + "/" else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="stylesheet" href="/assets/style.css{style_revision}">
{extra_line}  {markup(BASE, AUTHOR, ORCID, title, description, canonical, paper, note=note)}
</head>
"""


def navigation(active: str = "") -> str:
    return f"""<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header">
  <div class="shell nav-row">
    <a class="brand" href="/" aria-label="Sam Vaseghi, home"><span class="brand-mark" aria-hidden="true">SV<span>.</span></span><span>Sam Vaseghi<small>Research papers</small></span></a>
    <nav aria-label="Main navigation">
      <a {'aria-current="page"' if active == "papers" else ''} href="/#papers">Papers</a>
      <a {'aria-current="page"' if active == "notes" else ''} href="/research-notes/">Research Notes</a>
      <a {'aria-current="page"' if active == "about" else ''} href="/#about">About</a>
      <a href="{ORCID}" rel="me">ORCID <span aria-hidden="true">↗</span></a>
    </nav>
  </div>
</header>"""


def footer(catalogue_date: str) -> str:
    return f"""<footer class="site-footer">
  <div class="shell footer-grid">
    <p><strong>Sam Vaseghi</strong><br>Wisehouse Science Communication Lab<br>Wisehouse AB · Sweden</p>
    <p><a href="mailto:{EMAIL}">{EMAIL}</a></p>
    <p><a href="https://github.com/vaseghisam">GitHub</a> · <a href="https://orcid.org/0009-0006-4105-1949">ORCID</a> · <a href="/rss.xml">RSS</a><br><span class="muted">Catalogue updated {formatted_day(catalogue_date)}</span></p>
  </div>
</footer>
{CLOUDFLARE_WEB_ANALYTICS}"""


def publication_milestones(paper: dict, *, detail: bool = False) -> str:
    """Show only recorded journal events; preserve the preprint identity separately."""
    rows = []
    if accepted := paper.get("accepted"):
        stamp = accepted["confirmed_date"]
        rows.append(f'<p class="publication-milestone"><strong>Accepted</strong> '
                    f'{esc(accepted["journal"])} · Confirmed <time datetime="{esc(stamp)}">'
                    f'{esc(formatted_day(stamp))}</time></p>')
    if published := paper.get("published"):
        stamp = published["date"]
        doi = published["doi"]
        stage = published.get("in_press")
        label = "Published online" if stage else "Published"
        link_text = stage or "Journal article"
        qualifier = "In press · " if stage else ""
        rows.append(f'<p class="publication-milestone"><strong>{label}</strong> '
                    f'{esc(published["journal"])} · <time datetime="{esc(stamp)}">'
                    f'{esc(formatted_day(stamp))}</time> · {qualifier}'
                    f'<a href="https://doi.org/{esc(doi)}">{esc(link_text)}</a></p>')
        if detail:
            rows.append(f'<p class="publication-citation">{esc(published["citation"])} '
                        f'<a href="https://doi.org/{esc(doi)}">{esc(doi)}</a></p>')
    return '<div class="publication-milestones">' + "".join(rows) + '</div>' if rows else ""


def card(paper: dict) -> str:
    href = f"/papers/{quote(paper['slug'])}/"
    abstract = paper.get("abstract") or paper["teaser"]
    teaser = paper.get("teaser")
    if teaser is None:
        teaser = abstract[:250].rsplit(" ", 1)[0] + "…" if len(abstract) > 250 else abstract
    reading_link = (
        f'<a href="{esc(paper["record"])}" aria-label="Read {esc(paper["title"])} on Zenodo">Read on Zenodo</a>'
    )
    return f"""<article class="paper-card" data-group="{esc(paper['group'])}" data-search="{esc((paper['title'] + ' ' + abstract + ' ' + ' '.join(paper['keywords'])).lower())}">
  <div class="card-top"><span class="eyebrow">{esc(paper['group'])}</span><span class="paper-kind">{esc(paper['kind'])}</span></div>
  <h3><a href="{href}">{esc(paper['title'])}</a></h3>
  {publication_milestones(paper) + chr(10) + "  " if paper.get("accepted") or paper.get("published") else ""}<p class="card-abstract">{esc(teaser)}</p>
  <div class="card-bottom"><span>{esc(paper.get('version', ''))} · {esc(formatted_day(paper['version_date']))}</span><div class="card-links">{reading_link}<a href="{href}" aria-label="Details for {esc(paper['title'])}">Read paper details <span aria-hidden="true">→</span></a></div></div>
</article>"""


def homepage(papers: list[dict], catalogue_date: str) -> str:
    script_revision = sha256((ROOT / "assets/catalogue.js").read_bytes()).hexdigest()[:12]
    groups = sorted({p["group"] for p in papers})
    controls = "".join(
        f'<button type="button" class="filter" data-filter="{esc(group)}" aria-pressed="false">{esc(group)}</button>'
        for group in groups
    )
    cards = "\n".join(card(p) for p in papers)
    research_count = sum(p["kind"] == "Research preprint" for p in papers)
    companion_count = sum(p["kind"] == "Explanatory companion" for p in papers)
    companion_label = "explanatory companion" if companion_count == 1 else "explanatory companions"
    return head(
        "Sam Vaseghi | Research papers",
        CATALOGUE_DESCRIPTION,
        BASE + "/",
    ) + f"""<body>
{navigation()}
<main id="main">
  <section class="hero shell">
    <div class="hero-copy">
      <p class="eyebrow accent">Mathematics Knowledge and Connections Program</p>
      <h1>Research papers<br><em>and connections.</em></h1>
      <p class="hero-intro">{esc(CATALOGUE_DESCRIPTION)}</p>
      <div class="hero-actions"><a class="button primary" href="#papers">Explore the papers <span aria-hidden="true">↓</span></a><a class="text-link" href="{ORCID}" rel="me">View ORCID <span aria-hidden="true">↗</span></a></div>
    </div>
    <figure class="hero-figure">
      <img id="hero-art" src="/assets/mathematical-connections.jpg" data-animation="/assets/mathematical-connections.gif" width="800" height="800" alt="A mathematical engraving in which a grid and a connected network flow into a curved lattice.">
      <button type="button" class="hero-motion" id="hero-motion" hidden>Play animation</button>
    </figure>
  </section>
  <section class="statement">
    <div class="shell statement-inner"><p class="eyebrow">The catalogue</p><p>Each entry links to the archived paper and its version history on Zenodo.</p><span class="stat"><strong>{research_count}</strong> research preprints<br><strong>{companion_count:02}</strong> {companion_label}</span></div>
  </section>
  <section id="papers" class="papers-section shell" aria-labelledby="papers-heading">
    <div class="section-heading"><div><p class="eyebrow accent">Publications</p><h2 id="papers-heading">Browse the papers</h2></div><p>Public preprint records are listed here. Repository hosting does not indicate peer review.</p></div>
    <div class="browse-tools">
      <label class="search-label" for="paper-search">Search title, abstract or keyword<input id="paper-search" type="search" placeholder="Search the catalogue…" autocomplete="off"></label>
      <div class="filters" role="group" aria-label="Filter by subject"><button type="button" class="filter selected" data-filter="all" aria-pressed="true">All subjects</button>{controls}</div>
      <p class="result-count" id="result-count" aria-live="polite">{len(papers)} entries</p>
    </div>
    <div class="paper-grid" id="paper-grid">{cards}</div>
    <p class="no-results" id="no-results" hidden>No papers match this search.</p>
  </section>
  <section id="about" class="about-section" aria-labelledby="about-heading">
    <div class="shell about-grid"><h2 id="about-heading" class="eyebrow accent">About the author</h2><div><p>Sam Vaseghi conducts research in mathematics and theoretical physics at Wisehouse Science Communication Lab, Wisehouse AB, Sweden. He develops the mathematical work through the Mathematics Knowledge and Connections Program.</p><p>For the exact archived manuscript, license and version history, follow the Zenodo link on each paper page. The author’s identifier is <a href="{ORCID}" rel="me">ORCID 0009-0006-4105-1949</a>.</p></div></div>
  </section>
</main>
{footer(catalogue_date)}
<script src="/assets/catalogue.js?v={script_revision}" defer></script>
</body></html>"""


def paper_page(paper: dict, catalogue_date: str) -> str:
    url = f"{BASE}/papers/{paper['slug']}/"
    doi = paper.get("doi")
    title = paper["title"]
    publication_date = date.fromisoformat(paper["version_date"])
    year = publication_date.year
    metadata = [
        f'<meta name="citation_title" content="{esc(title)}">',
        f'<meta name="citation_author" content="{esc(AUTHOR)}">',
        f'<meta name="citation_publication_date" content="{publication_date:%Y/%m/%d}">',
    ]
    if doi:
        metadata.append(f'<meta name="citation_doi" content="{esc(doi)}">')
    extra = "\n  ".join(metadata)
    version = f'Version {esc(paper["version"])}' if paper.get("version") else "Archived edition"
    citation_type = "Explanatory companion" if paper["kind"] == "Explanatory companion" else "Preprint"
    if doi:
        cite = f'{AUTHOR}. {title}. {citation_type}, {version}, {year}. https://doi.org/{doi}'
    else:
        cite = f'{AUTHOR}. {title}. {citation_type}, {version}, {year}. See the linked Zenodo record for its current citation.'
    concept_doi = paper.get("concept_doi")
    latest = (
        f'<div><dt>Latest edition</dt><dd><a href="https://doi.org/{esc(concept_doi)}">Latest version on Zenodo</a></dd></div>'
        if concept_doi else ""
    )
    editions = paper["editions"]
    rows = []
    for item in editions:
        label = "Version " + item["version"] if item["version"] else "Archived edition"
        rows.append(f'<li><a href="https://doi.org/{esc(item["doi"])}">{esc(label)}</a> · {esc(formatted_day(item["date"]))}</li>')
    history = '<section class="editions"><h2>Version history</h2><ul>' + "".join(rows) + "</ul>"
    if paper.get("release_note"):
        history += f'<p>{esc(paper["release_note"])}</p>'
    history += "</section>"
    license_url = paper.get("license_url")
    license_record = (
        f'<div><dt>{esc(paper.get("license_heading", "Archived PDF license"))}</dt><dd><a rel="license" href="{esc(license_url)}">{esc(paper.get("license_label", "CC BY 4.0"))}</a></dd></div>'
        if license_url else ""
    )
    note = f'<p class="record-note">{esc(paper["status_note"])}</p>' if paper.get("status_note") else ""
    keyword_tags = "".join(f"<span>{esc(k)}</span>" for k in paper["keywords"])
    related = ""
    if paper.get("related"):
        links = "".join(
            f'<p><a href="/papers/{quote(item["slug"])}/">{esc(item["title"])}</a>. '
            f'{esc(item["description"])}</p>'
            for item in paper["related"]
        )
        heading = "Related paper" if len(paper["related"]) == 1 else "Related papers"
        related = f'<section aria-label="Related papers"><h2>{heading}</h2>{links}</section>'
    research_note = ""
    if paper.get("research_note"):
        item = paper["research_note"]
        research_note = f'<p><a href="/research-notes/{quote(item["slug"])}/">{esc(item["title"])}</a></p>'
    abstract_tex = paper.get("abstract_tex")
    if abstract_tex:
        extra += """
  <script>window.MathJax = {output: {displayOverflow: "scroll"}};</script>
  <script defer src="https://cdn.jsdelivr.net/npm/mathjax@4.1.0/tex-chtml.js"></script>"""
    label = "Read on Zenodo" if paper["kind"] == "Explanatory companion" else "Read the paper on Zenodo"
    citation_heading = "Cite this version"
    if paper.get("published"):
        label = "Read the preprint on Zenodo"
        citation_heading = "Cite this preprint"
    lead = (
        f'<p class="zenodo-link"><a class="button primary" href="{esc(paper["record"])}">'
        f'{label} <span aria-hidden="true">↗</span></a></p>'
    )
    abstract = abstract_tex or paper["abstract"]
    description = paper.get("description", paper["abstract"][:160])
    lead += f'<h2>Abstract</h2><p class="abstract">{esc(abstract)}</p>'
    return head(f"{title} | Sam Vaseghi", description, url, extra, paper) + f"""<body>
{navigation("papers")}
<main id="main">
  <article class="article-shell shell">
    <p class="breadcrumb"><a href="/#papers">All papers</a><span aria-hidden="true">/</span>{esc(paper['group'])}</p>
    <header class="article-heading"><p class="eyebrow accent">{esc(paper['kind'])} · {esc(paper['group'])}</p><h1>{esc(title)}</h1><p class="byline"><span class="citation_author">{esc(AUTHOR)}</span> <span class="byline-separator" aria-hidden="true">·</span> Wisehouse Science Communication Lab, Wisehouse AB</p>{publication_milestones(paper, detail=True)}</header>
    <div class="article-layout">
      <div class="article-main">{lead}<h2>Keywords</h2><div class="keywords">{keyword_tags}</div>{related}{research_note}<div class="citation"><h2>{citation_heading}</h2><p>{esc(cite)}</p></div>{history}</div>
      <aside class="article-aside" aria-label="Paper details"><p class="eyebrow">Paper record</p><dl><div><dt>Type</dt><dd>{esc(paper['kind'])}</dd></div><div><dt>Version</dt><dd>{version}</dd></div><div><dt>Version record date</dt><dd>{esc(formatted_day(paper['version_date']))}</dd></div>{f'<div><dt>DOI</dt><dd><a href="https://doi.org/{esc(doi)}">{esc(doi)}</a></dd></div>' if doi else ''}{latest}{license_record}</dl>{note}</aside>
    </div>
    <p class="back-link"><a href="/#papers">← Back to all papers</a></p>
  </article>
</main>
{footer(catalogue_date)}
</body></html>"""


def notes_index(notes: list[dict], catalogue_date: str) -> str:
    description = "Mathematical examples, proofs and methods from the Mathematics Knowledge and Connections Program."
    entries = []
    for note in sorted(notes, key=lambda n: n["published"], reverse=True):
        entries.append(f"""<li><time class="note-date" datetime="{esc(note['published'])}">{formatted_day(note['published'])}</time>
  <h2><a href="/research-notes/{quote(note['slug'])}/">{esc(note['title'])}</a></h2>
  <p>{esc(note['description'])}</p></li>""")
    return head("MKCP Research Notes | Sam Vaseghi", description, BASE + "/research-notes/") + f"""<body>
{navigation("notes")}
<main id="main" class="shell notes-index">
  <h1>MKCP Research Notes</h1>
  <p class="notes-intro">{esc(description)}</p>
  <ul class="notes-list">{''.join(entries)}</ul>
</main>
{footer(catalogue_date)}
</body></html>"""


def note_page(note: dict, catalogue_date: str) -> str:
    slug = note["slug"]
    url = f"{BASE}/research-notes/{quote(slug)}/"
    body = (ROOT / "research-notes" / slug / "body.html.inc").read_text(encoding="utf-8")
    subjects = ", ".join(esc(subject) for subject in note["keywords"])
    updated = ""
    if note["updated"] != note["published"]:
        updated = f' · Updated <time datetime="{esc(note["updated"])}">{formatted_day(note["updated"])}</time>'
    return head(f"{note['title']} | MKCP Research Notes", note["description"], url, note=note) + f"""<body>
{navigation("notes")}
<main id="main" class="article-shell shell">
  <article class="note-reading">
    <p class="breadcrumb"><a href="/research-notes/">MKCP Research Notes</a></p>
    <header class="note-header article-heading">
      <h1>{esc(note['title'])}</h1>
      <p class="byline"><a href="{ORCID}" rel="author">{esc(AUTHOR)}</a> · Mathematics Knowledge and Connections Program</p>
      <p class="note-meta">Published <time datetime="{esc(note['published'])}">{formatted_day(note['published'])}</time>{updated}</p>
    </header>
    <div class="note-body">
{body}
    </div>
    <footer class="note-footer"><p class="note-subjects">Subjects: {subjects}</p>
      <p><a href="/research-notes/">All research notes</a></p></footer>
  </article>
</main>
{footer(catalogue_date)}
</body></html>"""


def main() -> None:
    papers = json.loads((ROOT / "papers.json").read_text(encoding="utf-8"))
    notes_root = ROOT / "research-notes"
    notes = json.loads((notes_root / "notes.json").read_text(encoding="utf-8"))
    assert papers
    assert len({p["slug"] for p in papers}) == len(papers)
    check_catalogue_sources(ROOT, papers)
    state_path = ROOT / STATE_FILE
    state = catalogue_state(state_path, catalogue_fingerprint(ROOT, papers, notes))
    catalogue_date = state["updated"]
    (ROOT / "index.html").write_text(homepage(papers, catalogue_date), encoding="utf-8")
    for paper in papers:
        directory = ROOT / "papers" / paper["slug"]
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "index.html").write_text(paper_page(paper, catalogue_date), encoding="utf-8")
    (notes_root / "index.html").write_text(notes_index(notes, catalogue_date), encoding="utf-8")
    for note in notes:
        (notes_root / note["slug"] / "index.html").write_text(note_page(note, catalogue_date), encoding="utf-8")
    urls = [BASE + "/"] + [BASE + f"/papers/{p['slug']}/" for p in papers]
    urls += [BASE + "/research-notes/"] + [BASE + f"/research-notes/{n['slug']}/" for n in notes]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"  <url><loc>{esc(u)}</loc></url>\n" for u in urls) + "</urlset>\n"
    (ROOT / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    (ROOT / "rss.xml").write_text(rss_feed(BASE, papers, notes), encoding="utf-8")
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    update_manifest(ROOT)
    print(f"Rendered {len(papers)} paper pages, {len(notes)} research notes, indexes and RSS feed.")


if __name__ == "__main__":
    main()

