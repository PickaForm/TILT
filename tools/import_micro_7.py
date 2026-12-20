"""Collect Micro 7 listing and album metadata without downloading scans."""

import gzip
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "source" / "micro-7"
SITE = "https://www.abandonware-magazines.org/"
IMAGE_ROOT = "https://download.abandonware.org/magazines/Micro 7/"
CAHIER_NOTE = (
    "Un commentaire de lecteur sur la fiche source signale l'absence du cahier "
    "de programmation dans cette numérisation. Sa pagination n'est pas précisée."
)


def get(url):
    response = requests.get(url, timeout=40)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def listing(page):
    soup = get(f"{SITE}affiche_mag.php?mag=41&page={page}")
    issues = []
    for link in soup.find_all("a", href=True):
        href = link["href"]
        image = link.find("img")
        if "album=oui" not in href or not image or "petitescouvertures/Micro 7/" not in image.get("src", ""):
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
            "sourceScanLayout": "labeled-spreads" if page == 2 else "single-pages",
        })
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
    with ThreadPoolExecutor(max_workers=2) as executor:
        listing_pages = list(executor.map(listing, (1, 2)))
    inventory = [issue for page in listing_pages for issue in page]
    if len(inventory) != 14 or len({issue["id"] for issue in inventory}) != len(inventory):
        raise ValueError("Issue count or IDs differ from the source listing")
    albums = {}
    with ThreadPoolExecutor(max_workers=5) as executor:
        tasks = {executor.submit(album, issue): issue for issue in inventory}
        for done, task in enumerate(as_completed(tasks), 1):
            number, files = task.result()
            albums[number] = files
            print(f"Albums: {done}/{len(tasks)}", flush=True)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / "inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with gzip.open(DEST / "albums.json.gz", "wt", encoding="utf-8", compresslevel=9) as output:
        json.dump({issue["id"]: albums[issue["id"]] for issue in inventory}, output, ensure_ascii=False)
    (DEST / "scan-notes.json").write_text(
        json.dumps({number: CAHIER_NOTE for number in ("020", "021", "028", "029")},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Saved {sum(map(len, albums.values()))} scan links to {DEST}")


if __name__ == "__main__":
    main()
