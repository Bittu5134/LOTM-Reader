import json
import os
import re
import struct
from pathlib import Path

IMAGES_ROOT = Path("images")
CHAPTERS_DIR = Path("chapters/lotm/webnovel")
GALLERY_OUTPUT_PATH = Path("website/src/lib/gallery.json")
IMG_PUBLIC_PREFIX = "/assets/images"

# Decorative book divider banners that should not appear as gallery items
EXCLUDED_IMAGES = {
    "lotm/book/0004.webp",  # End of Volume 1
    "lotm/book/0005.webp",  # Pathways Guide header
    "lotm/book/0009.webp",  # Image Gallery header
    "lotm/book/0020.webp",  # End of Volume 2
    "lotm/book/0031.webp",  # End of Volume 3
    "lotm/book/0044.webp",  # End of Volume 4
    "lotm/book/0054.webp",  # End of Volume 5
    "lotm/book/0065.webp",  # End of Volume 6
    "lotm/book/0073.webp",  # End of Volume 7
    "lotm/book/0079.webp",  # End of Volume 8
    "lotm/book/0088.webp",  # End of Bonus Chapters
}

# Known captions for curated illustrations that lack markdown alt text
CAPTION_OVERRIDES = {
    "lotm/book/0042.webp": "Records of Groselle's Travels",
}

VOLUME_DEFS = [
    {"id": "vol1", "number": 1, "roman": "I", "label": "Volume 1", "title": "Clown", "categories": {"Volume 1"}},
    {"id": "vol2", "number": 2, "roman": "II", "label": "Volume 2", "title": "Faceless", "categories": {"Volume 2"}},
    {"id": "vol3", "number": 3, "roman": "III", "label": "Volume 3", "title": "Traveler", "categories": {"Volume 3"}},
    {"id": "vol4", "number": 4, "roman": "IV", "label": "Volume 4", "title": "Undying", "categories": {"Volume 4"}},
    {"id": "vol5", "number": 5, "roman": "V", "label": "Volume 5", "title": "Red Priest", "categories": {"Volume 5"}},
    {"id": "vol6", "number": 6, "roman": "VI", "label": "Volume 6", "title": "Lightseeker", "categories": {"Volume 6"}},
    {"id": "vol7", "number": 7, "roman": "VII", "label": "Volume 7", "title": "The Hanged Man", "categories": {"Volume 7"}},
    {"id": "vol8", "number": 8, "roman": "VIII", "label": "Volume 8", "title": "Fool", "categories": {"Volume 8"}},
    {
        "id": "bonus",
        "number": 9,
        "roman": "Extra",
        "label": "Side Stories & Bonus",
        "title": "Side Stories & Bonus",
        "categories": {"Side Story", "One Shot", "Audio Drama", "Bonus Chapter"},
    },
]

CATEGORY_TO_VOL = {
    cat: vdef["id"]
    for vdef in VOLUME_DEFS
    for cat in vdef["categories"]
}


def get_webp_dimensions(file_path: Path) -> tuple[int, int]:
    """Read width and height from a WebP file header without external dependencies."""
    try:
        with open(file_path, "rb") as f:
            header = f.read(30)
        if len(header) < 30 or header[:4] != b"RIFF" or header[8:12] != b"WEBP":
            return (0, 0)
        chunk = header[12:16]
        if chunk == b"VP8X":
            w = 1 + int.from_bytes(header[24:27], "little")
            h = 1 + int.from_bytes(header[27:30], "little")
            return (w, h)
        if chunk == b"VP8 ":
            # Lossy VP8 bitstream frame header starts at byte 20
            if header[23:26] == b"\x9d\x01\x2a":
                w, h = struct.unpack("<HH", header[26:30])
                return (w & 0x3FFF, h & 0x3FFF)
        if chunk == b"VP8L":
            # Lossless VP8L starts with signature byte 0x2f at offset 20
            if header[20] == 0x2F:
                bits = struct.unpack("<I", header[21:25])[0]
                w = (bits & 0x3FFF) + 1
                h = ((bits >> 14) & 0x3FFF) + 1
                return (w, h)
    except OSError:
        pass
    return (0, 0)


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Parse simple YAML frontmatter from a chapter markdown file."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    fm_block, content = parts[1], parts[2]
    meta = {}
    for line in fm_block.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip().strip("'\"")
        if val.isdigit():
            meta[key] = int(val)
        else:
            meta[key] = val
    return meta, content


def clean_caption(raw: str) -> str:
    """Remove markdown emphasis markers from alt text."""
    text = raw.strip()
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_image_rel(raw_src: str) -> str:
    """Normalize a chapter markdown image path to a relative path under images/."""
    norm = raw_src.replace("\\", "/")
    norm = re.sub(r"/+", "/", norm)
    if "/images/" in norm:
        rel = norm.split("/images/", 1)[-1]
    elif norm.startswith("images/"):
        rel = norm[len("images/"):]
    else:
        rel = Path(norm).name
    return Path(rel).with_suffix(".webp").as_posix()


