"""Add ST Magazine to the SPA using remote scans and physical page slots."""

import gzip
import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
MAGAZINE = SOURCE / "st-magazine"
PRESENTATION = "https://www.abandonware-magazines.org/affiche_mag.php?mag=6&page=presentation"
HEADING = "L'Atari ST avait son rendez-vous."
INTRO = (
    "De 1985 à 1998, ST Magazine suivait les Atari ST, STE, TT et Falcon : actualité, "
    "jeux, création, programmation et conseils pour aller plus loin avec sa machine. "
    "Retrouvez le plaisir de découvrir, numéro après numéro, tout ce que ces micros savaient faire."
)

# Corrections to scan filenames that would otherwise duplicate or skip a page.
# Keys are (issue, original first page, original second page).
PAIR_CORRECTIONS = {
    ("006", 1, 1): (2, 3),
    ("016", 6, 17): (16, 17),
    ("019", 157, 158): (158, 159),
    ("020", 130, 132): (130, 131),
    ("036", 192, 293): (192, 193),
    ("044", 10, 181): (180, 181),
    ("053", 92, 92): (92, 93),
    ("055", 80, 82): (80, 81),
    ("064", 80, 89): (80, 81),
    ("069", 15, 17): (16, 17),
    ("078", 4, 3): (4, 5),
    ("092", 52, 54): (52, 53),
    ("097", 70, 72): (70, 71),
    ("100", 6, 4): (6, 7),
    ("103", 20, 11): (20, 21),
    ("109", 4, 4): (4, 5),
    ("111", 40, 21): (40, 41),
    ("111", 57, 78): (56, 57),
    ("112", 62, 64): (62, 63),
    ("116", 2, 4): (2, 3),
    ("117", 5, 59): (58, 59),
    ("121", 82, 82): (82, 83),
    ("124", 14, 16): (14, 15),
    ("125", 44, 46): (44, 45),
}
PAGE_PATTERN = re.compile(r"page\s*(\d{1,4})(?:\s*(?:et|&|-)\s*(?:page\s*)?(\d{1,4}))?", re.I)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def scan_number(file):
    match = PAGE_PATTERN.search(file["filename"])
    if not match:
        return None
    return int(match[1]), int(match[2]) if match[2] else None


def issue_positions(slug, album, layout):
    positions = {}
    selected = set()

    def put(slot, file, side=0):
        if slot < 1 or slot in positions:
            raise ValueError(f"Duplicate or invalid page {slug}:{slot} in {file['filename']}")
        positions[slot] = (file, side)
        selected.add(file["url"])

    if layout == "numbered-spreads":
        scans = {}
        for file in album:
            if file["filename"].lower().endswith("001c.jpg"):
                continue  # Alternate cover scan.
            number = scan_number(file)
            if number:
                if number[1] is not None or number[0] in scans:
                    raise ValueError(f"Unexpected indexed scan: {slug}/{file['filename']}")
                scans[number[0]] = file
        last_scan = max(scans)
        put(1, scans[1])
        for number, file in scans.items():
            if 1 < number < last_scan:
                put(number * 2 - 2, file, 1)
                put(number * 2 - 1, file, 2)
        put(last_scan * 2 - 2, scans[last_scan])
        return positions, selected

    if layout == "single-pages":
        for file in album:
            number = scan_number(file)
            if not number:
                continue
            if number[1] is not None:
                raise ValueError(f"Unexpected spread: {slug}/{file['filename']}")
            page = number[0]
            if slug == "067":
                if page == 1:  # A Génération 4 cover is mixed into this album.
                    selected.add(file["url"])
                    continue
                page = 1 if page == 0 else page + 1
            elif slug == "079":
                # PAGE000 is the cover; PAGE002 was skipped in filenames, not scans.
                page = 1 if page == 0 else page + 1 if page == 1 else page
            elif page == 0:
                continue
            put(page, file)
        return positions, selected

    for file in album:
        number = scan_number(file)
        if not number:
            continue  # Diskette artwork and other ancillary images.
        first, second = number
        if slug == "006":
            if first == 0:
                put(1, file)
                continue
            if (first, second) != (1, 1):
                first += 2
                if second is not None:
                    second += 2
        if (slug, first, second) in PAIR_CORRECTIONS:
            first, second = PAIR_CORRECTIONS[(slug, first, second)]
        if slug == "121" and (first, second) == (83, None):
            first = 84  # The last single scan is the back cover.
        if slug == "064" and (first, second) == (48, 53):
            continue  # Both pages are also present in correctly labeled spreads.
        if slug == "041" and (first, second) == (150, 151):
            continue  # These pages are also available as separate, sharper scans.
        if slug == "066" and first in positions:
            selected.add(file["url"])  # The entire album is duplicated with a different case.
            continue
        if first == 0 or (slug in {"011", "022"} and file["filename"].lower().endswith("001c.jpg")):
            continue
        if second is None:
            put(first, file)
        else:
            put(first, file, 1)
            put(second, file, 2)
    return positions, selected


