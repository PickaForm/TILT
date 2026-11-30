"""Collect direct full-resolution image links for all requested issues."""

import argparse
import concurrent.futures
import gzip
import json
import re
import time
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
COLLECTIONS = json.loads((ROOT / "source" / "collections.json").read_text(encoding="utf-8"))
COLLECTIONS.append({"slug": "tilt", "name": "Tilt", "issues": 139})
parser = argparse.ArgumentParser()
parser.add_argument('slugs', nargs='*')
requested = set(parser.parse_args().slugs)
if requested:
    COLLECTIONS = [collection for collection in COLLECTIONS if collection['slug'] in requested]
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".tif", ".tiff")


def source_for(slug):
    return ROOT / "tilt" / "source" if slug == "tilt" else ROOT / "source" / slug


def parse_images(html, page_url):
    soup = BeautifulSoup(html, "html.parser")
    images = []
    seen = set()
    for anchor in soup.select("a[href]"):
        href = urljoin(page_url, anchor["href"].strip())
        parsed = urlsplit(href)
        if parsed.hostname != "download.abandonware.org" or not parsed.path.lower().endswith(IMAGE_EXTENSIONS):
            continue
        preview = anchor.find("img")
        if not preview or "/min/" not in (preview.get("src") or ""):
            continue
        if href in seen:
            continue
        seen.add(href)
        images.append({"url": href, "filename": unquote(Path(parsed.path).name)})
    return images


def fetch(issue):
    url = issue["source_page"]
    for attempt in range(4):
        try:
            response = requests.get(url, timeout=75)
            response.raise_for_status()
            return issue["id"], parse_images(response.content, url), None
        except requests.RequestException as error:
            if attempt == 3:
                return issue["id"], [], str(error)
            time.sleep(2 ** attempt)


def save_albums(destination, albums):
    with gzip.open(destination, 'wt', encoding='utf-8', compresslevel=9) as stream:
        json.dump(albums, stream, ensure_ascii=False)


for collection in COLLECTIONS:
    slug = collection["slug"]
    source = source_for(slug)
    issues = json.loads((source / "inventory.json").read_text(encoding="utf-8"))
    if slug == 'amiga-news':
        issues = [issue for issue in issues if issue['listing_page'] != 8]
    destination = source / "albums.json.gz"
    if destination.exists():
        with gzip.open(destination, 'rt', encoding='utf-8') as stream:
            albums = json.load(stream)
    else:
        albums = {}
    pending = [issue for issue in issues if issue["id"] not in albums]
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        for index, (issue_id, images, error) in enumerate(executor.map(fetch, pending), 1):
            albums[issue_id] = images
            if error:
                errors.append({"id": issue_id, "error": error})
            if index % 25 == 0:
                save_albums(destination, albums)
                print(f"{slug}: {index}/{len(pending)} albums", flush=True)
    save_albums(destination, albums)
    print(f"{slug}: {len(albums)} albums, {sum(len(x) for x in albums.values())} image links, {sum(not x for x in albums.values())} empty, {len(errors)} errors", flush=True)
    if errors:
        (source / "album-errors.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")
