#!/usr/bin/env python3
"""Refresh _data/citations.yml from the public Google Scholar profile page.

The publication badges in _bibliography/papers.bib (`google_scholar_id`) read
their counts from this file, and the CV page reads it through a shields.io
badge. Uses only the standard library, makes one request, and rewrites the
file only when a count changes, so a scheduled run that finds nothing new
leaves no commit behind.

If Google Scholar refuses the request (it sometimes blocks CI runners), the
script prints a warning and exits 0, leaving the last good counts in place.
"""

import datetime
import html
import os
import re
import sys
import urllib.request

import yaml

OUTPUT_FILE = "_data/citations.yml"
SOCIALS_FILE = "_data/socials.yml"


def warn(message: str) -> None:
    # Shows up as an annotation on the GitHub Actions run.
    print(f"::warning::{message}")


def main() -> int:
    with open(SOCIALS_FILE, encoding="utf-8") as f:
        user = yaml.safe_load(f)["scholar_userid"]

    url = f"https://scholar.google.com/citations?user={user}&hl=en&cstart=0&pagesize=100"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            page = response.read().decode("utf-8", "replace")
    except Exception as error:  # network error, 429, captcha redirect...
        warn(f"Could not fetch the Google Scholar profile: {error}. Keeping the current counts.")
        return 0

    papers = {}
    for row in re.findall(r'<tr class="gsc_a_tr">.*?</tr>', page, re.S):
        key = re.search(r"citation_for_view=([^\"&]+)", row)
        title = re.search(r'class="gsc_a_at">(.*?)</a>', row, re.S)
        if not key or not title:
            continue
        count = re.search(r'class="gsc_a_ac gs_ibl">(\d*)<', row)
        year = re.search(r'class="gsc_a_h gsc_a_hc gs_ibl">(\d*)<', row)
        papers[html.unescape(key.group(1))] = {
            "title": html.unescape(title.group(1)).strip(),
            "year": year.group(1) if year and year.group(1) else "",
            "citations": int(count.group(1)) if count and count.group(1) else 0,
        }

    if not papers:
        warn("The Google Scholar page had no publications (probably a captcha page). Keeping the current counts.")
        return 0

    existing = {}
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            existing = yaml.safe_load(f) or {}

    if existing.get("papers") == papers:
        print(f"No citation changes ({len(papers)} papers).")
        return 0

    data = {
        "metadata": {"last_updated": datetime.date.today().isoformat()},
        "papers": papers,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=True, width=1000)
    for key, paper in sorted(papers.items(), key=lambda item: -item[1]["citations"]):
        print(f"{paper['citations']:>5}  {paper['title']}")
    print(f"Updated {OUTPUT_FILE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