def build_issue(record, album):
    match = re.fullmatch(r"Numéro\s+(HS\s*\d+|\d+)\s+-\s+(.+)", record["title"])
    if not match:
        raise ValueError(f"Unknown title: {record['title']}")
    number, date = match.groups()
    special = number.startswith("HS")
    slug = f"HS-{int(re.search(r'[0-9]+', number)[0]):02d}" if special else number.zfill(3)
    label = f"HS {int(re.search(r'[0-9]+', number)[0]):02d}" if special else f"N° {slug}"
    if slug == "036":
        date = "Décembre 1989/Janvier 1990"
    elif slug == "047":
        date = "Décembre 1990/Janvier 1991"
    year = re.search(r"(19\d{2})", date)
    if not year:
        raise ValueError(f"Missing year: {record['title']}")
    layout = record.get("sourceScanLayout", "labeled-spreads")
    if layout not in {"numbered-spreads", "single-pages", "labeled-spreads"}:
        raise ValueError(f"Unknown source scan layout: {slug}/{layout}")
    positions, selected = issue_positions(slug, album, layout)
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
    return issue


def main():
    inventory = read_json(MAGAZINE / "inventory.json")
    with gzip.open(MAGAZINE / "albums.json.gz", "rt", encoding="utf-8") as source:
        albums = json.load(source)
    issues = [build_issue(record, albums[record["id"]]) for record in inventory]
    if len(issues) != 128 or len({issue["slug"] for issue in issues}) != len(issues):
        raise ValueError("Issue count or slugs do not match the source listing")
    collection = {
        "slug": "st-magazine", "name": "ST Magazine", "period": "1985–1998",
        "cover": issues[0]["cover"], "heading": HEADING, "intro": INTRO,
        "presentation": PRESENTATION, "issues": issues,
    }
    path = ROOT / "data.js"
    catalogue = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip(" ;\n"))
    catalogue = [item for item in catalogue if item["slug"] != "st-magazine"]
    catalogue.append(collection)
    path.write_text("window.MAGAZINE_DATA=" + json.dumps(catalogue, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")

    collections = read_json(SOURCE / "collections.json")
    collections = [item for item in collections if item["slug"] != "st-magazine"]
    collections.append({
        "slug": "st-magazine", "name": "ST Magazine", "mag_id": 6,
        "pages": 8, "issues": len(issues),
        "listed_gib": round(sum(record["size_mb_listed"] or 0 for record in inventory) / 1024, 2),
    })
    write_json(SOURCE / "collections.json", collections)
    editorial = read_json(SOURCE / "editorial.json")
    editorial["st-magazine"] = {"title": HEADING, "intro": INTRO, "source": PRESENTATION}
    write_json(SOURCE / "editorial.json", editorial)
    missing = Counter(issue["slug"] for issue in issues for page in issue["pages"] if page is None)
    print(f"Built {len(issues)} issues, {sum(len(issue['pages']) for issue in issues)} page slots")
    print("Missing scans:", dict(missing))
    print("Extra scans:", {issue["slug"]: len(issue["extras"]) for issue in issues if issue.get("extras")})


if __name__ == "__main__":
    main()
