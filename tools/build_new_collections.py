"""Add three remote-image collections to the SPA catalogue.

Run after import_new_collections.py. Page slots preserve gaps and scanned spreads.
"""

import gzip
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
DETAILS = {
    "arcades-hebdo": {
        "name": "Arcades / Arcades Hebdo", "mag_id": 203, "pages": 1,
        "period": "1987–1988", "heading": "Des salles d'arcade à l'hebdo.",
        "intro": "Arcades suivait les jeux vidéo avec l'énergie des salles d'arcade : tests, nouveautés et reportages. Après dix numéros mensuels, la revue est devenue Arcades Hebdo en septembre 1988, pour retrouver chaque semaine les machines et les jeux qui faisaient rêver.",
    },
    "commodore-revue": {
        "name": "Commodore Revue", "mag_id": 58, "pages": 2,
        "period": "1988–1990", "heading": "La famille Commodore en pages.",
        "intro": "Du Commodore 64 à l'Amiga, Commodore Revue accompagnait les passionnés avec jeux, logiciels et conseils pratiques. Replongez dans ces années où chaque nouveau programme donnait une raison de rallumer son micro.",
    },
    "jeux-et-strategie": {
        "name": "Jeux & Stratégie", "mag_id": 185, "pages": 5,
        "period": "1980–1990", "heading": "Le plaisir de jouer, sous toutes ses formes.",
        "intro": "Jeux & Stratégie faisait dialoguer énigmes, jeux de société, jeux de rôle et micro-informatique. Ses jeux à découper, ses casse-tête et la rubrique J&S Micro rappellent une époque où l'on passait sans hésiter de l'échiquier à l'ordinateur.",
    },
}

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_title(title):
    match = re.fullmatch(r"Numéro\s+(HS\s*\d+|NF\s*\d+|\d+)\s+-\s*(.*)", title)
    if not match:
        raise ValueError(f"Unknown title: {title}")
    token, date = match.groups()
    if token.startswith("HS"):
        number = int(re.search(r"\d+", token)[0])
        return f"HS-{number:02d}", f"HS {number:02d}", date, "special"
    if token.startswith("NF"):
        number = int(re.search(r"\d+", token)[0])
        return f"NF-{number:02d}", f"NF {number:02d}", date, "special"
    return token.zfill(3), f"N° {token.zfill(3)}", date, "regular"


def single_positions(files, pattern, zero_shift=0):
    positions = {}
    for file in files:
        match = pattern.search(file["filename"])
        if match:
            slot = int(match[1]) + zero_shift
            if slot in positions:
                raise ValueError(f"Duplicate page {slot}: {file['filename']}")
            positions[slot] = (file, 0)
    return positions


def parse_arcades(files):
    positions = single_positions(files, re.compile(r"(?i)page\s+(\d+)(?:\D|$)"))
    if len(positions) != len(files):
        raise ValueError("Unrecognized Arcades scan")
    return positions, [], set()


def parse_commodore(files):
    main = {}
    supplement = {}
    for file in files:
        name = file["filename"]
        match = re.search(r"(?i)(?:page\s*|_p)(\d{1,3})(?:\D|$)", name)
        if match:
            target = supplement if "supplément" in name.lower() else main
            number = int(match[1])
            if number in target:
                raise ValueError(f"Duplicate Commodore scan: {name}")
            target[number] = file
        elif "cover" in name.lower():
            main[1] = file
        else:
            raise ValueError(f"Unknown Commodore scan: {name}")
    if not main:
        raise ValueError("No Commodore pages")
    positions = {number: (file, 0) for number, file in main.items()}
    if 1 in main and 2 not in main and len(main) < 30:
        # A separate cover was supplied but the inner cover was not.
        pass
    labels = {}
    if supplement:
        last = max(positions)
        first_insert = last
        count = max(supplement)
        for number in range(last, first_insert - 1, -1):
            if number in positions:
                positions[number + count] = positions.pop(number)
                labels[number + count] = str(number)
        for number, file in supplement.items():
            slot = first_insert + number - 1
            positions[slot] = (file, 0)
            labels[slot] = f"Supplément {number}"
    return positions, labels, set()


