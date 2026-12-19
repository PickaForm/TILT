"""Build the Hebdogiciel collection from source/hebdogiciel metadata.

Run after import_hebdogiciel.py. The site keeps only remote image URLs.
"""

import gzip
import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
MAGAZINE = SOURCE / "hebdogiciel"
PRESENTATION = "https://www.abandonware-magazines.org/affiche_mag.php?mag=7&page=presentation"
HEADING = "L'hebdo qui faisait taper les nuits."
INTRO = (
    "De 1983 à 1987, Hebdogiciel apportait chaque semaine des programmes à recopier, "
    "des tests sans détour et les dessins mordants de Carali. Entre jeux, listings et "
    "découvertes sur tous les micros, ces pages réveillent le plaisir de faire marcher "
    "soi-même sa machine."
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def scan_label(filename):
    stem = re.sub(r"\.jpe?g$", "", filename, flags=re.I).strip()
    if stem.upper().startswith("CIMG"):
        return None
    pair = re.search(
        r"\bPages?\s*(\d{1,3})\s*(?:&|et|-)\s*(?:Pages?\s*)?(\d{1,3})$",
        stem, re.I,
    ) or re.fullmatch(r"(\d{1,3})\s*(?:&|et|-)\s*(\d{1,3})", stem, re.I)
    if pair:
        left, right = map(int, pair.groups())
        if right != left + 1 or left % 2:
            raise ValueError(f"Unexpected spread: {filename}")
        return left, right
    insert = re.search(r"(\d{1,3})([a-d])$", stem, re.I)
    if insert:
        return f"{int(insert[1])}{insert[2].lower()}"
    number = re.search(r"\((\d{1,3})\)\s*bis$", stem, re.I)
    if not number:
        number = re.search(r"\((\d{1,3})\)$", stem)
    if not number:
        number = re.search(r"(\d{1,3})$", stem)
    if number:
        return int(number[1])
    raise ValueError(f"Unrecognized scan filename: {filename}")


def build_issue(record, album):
    title = re.fullmatch(r"Num\S+\s+((?:\d{3}(?:-\d{3})*)|HS\s*\d+)\s+-\s+(.+)", record["title"])
    if not title:
        raise ValueError(f"Unrecognized issue title: {record['title']}")
    number, date = title.groups()
    year = re.search(r"\b(19\d{2})$", date)
    if not year:
        raise ValueError(f"Missing year: {record['title']}")
    special = number.startswith("HS")
    if special:
        special_number = int(re.search(r"\d+", number)[0])
        slug = f"HS-{special_number:02d}"
        label = f"HS {special_number}"
    else:
        parts = number.split("-")
        slug = parts[0] if len(parts) == 1 else f"{parts[0]}-{parts[-1]}"
        label = f"N° {parts[0]}" if len(parts) == 1 else f"N° {parts[0]}–{parts[-1]}"

    labeled = [(scan_label(file["filename"]), file) for file in album]
    singles = {}
    inserts = {}
    spreads = []
    for label_value, file in labeled:
        if isinstance(label_value, int):
            # A few albums contain alternate scans. Prefer a clean filename over
            # the otherwise identical version with a space before .jpg.
            prior = singles.get(label_value)
            if not prior or (re.search(r"\s+\.jpe?g$", prior["filename"], re.I)
                             and not re.search(r"\s+\.jpe?g$", file["filename"], re.I)):
                singles[label_value] = file
        elif isinstance(label_value, str):
            inserts[label_value] = file
        elif isinstance(label_value, tuple):
            spreads.append((label_value, file))

    positions = {number: (file, 0) for number, file in singles.items()}
    for (left, right), file in spreads:
        positions.setdefault(left, (file, 1))
        positions.setdefault(right, (file, 2))
    highest = max(number for number in positions if isinstance(number, int))
    last = highest + (highest % 2)
    sequence = []
    for number in range(1, last + 1):
        sequence.append(number)
        sequence.extend(sorted(label for label in inserts if label[:-1] == str(number)))
    if len(sequence) % 2:
        raise ValueError(f"Odd number of page slots: {record['title']}")

    selected = {file["url"] for file, _ in positions.values()} | {file["url"] for file in inserts.values()}
    extras = [{"name": f"Scan alternatif · {file['filename']}", "src": file["url"]}
              for file in album if file["url"] not in selected]
    base = album[0]["url"].rsplit("/", 1)[0] + "/"
    files = []
    file_index = {}
    pages = []
    page_labels = {}
    for slot, label_value in enumerate(sequence, 1):
        entry = inserts.get(label_value) if isinstance(label_value, str) else positions.get(label_value)
        if entry is None:
            pages.append(None)
        else:
            file, side = (entry, 0) if isinstance(label_value, str) else entry
            url = file["url"]
            if url not in file_index:
                file_index[url] = len(files)
                files.append(url[len(base):] if url.startswith(base) else url)
            pages.append(file_index[url] * 3 + side)
        if str(label_value) != str(slot):
            page_labels[str(slot)] = str(label_value)

    issue = {
        "slug": slug,
        "label": label,
        "date": date,
        "year": int(year[1]),
        "kind": "special" if special else "regular",
        "cover": record["cover_url"],
        "source": record["source_page"],
        "base": base,
        "files": files,
        "pages": pages,
    }
    if page_labels:
        issue["pageLabels"] = page_labels
    if extras:
        issue["extras"] = extras
    return issue


def main():
    inventory = read_json(MAGAZINE / "inventory.json")
    with gzip.open(MAGAZINE / "albums.json.gz", "rt", encoding="utf-8") as source:
        albums = json.load(source)
    issues = [build_issue(record, albums[record["id"]]) for record in inventory]
    if len(issues) != 161 or len({issue["slug"] for issue in issues}) != len(issues):
        raise ValueError("Issue count or slugs do not match the source listing")
    collection = {
        "slug": "hebdogiciel",
        "name": "Hebdogiciel",
        "period": "1983–1987",
        "cover": issues[0]["cover"],
        "heading": HEADING,
        "intro": INTRO,
        "presentation": PRESENTATION,
        "issues": issues,
    }

    path = ROOT / "data.js"
    catalogue = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip(" ;\n"))
    catalogue = [item for item in catalogue if item["slug"] != "hebdogiciel"]
    index = next(i for i, item in enumerate(catalogue) if item["slug"] == "joystick")
    catalogue.insert(index, collection)
    path.write_text("window.MAGAZINE_DATA=" + json.dumps(catalogue, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")

    collections = read_json(SOURCE / "collections.json")
    collections = [item for item in collections if item["slug"] != "hebdogiciel"]
    collections.insert(next(i for i, item in enumerate(collections) if item["slug"] == "joystick"), {
        "slug": "hebdogiciel",
        "name": "Hebdogiciel",
        "mag_id": 7,
        "pages": 9,
        "issues": len(issues),
        "listed_gib": round(sum(record["size_mb_listed"] or 0 for record in inventory) / 1024, 2),
    })
    write_json(SOURCE / "collections.json", collections)

    editorial = read_json(SOURCE / "editorial.json")
    editorial["hebdogiciel"] = {"title": HEADING, "intro": INTRO, "source": PRESENTATION}
    write_json(SOURCE / "editorial.json", editorial)

    missing = Counter(issue["slug"] for issue in issues for page in issue["pages"] if page is None)
    print(f"Built {len(issues)} issues, {sum(map(lambda issue: len(issue['pages']), issues))} page slots")
    print("Missing scans:", dict(missing))
    print("Extra scans:", {issue["slug"]: len(issue["extras"]) for issue in issues if issue.get("extras")})


if __name__ == "__main__":
    main()
