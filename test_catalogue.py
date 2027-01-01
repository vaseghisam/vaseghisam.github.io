"""Regression checks for the catalogue date, Zenodo links and discovery notifications."""
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import build
import notify_indexnow


class CatalogueDateTests(unittest.TestCase):
    def test_change_near_stockholm_midnight_and_later_rebuild(self):
        instant = datetime(2026, 6, 30, 22, 15, tzinfo=timezone.utc)
        with TemporaryDirectory() as root, patch.object(build, "datetime") as clock:
            path = Path(root) / build.STATE_FILE
            clock.now.side_effect = instant.astimezone
            state = build.catalogue_state(path, "original")
            self.assertEqual(state["updated"], "2026-07-01")
            path.write_text(json.dumps(state), encoding="utf-8")
            clock.reset_mock()
            self.assertEqual(build.catalogue_state(path, "original"), state)
            clock.now.assert_not_called()
            tomorrow = instant.replace(day=1, month=7)
            clock.now.side_effect = tomorrow.astimezone
            self.assertEqual(build.catalogue_state(path, "revised")["updated"], "2026-07-02")

    def test_catalogue_inputs(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            papers = [{"slug": "one", "record": "https://zenodo.org/records/11", "title": "First"}]
            notes = [{"slug": "two", "title": "Second"}]
            files = [root / "research-notes/two/body.html.inc"]
            for path in files:
                path.parent.mkdir(parents=True)
                path.write_bytes(b"original")

            def fingerprint():
                return build.catalogue_fingerprint(root, papers, notes)

            original = fingerprint()
            papers = json.loads(json.dumps(papers, sort_keys=True, indent=4))
            files[0].touch()
            self.assertEqual(fingerprint(), original)
            for path in files:
                path.write_bytes(b"revised")
                self.assertNotEqual(fingerprint(), original)
                path.write_bytes(b"original")
            for record in (notes[0], papers[0]):
                with patch.dict(record, title="Revised"):
                    self.assertNotEqual(fingerprint(), original)
            papers.clear()
            self.assertNotEqual(fingerprint(), original)

    def test_date_only_pages_are_verified_but_not_announced(self):
        old = build.footer("2026-01-01")
        new = build.footer("2026-01-02")
        page = "papers/one/index.html"
        with TemporaryDirectory() as directory, patch.object(notify_indexnow, "git") as git:
            root = Path(directory)
            (root / page).parent.mkdir(parents=True)
            (root / page).write_text(new, encoding="utf-8")
            (root / "index.html").write_text("new title" + new, encoding="utf-8")
            diff = f"M\tindex.html\nM\t{page}"
            with patch.object(notify_indexnow, "ROOT", root):
                git.side_effect = [diff, old, old]
                pages, _, notify = notify_indexnow.changed("a" * 40)
                self.assertEqual(pages, ["index.html", page])
                self.assertEqual(notify, ["index.html"])
                git.side_effect = [diff + "\nD\tpapers/one/paper.pdf", old, old]
                _, removed, notify = notify_indexnow.changed("a" * 40)
                self.assertEqual(removed, ["papers/one/paper.pdf"])
                self.assertIn(page, notify)


class ZenodoOnlyTests(unittest.TestCase):
    def test_every_reading_link_targets_the_cited_edition(self):
        papers = json.loads((build.ROOT / "papers.json").read_text(encoding="utf-8"))
        for paper in papers:
            with self.subTest(slug=paper["slug"]):
                target = "https://zenodo.org/records/" + paper["doi"].split(".")[-1]
                page = build.paper_page(paper, "2026-12-23")
                for html in (build.card(paper), page):
                    self.assertIn(f'href="{target}"', html)
                    self.assertNotIn(".pdf", html.lower())
                    self.assertNotIn("application/pdf", html)
                self.assertNotIn("citation_pdf_url", page)
                self.assertTrue(paper["abstract"].strip())
                self.assertIn("<h2>Abstract</h2>", page)

    def test_reject_pdf_field_and_wrong_edition(self):
        paper = {"slug": "one", "doi": "10.5281/zenodo.11", "record": "https://zenodo.org/records/11",
                 "abstract": "A test abstract."}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            build.check_catalogue_sources(root, [paper])
            for change in ({"pdf": "paper.pdf"}, {"record": "https://zenodo.org/records/12"},
                           {"abstract": ""}, {"abstract": "  "}, {"abstract": None}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    build.check_catalogue_sources(root, [{**paper, **change}])

    def test_reject_unlisted_pdf_anywhere_on_site(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").mkdir()
            for filename, data in [("stray.PdF", b"test"), ("renamed.bin", b"%PDF-1.6")]:
                path = root / "assets" / filename
                path.write_bytes(data)
                with self.subTest(filename=filename), self.assertRaises(ValueError):
                    build.check_catalogue_sources(root, [])
                path.unlink()

    def test_factorization_records_link_to_zenodo_in_both_directions(self):
        papers = json.loads((build.ROOT / "papers.json").read_text(encoding="utf-8"))
        slugs = {"positive-factorization-cost", "rank-two-positive-factorization-cost"}
        self.assertTrue(slugs <= {p["slug"] for p in papers})
        for paper in papers:
            slug = paper["slug"]
            if slug not in slugs:
                continue
            with self.subTest(slug=slug):
                self.assertNotIn("pdf", paper)
                self.assertTrue(paper["abstract"].strip())
                page = build.paper_page(paper, "2026-12-28")
                self.assertIn("<h2>Abstract</h2>", page)
                other, = slugs - {slug}
                self.assertIn(f'href="/papers/{other}/"', page)


class ResearchNotePreprintTests(unittest.TestCase):
    def test_convex_body_preprint_and_note_are_both_accessible(self):
        papers = json.loads((build.ROOT / "papers.json").read_text(encoding="utf-8"))
        paper = next(p for p in papers if p["doi"] == "10.5281/zenodo.25687939")
        self.assertEqual(paper["version"], "1.0")
        self.assertIn("sqrt{3E(K)/8}", paper["abstract_tex"])
        page = build.paper_page(paper, "2026-12-28")
        self.assertIn("<h2>Abstract</h2>", page)
        self.assertIn('href="/research-notes/two-hidden-summands/"', page)
        self.assertIn('href="https://zenodo.org/records/25687939"', page)
        note = (build.ROOT / "research-notes/two-hidden-summands/body.html.inc").read_text()
        self.assertIn('https://doi.org/10.5281/zenodo.25687939', note)


class PublicationMilestoneTests(unittest.TestCase):
    def test_only_confirmed_events_are_rendered(self):
        papers = json.loads((build.ROOT / "papers.json").read_text(encoding="utf-8"))
        for paper in papers:
            with self.subTest(slug=paper["slug"]):
                for rendered in (build.card(paper), build.paper_page(paper, "2026-12-27")):
                    self.assertEqual('class="publication-milestones"' in rendered,
                                     bool(paper.get("accepted") or paper.get("published")))
                    published_label = "Published online" if paper.get("published", {}).get("in_press") else "Published"
                    for key, label in (("accepted", "Accepted"), ("published", published_label)):
                        self.assertEqual(f"<strong>{label}</strong>" in rendered, key in paper)
                    if accepted := paper.get("accepted"):
                        self.assertIn(f'datetime="{accepted["confirmed_date"]}"', rendered)
                        self.assertIn(build.esc(accepted["journal"]), rendered)

    def test_gumbel_journal_link_and_original_edition(self):
        paper = next(p for p in json.loads((build.ROOT / "papers.json").read_text())
                     if p["slug"] == "markovian-super-coupon-collection")
        page = build.paper_page(paper, "2027-01-01")
        for rendered in (build.card(paper), page):
            self.assertIn('datetime="2026-12-20"', rendered)
            self.assertIn('datetime="2027-01-01"', rendered)
            self.assertIn('href="https://doi.org/10.1016/j.spl.2026.111085"', rendered)
            self.assertIn('href="https://zenodo.org/records/24175198"', rendered)
        self.assertIn("111085", paper["published"]["citation"])
        self.assertIn("10.5281/zenodo.24175198", page)
        self.assertIn("Cite this preprint", page)
        self.assertIn("Read the preprint on Zenodo", page)

    def test_in_press_label_is_specific_to_the_online_version(self):
        publication = {"journal": "Example Journal", "date": "2027-01-01",
                       "citation": "Example citation", "doi": "10.1234/example"}
        early = {"published": {**publication, "in_press": "Journal Pre-proof"}}
        html = build.publication_milestones(early)
        self.assertIn("<strong>Published online</strong>", html)
        self.assertIn('In press · <a href="https://doi.org/10.1234/example">Journal Pre-proof</a>', html)
        final = build.publication_milestones({"published": publication})
        self.assertNotIn("In press", final)
        self.assertNotIn("Journal Pre-proof", final)
        self.assertIn(">Journal article</a>", final)

    def test_future_publication_preserves_acceptance_and_preprint(self):
        paper = next(p for p in json.loads((build.ROOT / "papers.json").read_text())
                     if p["slug"] == "markovian-super-coupon-collection")
        synthetic = {**paper, "published": {"journal": "Example Journal", "date": "2027-01-05",
                                              "citation": "Example citation", "doi": "10.1234/example"}}
        for rendered in (build.card(synthetic), build.paper_page(synthetic, "2027-01-05")):
            self.assertIn('<strong>Accepted</strong>', rendered)
            self.assertIn('<strong>Published</strong>', rendered)
            self.assertIn('datetime="2027-01-05"', rendered)
            self.assertIn('href="https://doi.org/10.1234/example"', rendered)
            self.assertIn(synthetic["record"], rendered)
        self.assertIn("Example citation", build.paper_page(synthetic, "2027-01-05"))
        self.assertIn(paper["doi"], build.paper_page(synthetic, "2027-01-05"))
        with TemporaryDirectory() as directory:
            build.check_catalogue_sources(Path(directory), [synthetic])
            for change in ({"accepted": {}}, {"published": {}},
                           {"published": {**synthetic["published"], "in_press": ""}},
                           {"published": {**synthetic["published"], "doi": paper["doi"]}}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    build.check_catalogue_sources(Path(directory), [{**paper, **change}])


class HomepageArtworkTests(unittest.TestCase):
    def test_artwork_and_static_fallback(self):
        papers = json.loads((build.ROOT / "papers.json").read_text(encoding="utf-8"))
        page = build.homepage(papers, "2026-12-27")
        self.assertIn('src="/assets/mathematical-connections.jpg"', page)
        self.assertIn('data-animation="/assets/mathematical-connections.gif"', page)
        self.assertIn('id="hero-motion" hidden', page)
        self.assertRegex(page, r'href="/assets/style\.css\?v=[0-9a-f]{12}"')
        self.assertRegex(page, r'src="/assets/catalogue\.js\?v=[0-9a-f]{12}"')
        self.assertNotIn('class="orbit', page)
        self.assertEqual((build.ROOT / "assets/mathematical-connections.gif").read_bytes()[:6], b"GIF89a")
        self.assertEqual((build.ROOT / "assets/mathematical-connections.jpg").read_bytes()[:2], b"\xff\xd8")
