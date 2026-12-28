import json
import os
import re
import struct
from pathlib import Path
from urllib.parse import quote, unquote

IMAGES_ROOT = Path("images")
LOTM_CHAPTERS_DIR = Path("chapters/lotm/webnovel")
COI_CHAPTERS_DIR = Path("chapters/coi/webnovel")
GALLERY_OUTPUT_PATH = Path("website/src/lib/gallery.json")
IMG_PUBLIC_PREFIX = "/assets/images"

# Misc artwork (web-only, not chapter illustrations): web gallery only. Excluded from the EPUB and image optimiser.
MISC_DIR = IMAGES_ROOT / "misc"
MISC_PUBLIC_PREFIX = "/assets/images/misc"
MISC_PLACEMENT_FILE = Path("scripts/assets/misc_placement.json")

# Hand-curated art (Drive imports, etc.): web gallery only, tagged misc. kind/artist/source/tags live in metadata.
ART_DIR = IMAGES_ROOT / "art"
IMAGE_CONTEXT_FILE = Path("images/image_context.json")
CHARACTERS_FILE = Path("scripts/assets/characters.json")
ART_KINDS = {"official", "fan", "unsorted"}
OFFICIAL_CREDIT = "Lord of the Mysteries official (China Literature)"
# Tags the gallery shows (keep in sync with TAGS in website/src/lib/gallery/types.ts)
TAGS = {"non_canon", "promo", "concept_art", "cover", "tribute", "alternate",
        "ship", "chibi", "comic", "meme", "sketch", "monochrome", "tarot"}
# File-name words that imply a tag
TAG_WORDS = {
    "promo": "promo", "poster": "promo", "concept": "concept_art", "cover": "cover",
    "tribute": "tribute", "alt": "alternate", "alternate": "alternate",
    "chibi": "chibi", "comic": "comic", "meme": "meme", "sketch": "sketch",
    "bw": "monochrome", "monochrome": "monochrome",
}

# Known volume cover images (used when markdown omits "Cover Image" alt text)
VOLUME_COVERS = {
    "lotm/book/0003.webp",  # Volume 1
    "lotm/book/0019.webp",  # Volume 2
    "lotm/book/0030.webp",  # Volume 3
    "lotm/book/0043.webp",  # Volume 4
    "lotm/book/0053.webp",  # Volume 5
    "lotm/book/0064.webp",  # Volume 6
    "lotm/book/0072.webp",  # Volume 7
    "lotm/book/0078.webp",  # Volume 8
    "lotm/book/0087.webp",  # Side Stories & Bonus
}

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

