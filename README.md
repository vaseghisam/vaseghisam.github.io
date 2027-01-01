# Sam Vaseghi — research papers

A portable, static catalogue of Sam Vaseghi's research in mathematics and theoretical physics. It contains forty-seven research preprints and two explanatory companions. Each entry links to the cited edition on Zenodo. Keep all manuscript PDFs and full texts on Zenodo only. The site provides catalogue entries, citations, version histories and research notes.

## Preview and edit

Open `index.html` in a browser, or serve the repository root with `python3 -m http.server 8000`. The HTML pages use root-relative links, so a local server is preferable for full navigation. Edit `papers.json`, then run `python3 build.py` to regenerate the homepage, paper pages, sitemap, RSS feed, robots file and preservation checksums. The rendered HTML is committed so the website does not depend on Python at serving time. There are no server-side runtime dependencies. Mathematical typesetting and Cloudflare Web Analytics use optional external browser scripts. The analytics beacon is included in the shared footer by `build.py`, so it is preserved when generating new pages. It measures visits to HTML pages. Keep the Google Search Console verification HTML file in the repository root.

### Catalogue date

The shared footer shows the Stockholm date of the last build that changed catalogue content. The build compares the paper records, research note records and note bodies with the fingerprint in `catalogue-state.json`. A later rebuild with identical content keeps the date. Formatting the JSON, editing styles or checking out a fresh clone also leaves it unchanged. The publication and revision dates of individual works remain independent.

Run `python3 build.py` and `python3 validate_site.py` as usual. Commit the generated `catalogue-state.json`, pages and `SHA256SUMS` with the source changes. The deployment check verifies all changed pages and skips IndexNow notifications for pages where only the footer date changed.

Run `python3 -m unittest test_catalogue` to check the date, Zenodo links and notification rules.

## GitHub Pages setup

1. Create a **public** repository named `vaseghisam.github.io` under the `vaseghisam` GitHub account.
2. Upload the contents of this directory to the repository root on the `main` branch.
3. In **Settings → Pages**, select **Deploy from a branch**, **main**, and **/(root)**. The site address will be `https://vaseghisam.github.io/`.

The `.nojekyll` file asks Pages to serve the already-rendered files directly. If the owner or address changes, update `BASE` in `build.py`, rebuild, and inspect canonical and sitemap URLs.

Within an extracted source snapshot, run `sha256sum -c SHA256SUMS` to check its files.

## Zenodo links

Every catalogue card and paper page links directly to the Zenodo record for its cited edition. Set `record` to `https://zenodo.org/records/NUMBER` for the edition DOI `10.5281/zenodo.NUMBER`. Keep only the generated `index.html` in each paper directory. The build and validation reject PDF files, the `pdf` field and mismatched records.

Every catalogue entry must include the complete abstract of its cited Zenodo edition in `abstract` (plain searchable text). Add `abstract_tex` when mathematical typesetting is helpful, and use an optional short `teaser` for the catalogue card. When a preprint also has a research note, keep its separate paper entry with the abstract, version DOI and Zenodo reading link, and link the note using `research_note`. Notes without a published preprint remain in Research Notes. Keep the manuscript files themselves on Zenodo. The build rejects entries without abstracts.

## Record notes

