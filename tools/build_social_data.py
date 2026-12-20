"""Build the small server-side Open Graph index from the SPA catalogue."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "netlify" / "social-data.js"


def build_payload():
    catalogue = json.loads((ROOT / "data.js").read_text(encoding="utf-8").split("=", 1)[1].strip(" ;\n"))
    return {
        collection["slug"]: {
            "name": collection["name"],
            "intro": collection["intro"],
            "image": collection["cover"].replace("/images_petitescouvertures/", "/images_grandescouvertures/"),
            "issues": {
                issue["slug"]: [
                    issue["label"], issue["date"],
                    issue["cover"].replace("/images_petitescouvertures/", "/images_grandescouvertures/"),
                ]
                for issue in collection["issues"]
            },
        }
        for collection in catalogue
    }


def main():
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_text("export default " + json.dumps(build_payload(), ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"Wrote {DEST} with {len(build_payload())} collections")


if __name__ == "__main__":
    main()