LOTM_VOLUME_DEFS = [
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

COI_VOLUME_DEFS = [
    {"id": "vol1", "number": 1, "roman": "I", "label": "Volume 1", "title": "Nightmare", "categories": {"Volume 1"}},
    {"id": "vol2", "number": 2, "roman": "II", "label": "Volume 2", "title": "Lightseeker", "categories": {"Volume 2"}},
    {"id": "vol3", "number": 3, "roman": "III", "label": "Volume 3", "title": "Conspirer", "categories": {"Volume 3"}},
    {"id": "vol4", "number": 4, "roman": "IV", "label": "Volume 4", "title": "Sinner", "categories": {"Volume 4"}},
    {"id": "vol5", "number": 5, "roman": "V", "label": "Volume 5", "title": "Demoness", "categories": {"Volume 5"}},
    {"id": "vol6", "number": 6, "roman": "VI", "label": "Volume 6", "title": "Dreamweaver", "categories": {"Volume 6"}},
    {"id": "vol7", "number": 7, "roman": "VII", "label": "Volume 7", "title": "The Second Law", "categories": {"Volume 7"}},
    {"id": "vol8", "number": 8, "roman": "VIII", "label": "Volume 8", "title": "Eternal Aeon", "categories": {"Volume 8"}},
    {
        "id": "bonus",
        "number": 9,
        "roman": "Extra",
        "label": "Side Story",
        "title": "Daily Life in Cordu",
        "categories": {"Side Story", "One Shot", "Audio Drama", "Bonus Chapter"},
    },
]

BOOK_DEFS = [
    {
        "id": "lotm",
        "shortTitle": "LOTM",
        "title": "Lord of the Mysteries",
        "chapters_dir": LOTM_CHAPTERS_DIR,
        "volume_defs": LOTM_VOLUME_DEFS,
        "cover_rel": "lotm/book/0003.webp",
        "include_empty_volumes": False,
        "misc_dir": MISC_DIR,
        "misc_volume_id": "bonus",
    },
    {
        "id": "coi",
        "shortTitle": "COI",
        "title": "Circle of Inevitability",
        "chapters_dir": COI_CHAPTERS_DIR,
        "volume_defs": COI_VOLUME_DEFS,
        "cover_rel": "coi/cover.webp",
        "include_empty_volumes": True,
    },
]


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
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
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
    text = re.sub(r"(?<!\w)_{1,2}(?=\S)(.*?)(?<=\S)_{1,2}(?!\w)", r"\1", text)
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


def build_book_volumes(
    book_id: str,
    chapters_dir: Path,
    images_root: Path,
    volume_defs: list[dict],
    include_empty_volumes: bool = False,
    store: dict | None = None,
) -> list[dict]:
    category_to_vol = {
        cat: vdef["id"]
        for vdef in volume_defs
        for cat in vdef["categories"]
    }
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
        for vdef in volume_defs
    }

    if not chapters_dir.exists():
        return []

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

        if cat not in category_to_vol or slug is None:
            continue

        vol_id = category_to_vol[cat]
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

            for match in re.finditer(r"!\[([^\]]*)\]\(([^)]+)\)(\{[^}]*\})?", line):
                raw_alt, raw_src, attrs = (
                    match.group(1),
                    match.group(2),
                    match.group(3) or "",
                )
                rel = normalize_image_rel(raw_src)

                if rel in EXCLUDED_IMAGES:
                    continue

                # Volume cover images
                is_cover = (
                    raw_alt.strip().lower() == "cover image"
                    or rel in VOLUME_COVERS
                    or (
                        rel.startswith(f"{book_id}/book/")
                        and "hidden-caption" in attrs
                        and "fetchpriority" in attrs
                    )
                )
                if is_cover:
                    if not vol["cover"] and (images_root / rel).exists():
                        vol["cover"] = f"{IMG_PUBLIC_PREFIX}/{rel}"
                    continue

                # Deduplicate repeated assets across volumes (e.g. World Map)
                if rel in seen_global:
                    continue

                # Determine gallery category
                if "pathways" in cur_h2 or "pathways" in cur_h3:
                    item_category = "pathways"
                elif cur_h3 == "characters" or "/characters/" in f"/{rel}":
                    item_category = "characters"
                elif cur_h3 in {"locations", "places"} or "/backgrounds/" in f"/{rel}":
                    item_category = "locations"
                elif cur_h3 == "artifacts & concept art":
                    item_category = "artifacts"
                elif cur_h3 == "scenes":
                    item_category = "scenes"
                elif (
                    cur_h3 in {"artworks", "art"}
                    or cur_h2 == "artworks"
                    or "/miscellaneous/" in f"/{rel.lower()}"
                ):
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
                    "id": f"{book_id}-{vol_id}-{len(vol['items']) + 1:03d}",
                    "src": f"{IMG_PUBLIC_PREFIX}/{rel}",
                    "caption": caption,
                    "category": item_category,
                    "chapterSlug": slug_int,
                    "chapterTitle": ch_title,
                    "width": w,
                    "height": h,
                    "spoiler": is_spoiler,
                }
                entry.update(item_meta_fields(rel, store))
                vol["items"].append(entry)
                if item_category == "scenes":
                    chapter_scene_entries.append(entry)

        # Disambiguate multiple scene illustrations in the same chapter
        if len(chapter_scene_entries) > 1:
            for idx, entry in enumerate(chapter_scene_entries, start=1):
                entry["caption"] = f"{entry['caption']} (Scene {idx})"

    # Number generic Pathway Cards and untitled Artworks per volume cleanly
    volumes_list = []
    for vdef in volume_defs:
        vol = volumes_map[vdef["id"]]
        if not vol["items"] and not include_empty_volumes:
            continue
        if vol["chapterRange"] == [None, None]:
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

    return volumes_list


