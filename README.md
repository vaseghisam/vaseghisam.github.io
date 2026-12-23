# Sam Vaseghi — research papers

A portable, static catalogue of Sam Vaseghi's research in mathematics and theoretical physics. It contains forty-six research preprints and two explanatory companions. Each entry links to the cited Zenodo version. The two positive factorization papers are available through Zenodo only. Other entries retain their existing local PDFs and licence information. Zenodo holds the archival records.

## Preview and edit

Open `index.html` in a browser, or serve the repository root with `python3 -m http.server 8000`. The HTML pages use root-relative links, so a local server is preferable for full navigation. Edit `papers.json`, then run `python3 build.py` to regenerate the homepage, paper pages, sitemap, RSS feed, robots file and preservation checksums. The rendered HTML is committed so the website does not depend on Python at serving time. There are no server-side runtime dependencies. Mathematical typesetting and Cloudflare Web Analytics use optional external browser scripts. The analytics beacon is included in the shared footer by `build.py`, so it is preserved when generating new pages. It measures HTML page visits, not direct PDF downloads. Keep the Google Search Console verification HTML file in the repository root.

### Catalogue date

The shared footer shows the Stockholm date of the last build that changed catalogue content. The build compares the paper and research note records, linked PDFs and note bodies with the fingerprint in `catalogue-state.json`. A later rebuild with identical content keeps the date. Formatting the JSON, editing styles or checking out a fresh clone also leaves it unchanged. The publication and revision dates of individual works remain independent.

Run `python3 build.py` and `python3 validate_site.py` as usual. Commit the generated `catalogue-state.json`, pages and `SHA256SUMS` with the source changes. The deployment check verifies all changed pages and skips IndexNow notifications for pages where only the footer date changed.

Run `python3 -m unittest test_catalogue` to check the date and notification rules.

## GitHub Pages setup

1. Create a **public** repository named `vaseghisam.github.io` under the `vaseghisam` GitHub account.
2. Upload the contents of this directory to the repository root on the `main` branch.
3. In **Settings → Pages**, select **Deploy from a branch**, **main**, and **/(root)**. The site address will be `https://vaseghisam.github.io/`.

The `.nojekyll` file asks Pages to serve the already-rendered files directly. If the owner or address changes, update `BASE` in `build.py`, rebuild, and inspect canonical and sitemap URLs.

Within an extracted source snapshot, run `sha256sum -c SHA256SUMS` to check its files.

Each paper page includes scholarly citation metadata. For a Zenodo-only entry, set `zenodo_only` to `true`, link `record` to the version DOI’s Zenodo record and use a short original `teaser` for catalogue search and discovery. Omit `pdf`, `abstract` and `abstract_tex`. Keep only the generated `index.html` in the paper directory.

When adding an approved local PDF, place it beside the paper's `index.html` and set the `pdf` field in `papers.json` to its filename. The build adds the full-text metadata and links from the catalogue and paper page.

## Record notes

The public [MKCP Research Notes](https://vaseghisam.github.io/research-notes/) section publishes mathematical weblog entries. Each entry has a stable slug, title, description, keywords and publication and revision dates in `research-notes/notes.json`. Its article body is authored in `research-notes/<slug>/body.html.inc`; the first entry's equations are native MathML. The same build and validation commands regenerate and check the section, article pages, shared feed and sitemap. Notes have their own article metadata and do not enter the preprint count.

Each entry cites the exact archived version. Before updating a copy, check the Zenodo record's DOI, license, and file checksum. The Golden–Thompson page records the reported HAL moderation status on 2 November 2026.

## Continuity

Keep a second clone of this Git repository and archive substantive site releases, including rendered HTML, source data, licensed PDF bytes and checksums. The paper archives remain at Zenodo. A second trusted administrator and optional independent mirror can be added after the owner chooses them.


## Scientific discovery and validation

The generator embeds Schema.org JSON-LD, ORCID author identity, Open Graph metadata and RSS autodiscovery while retaining the existing Highwire citation tags. Research preprints are explicitly identified; revised records use their actual version date without inventing a first-publication date. The RSS 2.0 feed is at https://vaseghisam.github.io/rss.xml. Each item identifies the cited version DOI and links to the catalogue paper page. Dates in the feed represent the version-record dates, not verified publication times.

After any edit, run `python3 build.py` and `python3 validate_site.py` before committing. The latter is read-only and checks the rendered files against the catalogue, canonical URLs, scholarly tags, internal links, RSS, sitemap, PDF headers and size, and the SHA256 manifest. If `pdftotext` is installed, it also checks first-page searchable text.

The public IndexNow key is `178c9847eb73a2eac78eb75ddc3c20ca.txt`. The read-only GitHub Actions workflow **Site discovery and validation** runs after pushes to main. It validates the committed site, waits for changed public pages (and changed PDFs) and the key to match the committed bytes, then sends one batch of changed canonical URLs to IndexNow. Deleted URLs are verified as absent. It does not notify Google Scholar or guarantee indexing. The workflow does not change GitHub Pages hosting or write to the repository. If a submission fails or deployment is delayed, rerun the workflow after deployment, using the previous full commit SHA if needed; do not repeatedly submit unchanged URLs. Inspect the response and submission history in Bing Webmaster Tools. The sitemap remains the complete inventory.

The verification file, analytics snippet and IndexNow key must be retained during future site regeneration and restoration. Change the key and host explicitly when relocating the site. No private credentials are required by the workflow.

## Updating a preprint

Keep the existing slug and hosting choice. Match the published Zenodo family by concept_doi and verify the latest record and licence. For entries with local copies, keep the PDF path and check the exact PDF checksum and abstract. Store editions newest first with version, date and DOI. Use the edition DOI for citations and the concept DOI for the latest link. Refresh release_note on each revision or remove it. Check related papers, run python3 build.py and python3 validate_site.py and commit the regenerated pages, feed and SHA256SUMS. Include the PDF only for entries with local copies. Verify the live links after deployment.
