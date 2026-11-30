"""Inventory magazine issues and covers from the source catalogue."""

import argparse
import concurrent.futures
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.abandonware-magazines.org/"
COLLECTIONS = [
    ("amiga-news", "Amiga News", 18),
    ("amstar", "Amstar", 24),
    ("amstrad-100", "Amstrad 100%", 23),
    ("amstrad-magazine", "Amstrad Magazine", 21),
    ("am-mag", "Am Mag", 25),
    ("atari-1st", "Atari 1ST", 4),
    ("atari-magazine", "Atari Magazine", 5),
    ("cpc", "CPC", 17),
    ("gen-4", "Génération 4", 27),
    ("joystick", "Joystick", 30),
    ("micronews", "Micronews", 8),
]


def fetch(url):
    response = requests.get(url, headers={"User-Agent": "MagazineArchive/1.0 (personal archival project)"}, timeout=60)
    response.raise_for_status()
    return response.content


def catalogue_url(mag_id, page):
    return f"{BASE}affiche_mag.php?mag={mag_id}&page={page}"


def pages_for(mag_id, html):
    soup = BeautifulSoup(html, "html.parser")
    pages = set()
    for anchor in soup.select("a[href]"):
        parsed = urlsplit(urljoin(catalogue_url(mag_id, 1), anchor["href"]))
        if not parsed.path.endswith("affiche_mag.php"):
            continue
        query = parse_qs(parsed.query)
        if query.get("mag") == [str(mag_id)]:
            for value in query.get("page", []):
                if value.isdigit():
                    pages.add(int(value))
    return sorted(pages or [1])


def parse_issue(mag_id, page, card):
    album = card.select_one('a[href*="album=oui"]')
    cover = card.select_one('img[src*="images_petitescouvertures/"]')
    if not album or not cover:
        return None
    issue_match = re.search(r"[?&]num=(\d+)", album["href"])
    if not issue_match:
        return None
    issue_id = issue_match.group(1)
    title = re.sub(r"\s+", " ", card.get_text(" ", strip=True)).strip()
    download = card.select_one('a[href*="download.php?num="]')
    download_title = download.get("title", "") if download else ""
    size_match = re.search(r"([\d.,]+)\s*(Mo|Go|Ko)", download_title, re.I)
    size_mb = None
    if size_match:
        amount = float(size_match.group(1).replace(",", "."))
        size_mb = amount * {"go": 1024, "mo": 1, "ko": 1 / 1024}[size_match.group(2).lower()]
    return {
        "id": issue_id,
        "title": title,
        "listing_page": page,
        "source_page": f"{BASE}affiche_mag.php?mag={mag_id}&num={issue_id}&album=oui",
        "cover_url": urljoin(BASE, cover["src"]),
        "download_url": urljoin(BASE, download["href"]) if download else None,
        "size_mb_listed": size_mb,
        "archive_urls": [],
    }


def inventory_collection(collection):
    slug, name, mag_id = collection
    source = ROOT / "source" / slug
    source.mkdir(parents=True, exist_ok=True)
    first = fetch(catalogue_url(mag_id, 1))
    pages = pages_for(mag_id, first)
    html_by_page = {1: first}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        futures = {executor.submit(fetch, catalogue_url(mag_id, page)): page for page in pages if page != 1}
        for future in concurrent.futures.as_completed(futures):
            html_by_page[futures[future]] = future.result()
    issues = []
    seen = set()
    for page in sorted(html_by_page):
        html = html_by_page[page]
        (source / f"catalogue-{page}.html").write_bytes(html)
        soup = BeautifulSoup(html, "html.parser")
        for cover in soup.select('img[src*="images_petitescouvertures/"]'):
            card = cover.find_parent("div", align="center")
            if not card:
                continue
            issue = parse_issue(mag_id, page, card)
            if issue and issue["id"] not in seen:
                seen.add(issue["id"])
                issues.append(issue)
    (source / "inventory.json").write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")
    total_mb = sum(item["size_mb_listed"] or 0 for item in issues)
    print(f"{name}: {len(pages)} catalogue pages, {len(issues)} issues, {total_mb / 1024:.2f} GiB listed, {sum(x['download_url'] is None for x in issues)} without ZIP link", flush=True)
    return {"slug": slug, "name": name, "mag_id": mag_id, "pages": len(pages), "issues": len(issues), "listed_gib": round(total_mb / 1024, 2)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('slugs', nargs='*', help='Collections to refresh; all if omitted')
    args = parser.parse_args()
    requested = set(args.slugs) if args.slugs else {slug for slug, _, _ in COLLECTIONS}
    unknown = requested - {slug for slug, _, _ in COLLECTIONS}
    if unknown:
        parser.error(f'Unknown collections: {", ".join(sorted(unknown))}')
    selected = [collection for collection in COLLECTIONS if collection[0] in requested]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        fresh = {result['slug']: result for result in executor.map(inventory_collection, selected)}
    path = ROOT / 'source/collections.json'
    existing = {item['slug']: item for item in json.loads(path.read_text(encoding='utf-8'))} if path.exists() else {}
    existing.update(fresh)
    results = [existing[slug] for slug, _, _ in COLLECTIONS if slug in existing]
    path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print('TOTAL', sum(x['issues'] for x in results), 'listed entries')
