"""Collect Arcades, Commodore Revue and Jeux & Stratégie album links.

Only catalogue metadata is stored; scans stay on the original site.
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
SITE = "https://www.abandonware-magazines.org/"
CONFIG = {
    "arcades-hebdo": (203, [1]),
    "commodore-revue": (58, [1, 2]),
    "jeux-et-strategie": (185, [1, 2, 3, 4, 5]),
}


def get(url):
    response = requests.get(url, timeout=45)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def listing(mag_id, page):
    soup = get(f"{SITE}affiche_mag.php?mag={mag_id}&page={page}")
    issues = []
    for link in soup.find_all("a", href=True):
        href = link["href"]
        image = link.find("img")
        if "album=oui" not in href or not image or "petitescouvertures/" not in image.get("src", ""):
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


def album(record):
    soup = get(record["source_page"])
    files = []
    for link in soup.find_all("a", href=True):
        url = link["href"].strip()
        if not url.startswith("https://download.abandonware.org/magazines/") or not link.find("img"):
            continue
        files.append({"url": url, "filename": unquote(urlsplit(url).path.rsplit("/", 1)[-1])})
    if not files:
        raise ValueError(f"No scans for {record['title']}")
    return record["id"], files


def main():
    for slug, (mag_id, page_numbers) in CONFIG.items():
        with ThreadPoolExecutor(max_workers=5) as executor:
            listings = list(executor.map(lambda page: listing(mag_id, page), page_numbers))
        inventory = [record for page in listings for record in page]
        if len(inventory) != len({record["id"] for record in inventory}):
            raise ValueError(f"Duplicate IDs in {slug}")
        print(f"{slug}: {len(inventory)} issues; pages {[len(page) for page in listings]}", flush=True)
        albums = {}
        with ThreadPoolExecutor(max_workers=6) as executor:
            tasks = {executor.submit(album, record): record for record in inventory}
            for done, task in enumerate(as_completed(tasks), 1):
                number, files = task.result()
                albums[number] = files
                if done % 15 == 0 or done == len(tasks):
                    print(f"  albums {done}/{len(tasks)}", flush=True)
        target = ROOT / "source" / slug
        target.mkdir(parents=True, exist_ok=True)
        prior_inventory = target / "inventory.json"
        if prior_inventory.exists():
            previous = {record["id"]: record for record in json.loads(prior_inventory.read_text(encoding="utf-8"))}
            for record in inventory:
                # Editorial scan layout is verified manually and must survive
                # a refresh of the source site's listing.
                prior = previous.get(record["id"], {})
                if "scanLayout" in prior:
                    record["scanLayout"] = prior["scanLayout"]
        (target / "inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        with gzip.open(target / "albums.json.gz", "wt", encoding="utf-8", compresslevel=9) as output:
            json.dump({record["id"]: albums[record["id"]] for record in inventory}, output, ensure_ascii=False)
        notes = target / "scan-notes.json"
        if not notes.exists():
            notes.write_text("{}\n", encoding="utf-8")
        print(f"  scan links {sum(map(len, albums.values()))}", flush=True)


if __name__ == "__main__":
    main()
