"""Add Micro Strad to the SPA using remote scans and physical page slots."""

import gzip
import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
MAGAZINE = SOURCE / "micro-strad"
PRESENTATION = "https://www.abandonware-magazines.org/affiche_mag.php?mag=16&page=presentation"
HEADING = "Le CPC prenait vie, ligne après ligne."
INTRO = (
    "De 1985 à 1986, Micro Strad explorait les Amstrad CPC 464, 664 et 6128 avec "
    "des programmes à recopier, des astuces et des idées pour pousser le BASIC plus loin. "
    "Retrouvez le plaisir de faire tourner soi-même ces petites trouvailles sur son micro."
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def scan_label(slug, filename):
    if slug == "001":
        match = re.search(r"_(\d{2})\.jpe?g$", filename, re.I)
    elif slug == "002":
        match = re.fullmatch(r"MS2-(\d{2})\.jpe?g", filename, re.I)
    elif slug in {"003", "005", "HS-04"}:
        match = re.fullmatch(r"page\s+(\d{2})\.jpe?g", filename, re.I)
    elif slug == "004":
        match = re.fullmatch(r"MicroStraD\s*-\s*(\d{3})(?:\s*et\s*(\d{3}))?\.jpe?g", filename, re.I)
        if not match:
            match = re.fullmatch(r"page\s+(\d{2})\.jpe?g", filename, re.I)
    elif slug == "006":
        match = re.fullmatch(r"microstrad(\d{4})\.jpe?g", filename, re.I)
    elif slug == "008":
        match = re.fullmatch(r"(\d{2})\.jpe?g", filename, re.I)
    elif slug in {"009", "010"}:
        match = re.fullmatch(r"Pag\s+(\d{2})\.jpe?g", filename, re.I)
    else:
        raise ValueError(f"Unknown issue slug: {slug}")
    if not match:
        if slug == "006" and filename.lower() == "microstrad6-microstrad0036.jpg":
            return None  # Alternate scan of page 36.
        raise ValueError(f"Unrecognized scan filename: {slug}/{filename}")
    first = int(match[1])
    second = int(match[2]) if slug == "004" and match.lastindex == 2 and match[2] else None
    return first, second


def build_issue(record, album):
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
    if record.get("sourceScanLayout") != ("mixed" if slug == "004" else "single-pages"):
        raise ValueError(f"Unexpected source scan layout: {slug}")
    positions = {}
    selected = set()

    def put(slot, file, side=0):
        if slot < 1 or slot in positions:
            raise ValueError(f"Duplicate or invalid page {slug}:{slot} in {file['filename']}")
        positions[slot] = (file, side)
        selected.add(file["url"])

    for file in album:
        numbers = scan_label(slug, file["filename"])
        if numbers is None:
            continue
        first, second = numbers
        if second is None:
            put(first, file)
        elif second == first + 1 or (slug == "004" and (first, second) == (54, 57)):
            put(first, file, 1)
            put(second, file, 2)
        else:
            raise ValueError(f"Unexpected spread: {slug}/{file['filename']}")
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
    if len(issues) != 10 or len({issue["slug"] for issue in issues}) != len(issues):
        raise ValueError("Issue count or slugs do not match the source listing")
    collection = {
        "slug": "micro-strad", "name": "Micro Strad", "period": "1985–1986",
        "cover": issues[0]["cover"], "heading": HEADING, "intro": INTRO,
        "presentation": PRESENTATION, "issues": issues,
    }
    path = ROOT / "data.js"
    catalogue = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip(" ;\n"))
    catalogue = [item for item in catalogue if item["slug"] != "micro-strad"]
    catalogue.insert(next(i for i, item in enumerate(catalogue) if item["slug"] == "micronews"), collection)
    path.write_text("window.MAGAZINE_DATA=" + json.dumps(catalogue, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")

    collections = read_json(SOURCE / "collections.json")
    collections = [item for item in collections if item["slug"] != "micro-strad"]
    collections.insert(next(i for i, item in enumerate(collections) if item["slug"] == "micronews"), {
        "slug": "micro-strad", "name": "Micro Strad", "mag_id": 16,
        "pages": 2, "issues": len(issues),
        "listed_gib": round(sum(record["size_mb_listed"] or 0 for record in inventory) / 1024, 2),
    })
    write_json(SOURCE / "collections.json", collections)
    editorial = read_json(SOURCE / "editorial.json")
    editorial["micro-strad"] = {"title": HEADING, "intro": INTRO, "source": PRESENTATION}
    write_json(SOURCE / "editorial.json", editorial)
    missing = Counter(issue["slug"] for issue in issues for page in issue["pages"] if page is None)
    print(f"Built {len(issues)} issues, {sum(len(issue['pages']) for issue in issues)} page slots")
    print("Missing scans:", dict(missing))
    print("Extra scans:", {issue["slug"]: len(issue["extras"]) for issue in issues if issue.get("extras")})


if __name__ == "__main__":
    main()
