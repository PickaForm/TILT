"""Collect Hebdogiciel listing and album metadata from Abandonware Magazines.

Run once with ``python tools/import_hebdogiciel.py``. No scans or ZIPs are saved.
"""

import gzip
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "source" / "hebdogiciel"
SITE = "https://www.abandonware-magazines.org/"
IMAGE_ROOT = "https://download.abandonware.org/magazines/Hebdogiciel/"


def get(url):
    response = requests.get(url, timeout=40)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def listing(page):
    soup = get(f"{SITE}affiche_mag.php?mag=7&page={page}")
    issues = []
    for link in soup.find_all("a", href=True):
        href = link["href"]
        image = link.find("img")
        if "album=oui" not in href or not image or "petitescouvertures/Hebdogiciel/" not in image.get("src", ""):
            continue
        number = parse_qs(urlsplit(href).query)["num"][0]
        title = link.find_parent("div").get_text(" ", strip=True)
        download = link.find_parent("table").find("a", href=re.compile(r"download\.php\?num="))
        size = re.search(r"(\d+(?:[,.]\d+)?)\s*Mo", download.get("title", "")) if download else None
        issues.append({
            "id": number,
            "title": title,
            "listing_page": page,
            "source_page": urljoin(SITE, href),
            "cover_url": urljoin(SITE, image["src"]),
            "download_url": urljoin(SITE, download["href"]) if download else None,
            "size_mb_listed": float(size.group(1).replace(",", ".")) if size else None,
        })
    return issues


def album(issue):
    soup = get(issue["source_page"])
    files = []
    for link in soup.find_all("a", href=True):
        url = link["href"].strip()
        if not url.startswith(IMAGE_ROOT) or not link.find("img"):
            continue
        files.append({"url": url, "filename": unquote(urlsplit(url).path.rsplit("/", 1)[-1])})
    if not files:
        raise ValueError(f"No album scans for {issue['id']} ({issue['title']})")
    return issue["id"], files


def main():
    with ThreadPoolExecutor(max_workers=4) as executor:
        listing_pages = list(executor.map(listing, range(1, 10)))
    inventory = [issue for page in listing_pages for issue in page]
    if len({issue["id"] for issue in inventory}) != len(inventory):
        raise ValueError("Duplicate issue IDs in listing")
    print(f"Found {len(inventory)} Hebdogiciel issues")
    for page, issues in enumerate(listing_pages, 1):
        print(f"  Listing page {page}: {len(issues)} issues")
    albums = {}
    with ThreadPoolExecutor(max_workers=6) as executor:
        tasks = {executor.submit(album, issue): issue for issue in inventory}
        for done, task in enumerate(as_completed(tasks), 1):
            number, files = task.result()
            albums[number] = files
            if done % 25 == 0 or done == len(tasks):
                print(f"  Albums: {done}/{len(tasks)}", flush=True)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / "inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with gzip.open(DEST / "albums.json.gz", "wt", encoding="utf-8", compresslevel=9) as output:
        json.dump({issue["id"]: albums[issue["id"]] for issue in inventory}, output, ensure_ascii=False)
    (DEST / "scan-notes.json").write_text("{}\n", encoding="utf-8")
    print(f"Saved {sum(map(len, albums.values()))} scan links to {DEST}")


if __name__ == "__main__":
    main()