def parse_double_page_scans(files, issue_slug):
    """Expand numbered landscape scans into physical page positions.

    Scan 01 contains the back cover on the left and front cover on the right.
    Each later scan has an interior spread. Missing scan numbers leave two
    missing page positions.
    """
    scans = {}
    for file in files:
        match = re.search(r"(?i)Page[_ -]*(\d{1,3})([a-z]?)\.jpe?g$", file["filename"])
        if match and not match[2]:
            number = int(match[1])
            if number in scans:
                raise ValueError(f"Duplicate double-page scan {issue_slug}:{number}")
            scans[number] = file
    if 1 not in scans:
        raise ValueError(f"Missing double-page cover scan: {issue_slug}")
    last = max(scans) * 2
    cover = scans[1]
    positions = {1: (cover, 2), last: (cover, 1)}
    for number, file in scans.items():
        if number > 1:
            positions[number * 2 - 2] = (file, 1)
            positions[number * 2 - 1] = (file, 2)
    return positions, {}, {file["url"] for file in scans.values()}


def parse_jeux(files, issue_slug, cover_url):
    positions = {}
    selected = set()
    def put(slot, file, side=0):
        if slot in positions:
            raise ValueError(f"Duplicate J&S page {issue_slug}:{slot} ({file['filename']})")
        positions[slot] = (file, side)
        selected.add(file["url"])

    if issue_slug == "HS-02":
        by_name = {file["filename"].lower(): file for file in files}
        for file in files:
            if re.fullmatch(r"\d+\.jpe?g", file["filename"], re.I):
                put(int(file["filename"].split(".")[0]), file)
        for slot, name in [(2, "coverint.jpg"), (71, "backint.jpg"), (72, "back.jpg")]:
            put(slot, by_name[name])
        return positions, {}, selected

    if issue_slug == "001":
        for file in files:
            match = re.fullmatch(r"Jeux&strategie 1 \((\d+)\)\.jpe?g", file["filename"], re.I)
            if match:
                token = match[1]
                put(1 if token == "00" else 2 if token == "0" else int(token) + 2, file)
        return positions, {}, selected

    # Some early issues were scanned as entire spreads. The source labels each
    # spread with its left printed page: p002 means pages 2 and 3.
    spread_files = [file for file in files if re.search(r"(?i)\s-\s*p\d{3}v?\s*\(", file["filename"])]
    if spread_files:
        for file in spread_files:
            match = re.search(r"(?i)\s-\s*p(\d{3})(v?)\s*\(", file["filename"])
            number = int(match[1])
            if number == 0 and match[2]:
                put(2, file)
            elif number == 0:
                put(1, file)
            elif number == 1:
                put(3, file)
            elif number % 2 == 0:
                put(number + 2, file, 1)
                put(number + 3, file, 2)
            else:
                raise ValueError(f"Odd spread label: {file['filename']}")
        return positions, {}, selected

    # Other albums use physical scan order, normally starting at 001. When a
    # 000 cover is present, move the following labels by one slot.
    numbered = []
    for file in files:
        name = file["filename"]
        match = re.search(r"(?i)Page[ _-]*(\d{1,3})(?:\D|$)", name)
        if not match:
            match = re.search(r"(?i)\bJS\s*\d{1,2}\s+(\d{2,3})\.jpe?g$", name)
        if not match:
            match = re.search(r"(?i)\bJZ\s*\d{1,2}\s+(\d{2,3})\.jpe?g$", name)
        if match:
            numbered.append((int(match[1]), file))
    covers = {m[1]: file for number, file in numbered
              if number == 0 and (m := re.search(r"(?i)couv([1-4])", file["filename"]))}
    if covers:
        put(1, covers["1"])
        put(2, covers["2"])
        for number, file in numbered:
            if file["url"] in selected:
                continue
            cover = re.search(r"(?i)couv([1-4])", file["filename"])
            if cover:
                continue
            if number + 2 not in positions:
                put(number + 2, file)
        last = max(positions)
        for cover_number in ("3", "4"):
            match = next((file for number, file in numbered if re.search(r"(?i)couv" + cover_number, file["filename"])), None)
            if match:
                put(last + int(cover_number) - 2, match)
    elif issue_slug == "003":
        # The 000 image is a detachable game sheet; the full cover is absent.
        put(1, {"url": cover_url.replace("images_petitescouvertures", "images_grandescouvertures"),
                "filename": "Couverture"})
        for number, file in numbered:
            if number:
                put(number + 1, file)
    else:
        offset = 1 if any(number == 0 for number, _ in numbered) else 0
        for number, file in numbered:
            if number + offset not in positions:
                put(number + offset, file)
    if not positions:
        raise ValueError(f"No numbered pages in J&S {issue_slug}")
    return positions, {}, selected


