"""Bulk-fetch reference photos per prop family from Wikimedia Commons.

Usage:
    python tools/ref_fetch.py [--per-family 48] [--out <temp dir>] [family ...]

Writes <out>/refs/<family>/NN_<slug>.jpg + <out>/refs/<family>/meta.json
(source page, thumb URL, license, artist) and a contact sheet
<out>/refs/<family>_sheet.png (8 columns) for fast visual review.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

API = "https://commons.wikimedia.org/w/api.php"
UA = "ProjectChimeraAssetResearch/1.0 (local dev reference; contact: local)"

# family -> {"queries": [...], "cats": [...], "must": [keywords in title, any-of]}
FAMILIES = {
    "bed": {"queries": ["dormitory bed", "dorm room bed", "bunk bed", "single bed bedroom", "college dormitory room"], "cats": [], "must": []},
    "desk": {"queries": ["writing desk wooden", "student desk", "office desk wood", "desk workspace"], "cats": [], "must": []},
    "chair": {"queries": ["wooden chair", "school chair wooden", "chair furniture"], "cats": [], "must": []},
    "bookshelf": {"queries": ["bookcase books room", "bookshelf books", "library shelves books"], "cats": ["Category:Bookcases"], "must": ["bookcase", "bookshelf", "book", "shelv", "library"]},
    "locker": {"queries": ["school lockers row", "metal lockers changing room", "lockers hallway"], "cats": ["Category:School lockers", "Category:Lockers", "Category:Locker rooms"], "must": ["locker"]},
    "lamp": {"queries": ["desk lamp", "table lamp", "bedside lamp"], "cats": [], "must": []},
    "suitcase": {"queries": ["suitcase luggage", "vintage suitcase", "travel suitcase"], "cats": ["Category:Suitcases", "Category:Luggage"], "must": ["suitcase", "luggage", "case", "trunk", "bag"]},
    "trash_bin": {"queries": ["wastebasket office", "trash can", "waste bin"], "cats": ["Category:Waste bins", "Category:Waste containers"], "must": ["bin", "waste", "trash", "basket", "container", "dustbin"]},
    "evidence_board": {"queries": ["cork board notes", "bulletin board pins", "pinboard"], "cats": ["Category:Cork boards", "Category:Bulletin boards", "Category:Pinboards", "Category:Notice boards"], "must": ["board", "bulletin", "notice", "pin", "cork"]},
    "security_camera": {"queries": ["security camera wall", "CCTV camera", "surveillance camera"], "cats": ["Category:Surveillance cameras", "Category:CCTV cameras"], "must": ["camera", "cctv", "surveillance"]},
    "dorm_room": {"queries": ["college dorm room", "student dormitory room", "dormitory interior"], "cats": [], "must": []},
}


def _get(url: str, binary=False, tries=2):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=14) as r:
                data = r.read()
                return data if binary else data.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(0.5 * (i + 1))
    raise last


def _parse_imageinfo(pages):
    out = []
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        mime = ii.get("mime", "")
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        meta = ii.get("extmetadata") or {}
        out.append({
            "title": p.get("title", ""),
            "page": ii.get("descriptionurl", ""),
            "thumb": ii.get("thumburl", ""),
            "mime": mime,
            "license": (meta.get("LicenseShortName") or {}).get("value", ""),
            "artist": re.sub("<[^>]+>", "", (meta.get("Artist") or {}).get("value", ""))[:120],
        })
    return out


def search(query: str, limit: int = 30, offset: int = 0):
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrnamespace": "6", "gsrlimit": str(limit),
        "gsroffset": str(offset),
        "prop": "imageinfo", "iiprop": "url|mime|extmetadata|size",
        "iiurlwidth": "220",
    }
    url = API + "?" + urllib.parse.urlencode(params)
    try:
        j = json.loads(_get(url))
    except Exception as e:  # noqa: BLE001
        print("  query failed:", query, e)
        return []
    return _parse_imageinfo((j.get("query") or {}).get("pages") or {})


def category(cat: str, limit: int = 50):
    params = {
        "action": "query", "format": "json", "generator": "categorymembers",
        "gcmtitle": cat, "gcmtype": "file", "gcmlimit": str(limit),
        "prop": "imageinfo", "iiprop": "url|mime|extmetadata|size",
        "iiurlwidth": "220",
    }
    url = API + "?" + urllib.parse.urlencode(params)
    try:
        j = json.loads(_get(url))
    except Exception as e:  # noqa: BLE001
        print("  category failed:", cat, e)
        return []
    return _parse_imageinfo((j.get("query") or {}).get("pages") or {})


def slug(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")
    return s[:48]


def fetch_family(name: str, spec, out_dir: Path, per_family: int, tile=180, cols=8):
    fam_dir = out_dir / "refs" / name
    fam_dir.mkdir(parents=True, exist_ok=True)
    must = [m.lower() for m in spec.get("must", [])]

    def ok(it):
        if not it["thumb"]:
            return False
        if must and not any(k in it["title"].lower() for k in must):
            return False
        return True

    seen = {}
    items = []

    def add(batch):
        for it in batch:
            if len(items) >= per_family:
                return
            t = it["title"]
            if t in seen or not ok(it):
                continue
            seen[t] = True
            items.append(it)

    for cat in spec.get("cats", []):
        if len(items) >= per_family:
            break
        add(category(cat, limit=50))
    for q in spec.get("queries", []):
        if len(items) >= per_family:
            break
        add(search(q, limit=min(30, per_family)))
        if len(items) < per_family:
            add(search(q, limit=min(30, per_family), offset=30))

    metas = []
    tiles = []
    for idx, it in enumerate(items):
        fn = fam_dir / f"{idx:02d}_{slug(it['title'].replace('File:', ''))}.jpg"
        if not fn.exists():
            try:
                raw = _get(it["thumb"], binary=True)
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                im.save(fn, "JPEG", quality=82)
                time.sleep(0.04)
            except Exception as e:  # noqa: BLE001
                print("  thumb failed:", it["title"], e)
                continue
        it2 = dict(it)
        it2["file"] = str(fn)
        metas.append(it2)
        tiles.append((idx, fn))

    (fam_dir / "meta.json").write_text(json.dumps(metas, indent=1), encoding="utf-8")

    # contact sheet
    if tiles:
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tile, rows * (tile + 18)), (32, 32, 34))
        d = ImageDraw.Draw(sheet)
        for i, (idx, fn) in enumerate(tiles):
            try:
                im = Image.open(fn).convert("RGB")
            except Exception:
                continue
            im.thumbnail((tile - 6, tile - 6))
            x = (i % cols) * tile + (tile - im.width) // 2
            y = (i // cols) * (tile + 18) + 2
            sheet.paste(im, (x, y))
            d.text(((i % cols) * tile + 4, (i // cols) * (tile + 18) + tile - 2), f"#{idx}", fill=(255, 220, 150))
        sheet_path = out_dir / "refs" / f"{name}_sheet.png"
        sheet.save(sheet_path)
        print(f"{name}: {len(metas)} images -> {sheet_path}")
    else:
        print(f"{name}: no images")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("families", nargs="*")
    ap.add_argument("--per-family", type=int, default=48)
    ap.add_argument("--out", default=os.path.join(os.environ.get("TEMP", "/tmp"), "opencode"))
    a = ap.parse_args()
    out = Path(a.out)
    fams = a.families or list(FAMILIES.keys())
    for f in fams:
        if f not in FAMILIES:
            print("unknown family", f)
            continue
        print("fetching", f)
        fetch_family(f, FAMILIES[f], out, a.per_family)


if __name__ == "__main__":
    main()
