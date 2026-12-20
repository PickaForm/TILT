"""Collect ST Magazine issue and album metadata without downloading scans."""

import gzip
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "source" / "st-magazine"
SITE = "https://www.abandonware-magazines.org/"
IMAGE_ROOT = "https://download.abandonware.org/magazines/ST Magazine/"
# Some albums label each landscape scan with one number. Others contain
# individual portrait pages; all remaining albums label physical spreads.
INDEXED_SPREADS = {10, 11, 12, 13, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 35}
SINGLE_PAGES = {5, 67, 72, 73, 79, 96, 99, 110, 118}


def get(url):
    response = requests.get(url, timeout=40)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def listing(page):
    soup = get(f"{SITE}affiche_mag.php?mag=6&page={page}")
    issues = []
    for link in soup.find_all("a", href=True):
        href = link["href"]
        image = link.find("img")
        if "album=oui" not in href or not image or "petitescouvertures/ST Magazine/" not in image.get("src", ""):
            continue
        number = parse_qs(urlsplit(href).query)["num"][0]
        title = link.find_parent("div").get_text(" ", strip=True)
        issue_number = re.search(r"Numéro\s+(HS\s*\d+|\d+)", title)
        if not issue_number:
            raise ValueError(f"Unknown issue title: {title}")
        token = issue_number[1]
        download = link.find_parent("table").find("a", href=re.compile(r"download\.php\?num="))
        size = re.search(r"(\d+(?:[,.]\d+)?)\s*Mo", download.get("title", "")) if download else None
        record = {
            "id": number,
            "title": title,
            "listing_page": page,
            "source_page": urljoin(SITE, href),
            "cover_url": urljoin(SITE, image["src"]),
            "download_url": urljoin(SITE, download["href"]) if download else None,
            "size_mb_listed": float(size.group(1).replace(",", ".")) if size else None,
        }
        if token.startswith("HS") or int(token) in SINGLE_PAGES:
            record["sourceScanLayout"] = "single-pages"
        elif int(token) in INDEXED_SPREADS:
            record["sourceScanLayout"] = "numbered-spreads"
        issues.append(record)
    return issues


def album(issue):
    soup = get(issue["source_page"])
    files = []
    for link in soup.find_all("a", href=True):
        url = link["href"].strip()
        if url.startswith(IMAGE_ROOT) and link.find("img"):
            files.append({"url": url, "filename": unquote(urlsplit(url).path.rsplit("/", 1)[-1])})
    if not files:
        raise ValueError(f"No album scans for {issue['id']} ({issue['title']})")
    return issue["id"], files


def main():
    with ThreadPoolExecutor(max_workers=4) as executor:
        listing_pages = list(executor.map(listing, range(1, 9)))
    inventory = [issue for page in listing_pages for issue in page]
    if len(inventory) != 128 or len({issue["id"] for issue in inventory}) != len(inventory):
        raise ValueError("Issue count or IDs differ from the source listing")
    print(f"Found {len(inventory)} ST Magazine issues", flush=True)
    albums = {}
    with ThreadPoolExecutor(max_workers=6) as executor:
        tasks = {executor.submit(album, issue): issue for issue in inventory}
        for done, task in enumerate(as_completed(tasks), 1):
            number, files = task.result()
            albums[number] = files
            if done % 20 == 0 or done == len(tasks):
                print(f"  Albums: {done}/{len(tasks)}", flush=True)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / "inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with gzip.open(DEST / "albums.json.gz", "wt", encoding="utf-8", compresslevel=9) as output:
        json.dump({issue["id"]: albums[issue["id"]] for issue in inventory}, output, ensure_ascii=False)
    (DEST / "scan-notes.json").write_text("{}\n", encoding="utf-8")
    print(f"Saved {sum(map(len, albums.values()))} scan links to {DEST}")


if __name__ == "__main__":
    main()