def build_gallery(
    chapters_dir: Path = CHAPTERS_DIR,
    images_root: Path = IMAGES_ROOT,
    output_path: Path = GALLERY_OUTPUT_PATH,
) -> dict:
    volumes_map = {
        vdef["id"]: {
            "id": vdef["id"],
            "number": vdef["number"],
            "roman": vdef["roman"],
            "label": vdef["label"],
            "title": vdef["title"],
            "cover": "",
            "chapterRange": [None, None],
            "items": [],
        }
        for vdef in VOLUME_DEFS
    }

    seen_global = set()
    md_files = sorted(
        p for p in chapters_dir.glob("*.md") if p.name != "0000.md"
    )

    for md_path in md_files:
        text = md_path.read_text(encoding="utf-8")
        meta, content = parse_frontmatter(text)
        cat = meta.get("category")
        slug = meta.get("slug")
        ch_title = str(meta.get("title", "")).strip()

        if cat not in CATEGORY_TO_VOL or slug is None:
            continue

        vol_id = CATEGORY_TO_VOL[cat]
        vol = volumes_map[vol_id]

        # Track chapter range per volume
        slug_int = int(slug) if str(slug).isdigit() else 0
        if slug_int > 0:
            lo, hi = vol["chapterRange"]
            vol["chapterRange"] = [
                slug_int if lo is None else min(lo, slug_int),
                slug_int if hi is None else max(hi, slug_int),
            ]

        cur_h2 = ""
        cur_h3 = ""
        chapter_scene_entries = []

        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("## "):
                cur_h2 = stripped[3:].split("{")[0].strip().lower()
                cur_h3 = ""
            elif stripped.startswith("### "):
                cur_h3 = stripped[4:].split("{")[0].strip().lower()

            for match in re.finditer(r"!\[([^\]]*)\]\(([^)]+)\)", line):
                raw_alt, raw_src = match.group(1), match.group(2)
                rel = normalize_image_rel(raw_src)

                if rel in EXCLUDED_IMAGES:
                    continue

                # Volume cover images
                if raw_alt.strip().lower() == "cover image":
                    if not vol["cover"]:
                        vol["cover"] = f"{IMG_PUBLIC_PREFIX}/{rel}"
                    continue

                # Deduplicate repeated assets across volumes (e.g. World Map)
                if rel in seen_global:
                    continue

                # Determine gallery category
                if "pathways" in cur_h2:
                    item_category = "pathways"
                elif cur_h3 == "characters" or "/characters/" in f"/{rel}":
                    item_category = "characters"
                elif cur_h3 == "locations" or "/backgrounds/" in f"/{rel}":
                    item_category = "locations"
                elif cur_h3 == "artworks" or cur_h2 == "artworks" or "/miscellaneous/" in f"/{rel.lower()}":
                    item_category = "artworks"
                elif "/vol_" in f"/{rel}":
                    item_category = "scenes"
                else:
                    # Any remaining book/ art inside Image Gallery
                    if "gallery" in cur_h2:
                        item_category = "artworks"
                    else:
                        continue

                local_img = images_root / rel
                if not local_img.exists():
                    continue

                seen_global.add(rel)
                w, h = get_webp_dimensions(local_img)
                cleaned_alt = clean_caption(raw_alt)

                if rel in CAPTION_OVERRIDES:
                    caption = CAPTION_OVERRIDES[rel]
                elif cleaned_alt:
                    caption = cleaned_alt
                elif item_category == "scenes":
                    caption = f"Chapter {slug_int}: {ch_title}" if ch_title else f"Chapter {slug_int}"
                elif item_category == "pathways":
                    caption = f"{vol['label']} · Pathway Card"
                else:
                    caption = f"{vol['label']} · Artwork"

                is_spoiler = (
                    "spoiler_characters" in rel
                    or item_category == "pathways"
                )

                entry = {
                    "id": f"{vol_id}-{len(vol['items']) + 1:03d}",
                    "src": f"{IMG_PUBLIC_PREFIX}/{rel}",
                    "caption": caption,
                    "category": item_category,
                    "chapterSlug": slug_int,
                    "chapterTitle": ch_title,
                    "width": w,
                    "height": h,
                    "spoiler": is_spoiler,
                }
                vol["items"].append(entry)
                if item_category == "scenes":
                    chapter_scene_entries.append(entry)

        # Disambiguate multiple scene illustrations in the same chapter
        if len(chapter_scene_entries) > 1:
            for idx, entry in enumerate(chapter_scene_entries, start=1):
                entry["caption"] = f"{entry['caption']} (Scene {idx})"

    # Number generic Pathway Cards and untitled Artworks per volume cleanly
    volumes_list = []
    for vdef in VOLUME_DEFS:
        vol = volumes_map[vdef["id"]]
        if not vol["items"]:
            continue

        pathway_idx = 0
        generic_art_idx = 0
        for item in vol["items"]:
            if item["category"] == "pathways" and item["caption"].endswith("Pathway Card"):
                pathway_idx += 1
                item["caption"] = f"{vol['label']} · Pathway Card {pathway_idx}"
            elif item["category"] == "artworks" and item["caption"].endswith("Artwork"):
                generic_art_idx += 1
                item["caption"] = f"{vol['label']} · Artwork {generic_art_idx}"

        volumes_list.append(vol)

    data = {
        "books": {
            "lotm": {
                "title": "Lord of the Mysteries",
                "volumes": volumes_list,
            }
        }
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    total_items = sum(len(v["items"]) for v in volumes_list)
    print(f"Generated {output_path} with {len(volumes_list)} volumes and {total_items} illustrations.")
    return data


if __name__ == "__main__":
    build_gallery()
