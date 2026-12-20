"""Add Micro 7 to the SPA using remote scans and physical page slots."""

import gzip
import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
MAGAZINE = SOURCE / "micro-7"
PRESENTATION = "https://www.abandonware-magazines.org/affiche_mag.php?mag=41&page=presentation"
HEADING = "Les micros avaient tout à raconter."
INTRO = (
    "De 1983 à 1985, Micro 7 accompagnait la découverte des ordinateurs familiaux : "
    "tests de machines et de logiciels, dossiers, jeux et programmes à essayer soi-même. "
    "Retrouvez ces pages où chaque nouveau micro promettait un monde à explorer."
)
PAGE_PATTERN = re.compile(r"page[ _-]*(\d{1,4})(?:[ _-]*(?:et|&|-)[ _-]*(?:page[ _-]*)?(\d{1,4}))?", re.I)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_issue(record, album, notes):
    match = re.fullmatch(r"Numéro\s+(HS\s*\d+|\d+)\s+-\s+(.+)", record["title"])
    if not match:
        raise ValueError(f"Unknown title: {record['title']}")
    token, date = match.groups()
    special = token.startswith("HS")
    slug = f"HS-{int(re.search(r'[0-9]+', token)[0]):02d}" if special else token.zfill(3)
    label = f"HS {slug[-2:]}" if special else f"N° {slug}"
    year = re.search(r"(19\d{2})", date)
    if not year:
        raise ValueError(f"Missing year: {record['title']}")
    layout = record["sourceScanLayout"]
    if layout not in {"single-pages", "labeled-spreads"}:
        raise ValueError(f"Unknown scan layout: {slug}/{layout}")

    singles, spreads = {}, []
    for file in album:
        match = PAGE_PATTERN.search(file["filename"])
        if not match:
            continue  # Subscription cards and other ancillary artwork.
        first = int(match[1])
        second = int(match[2]) if match[2] else None
        if second is None:
            if first in singles:
                raise ValueError(f"Duplicate scan: {slug}/{first}")
            singles[first] = file
        else:
            if second != first + 1:
                raise ValueError(f"Nonconsecutive spread: {slug}/{file['filename']}")
            spreads.append((first, second, file))
    positions = {number: (file, 0) for number, file in singles.items()}
    for left, right, file in spreads:
        # N° 11 includes separate, better scans of pages 16 and 17 as well as a spread.
        if left in positions and right in positions:
            continue
        if left in positions or right in positions:
            raise ValueError(f"Conflicting spread: {slug}/{file['filename']}")
        positions[left] = (file, 1)
        positions[right] = (file, 2)
    if layout == "single-pages" and slug != "011" and spreads:
        raise ValueError(f"Unexpected spread in {slug}")
    last = max(positions)
    if last % 2:
        last += 1
    base = album[0]["url"].rsplit("/", 1)[0] + "/"
    files, file_index, pages = [], {}, []
    for slot in range(1, last + 1):
        entry = positions.get(slot)
        if entry is None:
            pages.append(None)
            continue
        file, side = entry
        url = file["url"]
        if url not in file_index:
            file_index[url] = len(files)
            files.append(url[len(base):] if url.startswith(base) else url)
        pages.append(file_index[url] * 3 + side)
    selected = {file["url"] for file, _ in positions.values()}
    extras = [{"name": file["filename"], "src": file["url"]}
              for file in album if file["url"] not in selected]
    issue = {
        "slug": slug, "label": label, "date": date, "year": int(year[1]),
        "kind": "special" if special else "regular",
        "cover": record["cover_url"], "source": record["source_page"],
        "base": base, "files": files, "pages": pages,
    }
    if extras:
        issue["extras"] = extras
    if slug in notes:
        issue["notes"] = [{"name": "Archive partielle", "text": notes[slug]}]
    return issue


def main():
    inventory = read_json(MAGAZINE / "inventory.json")
    with gzip.open(MAGAZINE / "albums.json.gz", "rt", encoding="utf-8") as source:
        albums = json.load(source)
    notes = read_json(MAGAZINE / "scan-notes.json")
    issues = [build_issue(record, albums[record["id"]], notes) for record in inventory]
    if len(issues) != 14 or len({issue["slug"] for issue in issues}) != len(issues):
        raise ValueError("Issue count or slugs do not match the source listing")
    collection = {
        "slug": "micro-7", "name": "Micro 7", "period": "1983–1985",
        "cover": issues[0]["cover"], "heading": HEADING, "intro": INTRO,
        "presentation": PRESENTATION, "issues": issues,
    }
    path = ROOT / "data.js"
    catalogue = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip(" ;\n"))
    catalogue = [item for item in catalogue if item["slug"] != "micro-7"]
    catalogue.insert(next(i for i, item in enumerate(catalogue) if item["slug"] == "micronews"), collection)
    path.write_text("window.MAGAZINE_DATA=" + json.dumps(catalogue, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")

    collections = read_json(SOURCE / "collections.json")
    collections = [item for item in collections if item["slug"] != "micro-7"]
    collections.insert(next(i for i, item in enumerate(collections) if item["slug"] == "micronews"), {
        "slug": "micro-7", "name": "Micro 7", "mag_id": 41,
        "pages": 2, "issues": len(issues),
        "listed_gib": round(sum(record["size_mb_listed"] or 0 for record in inventory) / 1024, 2),
    })
    write_json(SOURCE / "collections.json", collections)
    editorial = read_json(SOURCE / "editorial.json")
    editorial["micro-7"] = {"title": HEADING, "intro": INTRO, "source": PRESENTATION}
    write_json(SOURCE / "editorial.json", editorial)
    missing = Counter(issue["slug"] for issue in issues for page in issue["pages"] if page is None)
    print(f"Built {len(issues)} issues, {sum(len(issue['pages']) for issue in issues)} page slots")
    print("Missing scans:", dict(missing))
    print("Extra scans:", {issue["slug"]: len(issue["extras"]) for issue in issues if issue.get("extras")})


if __name__ == "__main__":
    main()