def build_issue(record, album, collection_slug):
    slug, label, date, kind = parse_title(record["title"])
    scan_layout = record.get("scanLayout")
    if scan_layout not in (None, "double-page"):
        raise ValueError(f"Unknown scan layout for {collection_slug}/{slug}: {scan_layout}")
    year = re.search(r"(19\d{2})", date)
    if not year:
        if collection_slug == "commodore-revue" and slug == "020":
            date, year_value = "Février 1990", 1990
        else:
            raise ValueError(f"No year: {record['title']}")
    else:
        year_value = int(year[1])
    if scan_layout == "double-page":
        positions, labels, selected = parse_double_page_scans(album, slug)
    elif collection_slug == "arcades-hebdo":
        positions, labels, selected = parse_arcades(album)
    elif collection_slug == "commodore-revue":
        positions, labels, selected = parse_commodore(album)
    else:
        positions, labels, selected = parse_jeux(album, slug, record["cover_url"])
    last = max(positions)
    if last % 2:
        last += 1
    base = album[0]["url"].rsplit("/", 1)[0] + "/"
    files, file_index, pages = [], {}, []
    for slot in range(1, last + 1):
        entry = positions.get(slot)
        if not entry:
            pages.append(None)
            continue
        file, side = entry
        url = file["url"]
        if url not in file_index:
            file_index[url] = len(files)
            files.append(url[len(base):] if url.startswith(base) else url)
        if scan_layout == "double-page":
            expected_side = 2 if slot == 1 or (slot < last and slot % 2) else 1
            if side != expected_side:
                raise ValueError(f"Wrong double-page side: {collection_slug}/{slug}/{slot}")
            pages.append(file_index[url])
        else:
            pages.append(file_index[url] * 3 + side)
        selected.add(url)
    extras = [{"name": file["filename"], "src": file["url"]}
              for file in album if file["url"] not in selected]
    issue = {
        "slug": slug, "label": label, "date": date, "year": year_value,
        "kind": kind, "cover": record["cover_url"], "source": record["source_page"],
        "base": base, "files": files, "pages": pages,
    }
    if labels:
        issue["pageLabels"] = {str(slot): name for slot, name in labels.items()}
    if extras:
        issue["extras"] = extras
    if scan_layout:
        issue["scanLayout"] = scan_layout
    return issue


def main():
    path = ROOT / "data.js"
    catalogue = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip(" ;\n"))
    collections = read_json(SOURCE / "collections.json")
    editorial = read_json(SOURCE / "editorial.json")
    for slug, detail in DETAILS.items():
        target = SOURCE / slug
        inventory = read_json(target / "inventory.json")
        with gzip.open(target / "albums.json.gz", "rt", encoding="utf-8") as source:
            albums = json.load(source)
        issues = [build_issue(record, albums[record["id"]], slug) for record in inventory]
        scan_notes = read_json(target / "scan-notes.json")
        for issue in issues:
            if issue["slug"] in scan_notes:
                issue["notes"] = [{"name": "Archive partielle", "text": scan_notes[issue["slug"]]}]
        if len(issues) != len({issue["slug"] for issue in issues}):
            raise ValueError(f"Duplicate slugs in {slug}")
        presentation = f"https://www.abandonware-magazines.org/affiche_mag.php?mag={detail['mag_id']}&page=presentation"
        collection = {
            "slug": slug, "name": detail["name"], "period": detail["period"],
            "cover": issues[0]["cover"], "heading": detail["heading"],
            "intro": detail["intro"], "presentation": presentation, "issues": issues,
        }
        catalogue = [item for item in catalogue if item["slug"] != slug]
        collections = [item for item in collections if item["slug"] != slug]
        before = {"arcades-hebdo": "atari-1st", "commodore-revue": "gen-4", "jeux-et-strategie": "joystick"}[slug]
        catalogue.insert(next(i for i, item in enumerate(catalogue) if item["slug"] == before), collection)
        collections.insert(next(i for i, item in enumerate(collections) if item["slug"] == before), {
            "slug": slug, "name": detail["name"], "mag_id": detail["mag_id"],
            "pages": detail["pages"], "issues": len(issues),
            "listed_gib": round(sum(record["size_mb_listed"] or 0 for record in inventory) / 1024, 2),
        })
        editorial[slug] = {"title": detail["heading"], "intro": detail["intro"], "source": presentation}
        print(f"{detail['name']}: {len(issues)} issues, {sum(len(issue['pages']) for issue in issues)} page slots, "
              f"{sum(page is None for issue in issues for page in issue['pages'])} missing, "
              f"{sum(len(issue.get('extras', [])) for issue in issues)} extras", flush=True)
    path.write_text("window.MAGAZINE_DATA=" + json.dumps(catalogue, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    write_json(SOURCE / "collections.json", collections)
    write_json(SOURCE / "editorial.json", editorial)


if __name__ == "__main__":
    main()
