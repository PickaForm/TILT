"""Generate the magazine selector from the collection inventories."""

import json
import re
from pathlib import Path


root = Path(__file__).resolve().parents[1]
collections = [{"slug": "tilt", "name": "Tilt"}] + json.loads((root / "source" / "collections.json").read_text(encoding="utf-8"))
cards = []
for collection in collections:
    slug = collection["slug"]
    source = root / "tilt" / "source" if slug == "tilt" else root / "source" / slug
    issues = json.loads((source / "inventory.json").read_text(encoding="utf-8"))
    if slug == 'gen-4':
        issues = [issue for issue in issues if issue['listing_page'] != 11]
    elif slug == 'joystick':
        issues = [issue for issue in issues if issue['listing_page'] != 12]
    elif slug == 'amiga-news':
        issues = [issue for issue in issues if issue['listing_page'] != 8]
    years = [int(year) for issue in issues for year in re.findall(r"\b(?:19|20)\d{2}\b", issue["title"])]
    cards.append({
        "slug": slug,
        "name": collection["name"],
        "issues": len(issues),
        "period": f"{min(years)}–{max(years)}" if years else "",
        "cover": issues[0]["cover_url"] if issues else "",
        "url": f"{slug}/src/index.html",
    })
(root / "collections.js").write_text("window.MAGAZINES = " + json.dumps(cards, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print(f"Built homepage metadata for {len(cards)} magazines.")