def insert_by_chapter(items: list[dict], item: dict) -> None:
    """Insert a gallery item before the first existing item from a later chapter (chapter 0 goes last)."""
    c = item["chapterSlug"]
    if c == 0:
        items.append(item)
        return
    for i, existing in enumerate(items):
        if existing["chapterSlug"] > c:
            items.insert(i, item)
            return
    items.append(item)


def load_misc_placement() -> dict:
    if not MISC_PLACEMENT_FILE.exists():
        return {}
    return json.loads(MISC_PLACEMENT_FILE.read_text(encoding="utf-8")).get("images", {})


def load_art_metadata() -> dict:
    """Per-image records from images/image_context.json, keyed by path under images/.

    items: each record's hand-curated "art" block (see ART_FIELDS in
    scripts/tools/build_image_context.py). visual: the characters its visual description names.
    """
    store = {"defaults": {}, "items": {}, "visual": {}}
    if not IMAGE_CONTEXT_FILE.exists():
        return store
    for rec in json.loads(IMAGE_CONTEXT_FILE.read_text(encoding="utf-8")).get("images", []):
        rel = rec["path"].removeprefix("images/")
        if rec.get("art"):
            store["items"][rel] = rec["art"]
        names = (rec.get("visual") or {}).get("characters") or []
        if isinstance(names, list) and names:
            store["visual"][rel] = names
    return store


def resolve_art_meta(rel: str, store: dict | None) -> dict:
    """Merged metadata for one image. rel is relative to images/, e.g. 'misc/Amon.webp'."""
    store = store or {"defaults": {}, "items": {}, "visual": {}}
    merged = {
        "kind": "unsorted",
        "book": "lotm",
        "artist": "",
        "source": "",
        "tags": [],
        "title": "",
        "volume": None,
        "chapter": 0,
    }
    prefixes = [p for p in store["defaults"] if rel.startswith(p)]
    if prefixes:
        merged.update(store["defaults"][max(prefixes, key=len)])
    merged.update(store["items"].get(rel, {}))
    if merged["kind"] not in ART_KINDS:
        raise ValueError(f"{rel}: kind must be one of {sorted(ART_KINDS)}, got {merged['kind']!r}")
    return merged


