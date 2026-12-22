#!/usr/bin/env python3
"""Notify IndexNow of changed canonical pages only after they are live."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from build import BASE, ROOT
from discovery import INDEXNOW_KEY

ENDPOINT = "https://api.indexnow.org/indexnow"
KEY_PATH = INDEXNOW_KEY + ".txt"
FOOTER_DATE = re.compile(r'(?<=<span class="muted">Catalogue updated )\d{1,2} [A-Za-z]+ \d{4}(?=</span>)')


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def changed(before):
    if not before or before == "0" * 40:
        before = git("rev-parse", "HEAD^")
    if not re.fullmatch(r"[0-9a-f]{40}", before):
        raise SystemExit("Supply the full previous commit SHA.")
    changes = git("diff", "--name-status", "--no-renames", before, "HEAD").splitlines()
    pages, assets, notify = set(), set(), set()
    for change in changes:
        status, path = change.split("\t", 1)
        if path in {"index.html", "research-notes/index.html"} or re.fullmatch(
            r"(?:papers|research-notes)/[^/]+/index\.html", path
        ):
            pages.add(path)
            # Verify all changed pages, but a shared date alone is not a new article.
            if status == "M":
                old = git("show", f"{before}:{path}")
                new = (ROOT / path).read_text(encoding="utf-8").strip()
                if FOOTER_DATE.sub("", old) == FOOTER_DATE.sub("", new):
                    continue
            notify.add(path)
        elif re.fullmatch(r"papers/[^/]+/[^/]+\.pdf", path):
            page = str(Path(path).parent / "index.html")
            pages.add(page)
            notify.add(page)
            assets.add(path)
    return sorted(pages), sorted(assets), sorted(notify)


def public_url(path):
    if path == "index.html":
        return BASE + "/"
    if path.endswith("/index.html"):
        return BASE + "/" + quote(path[:-len("index.html")])
    return BASE + "/" + quote(path)


def live(path, revision):
    local = ROOT / path
    url = public_url(path) + "?mkcp_verify=" + revision
    try:
        req = Request(url, headers={"User-Agent": "MKCP-site-validation/1.0",
                                    "Accept-Encoding": "identity", "Cache-Control": "no-cache"})
        with urlopen(req, timeout=12) as response:
            if urlsplit(response.geturl()).netloc != urlsplit(BASE).netloc:
                return False
            return local.is_file() and response.status == 200 and response.read() == local.read_bytes()
    except HTTPError as exc:
        return not local.exists() and exc.code in (404, 410)
    except (URLError, TimeoutError, OSError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", default="", help="Previous full commit SHA (default: HEAD parent)")
    args = parser.parse_args()
    pages, assets, notify = changed(args.before)
    if not pages:
        print("No changed canonical content pages; no IndexNow request.")
        return
    revision = git("rev-parse", "HEAD")
    pending = sorted(set(pages + assets + [KEY_PATH]))
    deadline = time.monotonic() + 360
    while pending and time.monotonic() < deadline:
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda p: live(p, revision), pending))
        pending = [p for p, ok in zip(pending, results) if not ok]
        if pending:
            print(f"Waiting for public deployment: {len(pending)} files not yet verified.", flush=True)
            time.sleep(15)
    if pending:
        raise SystemExit("No URLs submitted: public deployment could not be verified: " + ", ".join(pending))
    if not notify:
        print("Verified catalogue date changes only. No IndexNow request.")
        return
    urls = [public_url(p) for p in notify]
    payload = {"host": urlsplit(BASE).netloc, "key": INDEXNOW_KEY,
               "keyLocation": public_url(KEY_PATH), "urlList": urls}
    request = Request(ENDPOINT, data=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "application/json; charset=utf-8",
                               "User-Agent": "MKCP-IndexNow/1.0"}, method="POST")
    try:
        with urlopen(request, timeout=30) as response:
            status = response.status
    except HTTPError as exc:
        raise SystemExit(f"IndexNow HTTP {exc.code}: {exc.read(500).decode('utf-8', 'replace')}")
    if status not in (200, 202):
        raise SystemExit(f"Unexpected IndexNow response: {status}")
    print(f"IndexNow HTTP {status}: {len(urls)} URLs received; indexing is not guaranteed.")


if __name__ == "__main__":
    main()