The public [MKCP Research Notes](https://vaseghisam.github.io/research-notes/) section publishes mathematical weblog entries. Each entry has a stable slug, title, description, keywords and publication and revision dates in `research-notes/notes.json`. Its article body is authored in `research-notes/<slug>/body.html.inc`; the first entry's equations are native MathML. The same build and validation commands regenerate and check the section, article pages, shared feed and sitemap. Notes have their own article metadata and do not enter the preprint count.

The Golden–Thompson page records the reported HAL moderation status on 2 November 2026.

## Continuity

Keep a second clone of this Git repository and archive substantive site releases, including rendered HTML, source data and checksums. The paper archives remain at Zenodo. A second trusted administrator and optional independent mirror can be added after the owner chooses them.


## Scientific discovery and validation

The generator embeds Schema.org JSON-LD, ORCID author identity, Open Graph metadata and RSS autodiscovery while retaining the existing Highwire citation tags. Research preprints are explicitly identified; revised records use their actual version date without inventing a first-publication date. The RSS 2.0 feed is at https://vaseghisam.github.io/rss.xml. Each item identifies the cited version DOI and links to the catalogue paper page. Dates in the feed represent the version-record dates, not verified publication times.

After any edit, run `python3 build.py` and `python3 validate_site.py` before committing. The latter is read-only and checks the rendered files against the catalogue, canonical URLs, scholarly tags, internal links, RSS, sitemap, edition links, absence of local PDFs and the SHA256 manifest.

The public IndexNow key is `178c9847eb73a2eac78eb75ddc3c20ca.txt`. The read-only GitHub Actions workflow **Site discovery and validation** runs after pushes to main. It validates the committed site, waits for changed public pages and the key to match the committed bytes, then sends one batch of changed canonical URLs to IndexNow. Deleted URLs are verified as absent. It does not notify Google Scholar or guarantee indexing. The workflow does not change GitHub Pages hosting or write to the repository. If a submission fails or deployment is delayed, rerun the workflow after deployment, using the previous full commit SHA if needed. Avoid repeated submissions of unchanged URLs. Inspect the response and submission history in Bing Webmaster Tools. The sitemap remains the complete inventory.

The verification file, analytics snippet and IndexNow key must be retained during future site regeneration and restoration. Change the key and host explicitly when relocating the site. No private credentials are required by the workflow.

## Updating a preprint

Keep the existing slug and match the Zenodo family by `concept_doi`. Verify the edition DOI, title, version, date, licence and record URL. Store editions newest first. Use the edition DOI for citations and the concept DOI for the latest link. Refresh `release_note` on each revision or remove it. Check related papers, run the build, validation and regression tests, then commit the regenerated pages, feed, catalogue state and `SHA256SUMS`. Verify the live links after deployment.

## Journal acceptance and publication milestones

Add `accepted` only after a documented acceptance. Use `journal` and the ISO `confirmed_date` of acceptance confirmation. This date must not be presented as the formal decision date if the latter is unknown. Add `published` only when the journal article is verifiably public, with `journal`, ISO publication `date`, full `citation` and journal `doi`. For an article in press, use the online publication date and set `in_press` to the publisher’s version label (for example, `Journal Pre-proof`). Remove `in_press` and update the citation when the final version appears. Retain the acceptance milestone when a published milestone is added. Neither milestone changes the Zenodo edition, its DOI, its date, the preprint citation, or the preprint count. No empty milestone fields or acceptance/publication counters are used. Where the accepted version differs from the archived preprint, explain this in `status_note`. The catalogue card and detail page display actual milestones, and the published milestone links to the journal article. Keep article PDFs and full text off the website.

At acceptance, add a concise status note to the existing Zenodo record metadata without replacing the deposit or creating a new version. At journal publication, link the published article DOI and citation in Zenodo metadata (relation `IsVersionOf` for the preprint); preserve the preprint's original date and DOI. Check journal rights before separately depositing an accepted manuscript. On ResearchGate, retain the preprint and associate the verified published journal article through Add published version; only share full text when allowed. Record dates and evidence in the MKCP publication tracker.

## Homepage illustration

The approved artwork uses `assets/mathematical-connections.gif` (animated) and `assets/mathematical-connections.jpg` (static). The static image loads without JavaScript and for visitors who prefer reduced motion. The unobtrusive play/pause button lets visitors control the animation. Both assets are included in the preservation manifest. This is a presentation change and does not change the catalogue content date.
 The homepage uses content-hash query strings for its stylesheet and script so a browser cannot reuse a stale presentation file after a change.
