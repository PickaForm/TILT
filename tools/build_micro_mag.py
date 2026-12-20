"""Add Micro Mag to the SPA using remote scans and physical page slots."""

import gzip
import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
MAGAZINE = SOURCE / "micro-mag"
PRESENTATION = "https://www.abandonware-magazines.org/affiche_mag.php?mag=11&page=presentation"
HEADING = "Quatre micros, mille idées à essayer."
INTRO = (
    "Né de la rencontre des univers Amstrad, Atari, Amiga et PC, Micro Mag mêlait "
    "jeux, essais de logiciels et programmes à saisir. Retrouvez ces pages de "
    "1989–1990 où l'on passait d'une machine à l'autre avec la même curiosité."
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def scan_label(slug, filename):
    if slug == "001":
        match = re.search(r"Page\s*(\d{3})(e[1-4])?\s*\(", filename, re.I)
    elif slug in {"003", "005", "006"}:
        match = re.search(r"-p(\d{3})\.jpe?g$", filename, re.I)
    elif slug in {"004", "010", "012", "014"}:
        match = re.search(r"Micromag\d+-(\d{2})\.jpe?g$", filename, re.I)
    elif slug == "007":
        match = re.search(r"page\s*(\d{4})\.jpe?g$", filename, re.I)
    elif slug in {"008", "009"}:
        match = re.search(r"Image\s*(\d{4})\.jpe?g$", filename, re.I)
    elif slug in {"011", "013"}:
        match = re.search(r"Page\s*(\d{2})\s*\(", filename, re.I)
    elif slug == "HS-01":
        match = re.fullmatch(r"Image\s*\((\d{2})\)\.jpe?g", filename, re.I)
    elif slug == "HS-02":
        match = re.fullmatch(r"page\s*(\d{2})\.jpe?g", filename, re.I)
    elif slug == "HS-13":
        match = re.search(r"Page(\d{2})-Juin\s*1990\.jpe?g$", filename, re.I)
    else:
        raise ValueError(f"Unknown issue slug: {slug}")
    if not match:
        raise ValueError(f"Unrecognized scan filename: {slug}/{filename}")
    number = int(match[1]) + (slug == "HS-13")
    if slug == "001" and match[2]:
        return f"2{match[2]}"
    return number


def build_issue(record, album):
    match = re.fullmatch(r"Numéro\s+(HS\s*\d+|\d+)\s+-\s*(.*)", record["title"])
    if not match:
        raise ValueError(f"Unknown title: {record['title']}")
    token, date = match.groups()
    special = token.startswith("HS")
    slug = f"HS-{int(re.search(r'[0-9]+', token)[0]):02d}" if special else token.zfill(3)
    label = f"HS {slug[-2:]}" if special else f"N° {slug}"
    if record.get("sourceScanLayout") != "single-pages":
        raise ValueError(f"Unknown source layout: {slug}")
    # The source provides no publication date for HS 01, including on its cover.
    if not date:
        date = "Date non précisée"
        year = None
    else:
        match = re.search(r"(19\d{2})", date)
        if not match:
            raise ValueError(f"Missing year: {record['title']}")
        year = int(match[1])

    labeled = {}
    for file in album:
        page = scan_label(slug, file["filename"])
        if page in labeled:
            raise ValueError(f"Duplicate scan: {slug}/{page}")
        labeled[page] = file
    if slug == "001":
        sequence = [1, 2, "2e1", "2e2", "2e3", "2e4"] + list(range(3, 133))
    else:
        sequence = list(range(1, max(page for page in labeled if isinstance(page, int)) + 1))
    if slug == "008":
        # Image 0155 is visibly the back cover; the penultimate page is absent.
        sequence[-1] = None
        sequence.append(155)
    if len(sequence) % 2:
        sequence.append(None)
    base = album[0]["url"].rsplit("/", 1)[0] + "/"
    files, file_index, pages, page_labels = [], {}, [], {}
    for slot, page in enumerate(sequence, 1):
        file = labeled.get(page) if page is not None else None
        if file is None:
            pages.append(None)
        else:
            url = file["url"]
            if url not in file_index:
                file_index[url] = len(files)
                files.append(url[len(base):] if url.startswith(base) else url)
            pages.append(file_index[url] * 3)
        if page is not None and str(page) != str(slot) and not (slug == "008" and slot == 156):
            page_labels[str(slot)] = str(page)
    if len(files) != len(album):
        raise ValueError(f"Unmapped scans in {slug}: {len(album) - len(files)}")
    issue = {
        "slug": slug, "label": label, "date": date, "year": year,
        "kind": "special" if special else "regular",
        "cover": record["cover_url"], "source": record["source_page"],
        "base": base, "files": files, "pages": pages,
    }
    if page_labels:
        issue["pageLabels"] = page_labels
    return issue


def main():
    inventory = read_json(MAGAZINE / "inventory.json")
    with gzip.open(MAGAZINE / "albums.json.gz", "rt", encoding="utf-8") as source:
        albums = json.load(source)
    issues = [build_issue(record, albums[record["id"]]) for record in inventory]
    if len(issues) != 16 or len({issue["slug"] for issue in issues}) != len(issues):
        raise ValueError("Issue count or slugs do not match the source listing")
    collection = {
        "slug": "micro-mag", "name": "Micro Mag", "period": "1989–1990",
        "cover": issues[0]["cover"], "heading": HEADING, "intro": INTRO,
        "presentation": PRESENTATION, "issues": issues,
    }
    path = ROOT / "data.js"
    catalogue = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip(" ;\n"))
    catalogue = [item for item in catalogue if item["slug"] != "micro-mag"]
    catalogue.insert(next(i for i, item in enumerate(catalogue) if item["slug"] == "micronews"), collection)
    path.write_text("window.MAGAZINE_DATA=" + json.dumps(catalogue, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")

    collections = read_json(SOURCE / "collections.json")
    collections = [item for item in collections if item["slug"] != "micro-mag"]
    collections.insert(next(i for i, item in enumerate(collections) if item["slug"] == "micronews"), {
        "slug": "micro-mag", "name": "Micro Mag", "mag_id": 11,
        "pages": 2, "issues": len(issues),
        "listed_gib": round(sum(record["size_mb_listed"] or 0 for record in inventory) / 1024, 2),
    })
    write_json(SOURCE / "collections.json", collections)
    editorial = read_json(SOURCE / "editorial.json")
    editorial["micro-mag"] = {"title": HEADING, "intro": INTRO, "source": PRESENTATION}
    write_json(SOURCE / "editorial.json", editorial)
    missing = Counter(issue["slug"] for issue in issues for page in issue["pages"] if page is None)
    print(f"Built {len(issues)} issues, {sum(len(issue['pages']) for issue in issues)} page slots")
    print("Missing scans:", dict(missing))


if __name__ == "__main__":
    main()