def normalize_tag(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")


def item_meta_fields(rel: str, store: dict | None) -> dict:
    """Fields merged onto a gallery item: kind, artist, source and tags."""
    meta = resolve_art_meta(rel, store)
    tags = list(dict.fromkeys(t for t in (normalize_tag(r) for r in meta["tags"]) if t))
    unknown = [t for t in tags if t not in TAGS]
    if unknown:
        raise ValueError(f"{rel}: unknown tags {unknown}; allowed: {sorted(TAGS)} (characters go in 'characters')")
    return {
        "kind": meta["kind"],
        "artist": meta["artist"],
        "source": meta["source"],
        "tags": tags,
        "_characters": [normalize_tag(c) for c in meta.get("characters", [])],
        "_no_characters": [normalize_tag(c) for c in meta.get("no_characters", [])],
        "_visual_characters": list((store or {}).get("visual", {}).get(rel, [])),
    }


def load_characters(book_id: str) -> dict:
    if not CHARACTERS_FILE.exists():
        return {}
    return json.loads(CHARACTERS_FILE.read_text(encoding="utf-8")).get(book_id, {})


CATEGORIES = {"scenes", "characters", "artworks", "locations", "artifacts", "pathways"}


def apply_overrides(volumes: list[dict], store: dict) -> None:
    """Hand-set title and category from each image's "art" block win over derived ones."""
    for vol in volumes:
        for item in vol["items"]:
            rel = unquote(item["src"].split(f"{IMG_PUBLIC_PREFIX}/", 1)[-1])
            meta = store["items"].get(rel, {})
            if meta.get("title"):
                item["caption"] = meta["title"]
            if meta.get("category"):
                if meta["category"] not in CATEGORIES:
                    raise ValueError(f"{rel}: category must be one of {sorted(CATEGORIES)}")
                item["category"] = meta["category"]


def tag_characters(volumes: list[dict], roster: dict) -> dict:
    """Set each item's characters, and tags implied by TAG_WORDS, from its file name and own
    caption (see characters.json). Returns the display names of the characters used."""
    patterns = {
        slug: re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(normalize_tag(a).replace("_", " ")) for a in c["aliases"]) + r")(?![a-z0-9])")
        for slug, c in roster.items()
    }
    # Names written in image_context.json visual descriptions, matched to roster slugs
    by_name = {}
    for slug, c in roster.items():
        for n in [slug, c["name"], *c["aliases"], *c.get("titles", [])]:
            by_name.setdefault(normalize_tag(n), slug)
    used = {}
    for vol in volumes:
        for item in vol["items"]:
            stem = unquote(item["src"].rsplit("/", 1)[-1].rsplit(".", 1)[0])
            caption = "" if item["caption"].startswith("Chapter ") else item["caption"]
            text = normalize_tag(f"{stem} {caption}").replace("_", " ")
            hand = item.pop("_characters", [])
            blocked = set(item.pop("_no_characters", []))
            found = [s for s, pat in patterns.items() if pat.search(text)]
            seen = [by_name[n] for n in map(normalize_tag, item.pop("_visual_characters", [])) if n in by_name]
            chars = [c for c in dict.fromkeys(hand + found + seen) if c not in blocked]
            for c in chars:
                if c not in roster:
                    raise ValueError(f"{item['src']}: character {c!r} is not in {CHARACTERS_FILE.name}")
                used[c] = roster[c]["name"]
            item["characters"] = chars
            words = set(text.split())
            # Curator captions such as "(Official Concept Art)" or "Fan-made ..." settle unverified items
            if item["kind"] == "unsorted":
                cap_words = set(normalize_tag(caption).split("_"))
                if "official" in cap_words:
                    item["kind"] = "official"
                    if not item["artist"]:
                        item["artist"] = OFFICIAL_CREDIT
                elif {"fan", "made"} <= cap_words or "fanart" in cap_words:
                    item["kind"] = "fan"
            for word, tag in TAG_WORDS.items():
                if word in words and tag not in item["tags"]:
                    item["tags"].append(tag)
    return dict(sorted(used.items(), key=lambda kv: kv[1]))


def public_src(rel: str) -> str:
    return f"{IMG_PUBLIC_PREFIX}/" + "/".join(quote(part) for part in rel.split("/"))


def _resolve_placement(volumes, volume_number, chapter, fallback):
    target = None
    if volume_number:
        target = next((v for v in volumes if v.get("number") == volume_number), None)
    if target and chapter and not (target["chapterRange"][0] <= chapter <= target["chapterRange"][1]):
        chapter = 0  # chapter outside this volume's range: keep it at volume level
    return (target or fallback), (chapter or 0)


def _add_loose_entry(target, book_id, rel, file_path, caption, chapter, spoiler, tag, store):
    w, h = get_webp_dimensions(file_path)
    insert_by_chapter(target["items"], {
        "id": f"{book_id}-{target['id']}-{tag}-{len(target['items']) + 1:03d}",
        "src": public_src(rel),
        "caption": caption,
        "category": "scenes" if chapter else "artworks",
        "chapterSlug": chapter,
        "chapterTitle": "",
        "width": w,
        "height": h,
        "spoiler": spoiler,
        "misc": True,
        # Web-only is not the same as non-canon: most of this art shows canon scenes
        **item_meta_fields(rel, store),
    })


def _with_tag(fields: dict, tag: str) -> dict:
    if tag not in fields["tags"]:
        fields["tags"] = [tag, *fields["tags"]]
    return fields


