"""Regression checks for the catalogue date and discovery notifications."""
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
            papers = [{"slug": "one", "pdf": "paper.pdf", "title": "First"}]
            notes = [{"slug": "two", "title": "Second"}]
            files = [root / "papers/one/paper.pdf", root / "research-notes/two/body.html.inc"]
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
                git.side_effect = [diff + "\nM\tpapers/one/paper.pdf", old, old]
                self.assertIn(page, notify_indexnow.changed("a" * 40)[2])


class ZenodoOnlyTests(unittest.TestCase):
    def test_factorization_records_link_to_zenodo_in_both_directions(self):
        papers = json.loads((build.ROOT / "papers.json").read_text(encoding="utf-8"))
        slugs = {"positive-factorization-cost", "rank-two-positive-factorization-cost"}
        self.assertTrue(slugs <= {p["slug"] for p in papers})
        for paper in papers:
            slug = paper["slug"]
            if slug not in slugs:
                continue
            with self.subTest(slug=slug):
                self.assertTrue(paper["zenodo_only"])
                self.assertFalse({"pdf", "abstract", "abstract_tex"} & paper.keys())
                target = "https://zenodo.org/records/" + paper["doi"].split(".")[-1]
                page = build.paper_page(paper, "2026-12-23")
                for html in (build.card(paper), page):
                    self.assertIn(f'href="{target}"', html)
                    self.assertNotIn(".pdf", html)
                self.assertNotIn("citation_pdf_url", page)
                self.assertNotIn("<h2>Abstract</h2>", page)
                other, = slugs - {slug}
                self.assertIn(f'href="/papers/{other}/"', page)