def add_misc_items(volumes: list[dict], book_id: str, misc_dir: Path, fallback_volume_id: str, store: dict) -> None:
    """Place misc artwork in its volume (and chapter, when known), tagged misc (web-only).
    Misc with a chapter blur until the reader reaches it; misc with no volume are spoilers until the end.
    Placement comes from MISC_PLACEMENT_FILE; unmapped images go to the fallback volume at volume level."""
    if not misc_dir.exists():
        return
    placement = load_misc_placement()
    fallback = next((v for v in volumes if v["id"] == fallback_volume_id), None)
    for img in sorted(misc_dir.glob("*.webp")):
        spot = placement.get(img.name, {})
        volume_number = spot.get("volume")
        target, chapter = _resolve_placement(volumes, volume_number, int(spot.get("chapter") or 0), fallback)
        if target is None:
            continue
        rel = f"{misc_dir.name}/{img.name}"
        caption = resolve_art_meta(rel, store)["title"] or img.stem.replace("_", " ").strip()
        _add_loose_entry(target, book_id, rel, img, caption, chapter,
                         spoiler=volume_number is None, tag="misc", store=store)


def add_art_items(volumes: list[dict], book_id: str, art_dir: Path, fallback_volume_id: str, store: dict) -> None:
    """Place loose art from images/art/ (web-only, tagged misc). Volume and chapter come from metadata;
    unplaced art goes to the fallback volume as a spoiler until the end, like unplaced misc."""
    if not art_dir.exists():
        return
    fallback = next((v for v in volumes if v["id"] == fallback_volume_id), None)
    for img in sorted(art_dir.rglob("*.webp")):
        rel = img.relative_to(IMAGES_ROOT).as_posix()
        meta = resolve_art_meta(rel, store)
        if meta["book"] != book_id:
            continue
        target, chapter = _resolve_placement(volumes, meta["volume"], int(meta["chapter"] or 0), fallback)
        if target is None:
            continue
        caption = meta["title"] or img.stem.replace("_", " ").strip()
        _add_loose_entry(target, book_id, rel, img, caption, chapter,
                         spoiler=meta["volume"] is None, tag="art", store=store)


def build_gallery(
    images_root: Path = IMAGES_ROOT,
    output_path: Path = GALLERY_OUTPUT_PATH,
) -> dict:
    books_out = {}
    summary_parts = []
    store = load_art_metadata()
    kind_counts = {k: 0 for k in sorted(ART_KINDS)}

    for bdef in BOOK_DEFS:
        volumes_list = build_book_volumes(
            book_id=bdef["id"],
            chapters_dir=bdef["chapters_dir"],
            images_root=images_root,
            volume_defs=bdef["volume_defs"],
            include_empty_volumes=bdef["include_empty_volumes"],
            store=store,
        )
        if bdef.get("misc_dir"):
            add_misc_items(volumes_list, bdef["id"], bdef["misc_dir"], bdef["misc_volume_id"], store)
        add_art_items(volumes_list, bdef["id"], ART_DIR, bdef.get("misc_volume_id", "bonus"), store)
        apply_overrides(volumes_list, store)
        characters = tag_characters(volumes_list, load_characters(bdef["id"]))
        for vol in volumes_list:
            for item in vol["items"]:
                kind_counts[item["kind"]] += 1
        cover_rel = bdef.get("cover_rel", "")
        book_cover = (
            f"{IMG_PUBLIC_PREFIX}/{cover_rel}"
            if cover_rel and (images_root / cover_rel).exists()
            else ""
        )
        books_out[bdef["id"]] = {
            "id": bdef["id"],
            "shortTitle": bdef["shortTitle"],
            "title": bdef["title"],
            "cover": book_cover,
            "characters": characters,
            "volumes": volumes_list,
        }
        total_items = sum(len(v["items"]) for v in volumes_list)
        summary_parts.append(
            f"{bdef['shortTitle']}: {len(volumes_list)} volumes / {total_items} illustrations"
        )
    print("Kinds: " + ", ".join(f"{k} {n}" for k, n in kind_counts.items()))

    data = {"books": books_out}

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"Generated {output_path} ({'; '.join(summary_parts)}).")
    return data


if __name__ == "__main__":
    build_gallery()
