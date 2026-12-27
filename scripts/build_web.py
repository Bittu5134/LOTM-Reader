import os
import re
import asyncio
import json
import hashlib
import imagesize
from pathlib import Path
import frontmatter
from build_gallery import build_gallery

# --- CONFIGURATION ---

# Where your .webp images are physically located on your machine for sizing
IMG_STORAGE_DIR = Path("website/static/assets/images")

# The URL path the browser will use to fetch images
IMG_PUBLIC_PREFIX = "/assets/images"

# Chapter bodies are emitted as plain HTML fragments (not Svelte components).
# The SvelteKit route at src/routes/(reader)/read/[book]/[tl]/[slug] reads them.
CONTENT_ROOT = Path("website/content")
# md-sha -> raw pandoc HTML. Lets unchanged chapters skip pandoc entirely.
CACHE_PATH = CONTENT_ROOT / ".cache.json"
# Bump when the pandoc invocation or post-processing changes, to invalidate the cache.
CACHE_VERSION = "1"

META_OUTPUT_PATH = Path("website/src/lib/meta.json")
# Slim per-TOC lists (slug/title/category only) that the reader loads lazily.
TOC_OUTPUT_DIR = Path("website/src/lib/generated")

MAX_CONCURRENT_TASKS = 75
semaphore = asyncio.Semaphore(MAX_CONCURRENT_TASKS)

completed_count = 0

# --- LOGGING HELPERS ---


def gh_log(message):
    print(message)


def gh_group(title):
    print(f"::group::{title}")


def gh_endgroup():
    print("::endgroup::")


# --- CORE LOGIC ---

_image_version_cache = {}


def image_version(path):
    """First 8 hex chars of the file's sha1. Appended as ?v= so a re-optimised
    image gets a new URL and can be cached as immutable."""
    key = str(path)
    if key not in _image_version_cache:
        h = hashlib.sha1()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 16), b""):
                h.update(chunk)
        _image_version_cache[key] = h.hexdigest()[:8]
    return _image_version_cache[key]


def process_html_images(html_content):
    """
    Finds img tags, preserves subfolder structure after 'images/',
    changes extension to webp, reads dimensions, injects width/height and a
    content-hash version query.
    """

    def replacer(match):
        full_tag = match.group(0)

        # Extract src using regex
        src_match = re.search(r'src=["\'](.*?)["\']', full_tag)
        if not src_match:
            return full_tag  # Skip malformed tags

        old_path = src_match.group(1)

        # 1. Parse Path & Preserve Subfolders
        # Normalize slashes to forward slashes for splitting
        normalized_path = old_path.replace("\\", "/")

        # Logic: If path is `../../images/sub/folder/img.jpg`, we want `sub/folder/img.webp`
        if "/images/" in normalized_path:
            # Split by /images/ and take the last part
            relative_part = normalized_path.split("/images/")[-1]
        elif "images/" in normalized_path:
            # Handle case where path starts with images/
            relative_part = normalized_path.split("images/")[-1]
        else:
            # Fallback: If 'images' keyword missing, just take the filename
            relative_part = Path(old_path).name

        # Convert extension to .webp (using Path for easy suffix handling)
        rel_path_obj = Path(relative_part).with_suffix(".webp")

        # 2. Construct Local File Path for sizing (OS-agnostic)
        local_file_path = IMG_STORAGE_DIR / rel_path_obj

        width_attr = ""
        height_attr = ""
        version_query = ""

        if local_file_path.exists():
            try:
                w, h = imagesize.get(local_file_path)
                width_attr = f" width={w}"
                height_attr = f" height={h}"
            except Exception as e:
                gh_log(f"::warning::Failed to read image size for {local_file_path}: {e}")
            version_query = f"?v={image_version(local_file_path)}"
        else:
            # Only warn if we can't find it (helps debug missing folders)
            gh_log(f"::warning::Image not found at expected path: {local_file_path}")

        # 3. Construct New Web URL (Must use forward slashes)
        new_src = f"{IMG_PUBLIC_PREFIX}/{rel_path_obj.as_posix()}{version_query}"

        # 4. Reconstruct Tag
        new_tag = re.sub(r'src=["\'].*?["\']', f'src="{new_src}"', full_tag)

        # Chapter illustrations are below the fold for most readers, so defer them
        # unless the source already sets a loading policy.
        lazy_attrs = ""
        if "loading=" not in new_tag:
            lazy_attrs = ' loading="lazy" decoding="async"'
        extra_attrs = f"{width_attr}{height_attr}{lazy_attrs}"

        if "/>" in new_tag:
            new_tag = new_tag.replace("/>", f"{extra_attrs} />")
        else:
            new_tag = new_tag.replace(">", f"{extra_attrs}>")

        return new_tag

    return re.sub(r"<img\s+[^>]*?>", replacer, html_content, flags=re.DOTALL)


def markdown_key(content):
    return hashlib.sha256(f"{CACHE_VERSION}\n{content}".encode("utf-8")).hexdigest()


async def render_markdown(content, title):
    """Run pandoc on one chapter body and return the raw HTML."""
    async with semaphore:
        process = await asyncio.create_subprocess_exec(
            "pandoc",
            "-f",
            "markdown",
            "-t",
            "html",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await process.communicate(input=content.encode("utf-8"))

        if stderr:
            gh_log(f"Pandoc Error for {title}: {stderr.decode()}")

        return stdout.decode("utf-8")


async def build_chapter(task, cache, new_cache, total_tasks):
    global completed_count

    key = markdown_key(task["content"])
    raw_html = cache.get(key)
    if raw_html is None:
        raw_html = await render_markdown(task["content"], task["title"])
    new_cache[key] = raw_html

    html_content = process_html_images(raw_html)

    # Only rewrite when content changed so unchanged fragments keep their mtime
    output_file = task["dest"]
    existing = None
    if output_file.exists():
        with open(output_file, "r", encoding="utf-8") as f:
            existing = f.read()
    if existing != html_content:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html_content)

    completed_count += 1
    if completed_count % 50 == 0 or completed_count == total_tasks:
        gh_log(f"Progress: [{completed_count}/{total_tasks}]")


def load_json(path, label):
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        gh_log(f"::warning::Failed to load previous {label}: {e}")
        return None


def prune_files(root, keep, pattern):
    """Delete files under root matching pattern that are not in keep."""
    pruned = 0
    if not root.exists():
        return pruned
    for path in root.rglob(pattern):
        if path.is_file() and path.resolve() not in keep:
            path.unlink()
            pruned += 1
    return pruned


async def main():
    paths = [
        "./chapters/lotm/webnovel/",
        "./chapters/lotm/oldtl/",
        "./chapters/coi/webnovel/",
    ]

    gh_group("Initialization")

    # Load existing discussion counts from meta.json so rebuilds don't wipe them
    existing_discussions = {}
    prev_meta = load_json(META_OUTPUT_PATH, "meta.json")
    if prev_meta:
        for b_id, tls in prev_meta.items():
            for tl_name, items in tls.items():
                for item in items:
                    if "discussions" in item and "slug" in item:
                        existing_discussions[(b_id, tl_name, str(item["slug"]))] = item["discussions"]

    cache = load_json(CACHE_PATH, "pandoc cache") or {}
    if not isinstance(cache, dict):
        cache = {}

    CONTENT_ROOT.mkdir(parents=True, exist_ok=True)
    TOC_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    tasks_data = []
    meta_map = {}
    toc_map = {}  # (book, tl) -> list of slim entries
    expected_fragments = set()

    gh_endgroup()

    gh_group("Indexing Chapters")

    for path in paths:
        if not os.path.exists(path):
            gh_log(f"Skipping: {path} (Not found)")
            continue

        master_path = os.path.join(path, "0000.md")
        if not os.path.exists(master_path):
            gh_log(f"Skipping: {path} (0000.md missing)")
            continue

        masterMD = frontmatter.load(master_path)
        bookID, bookTL = masterMD["metaBook"], masterMD["metaTl"].lower()

        if bookID not in meta_map:
            meta_map[bookID] = {}
        if bookTL not in meta_map[bookID]:
            meta_map[bookID][bookTL] = []

        files = sorted(
            f for f in os.listdir(path) if f.endswith(".md") and f != "0000.md"
        )
        gh_log(f"Found {len(files)} chapters for {bookID} ({bookTL})")

        for file in files:
            post = frontmatter.load(os.path.join(path, file))
            slug = post.metadata.get("slug")

            # Simple header fix
            post.content = re.sub(r"^#(#+)", r"\1", post.content, flags=re.MULTILINE)

            if not slug:
                continue

            slug = str(slug)
            entry_meta = dict(post.metadata)
            disc_key = (bookID, bookTL, slug)
            if "discussions" not in entry_meta and disc_key in existing_discussions:
                entry_meta["discussions"] = existing_discussions[disc_key]
            meta_map[bookID][bookTL].append(entry_meta)

            dest = CONTENT_ROOT / str(bookID) / str(bookTL) / f"{slug}.html"
            expected_fragments.add(dest.resolve())

            tasks_data.append(
                {
                    "content": post.content,
                    "title": post.metadata.get("title", "Unknown"),
                    "dest": dest,
                }
            )

        meta_map[bookID][bookTL].sort(key=lambda x: int(x.get("index", 0)))

        toc_map[(bookID, bookTL)] = [
            {
                "slug": str(e["slug"]),
                "title": e.get("title", ""),
                "category": e.get("category", ""),
            }
            for e in meta_map[bookID][bookTL]
            if e.get("slug")
        ]

    # Prune fragments for chapters that no longer exist
    pruned = prune_files(CONTENT_ROOT, expected_fragments, "*.html")
    if pruned:
        gh_log(f"Pruned {pruned} stale chapter fragments.")

    # Save Meta JSON (server-side use only: chapter index, discussion counts)
    with open(META_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(meta_map, f, indent=2)

    # Save slim TOC JSON per book/tl
    expected_toc = set()
    for (book_id, book_tl), entries in toc_map.items():
        toc_path = TOC_OUTPUT_DIR / f"toc-{book_id}-{book_tl}.json"
        expected_toc.add(toc_path.resolve())
        with open(toc_path, "w", encoding="utf-8") as f:
            json.dump(entries, f, separators=(",", ":"), ensure_ascii=False)
    for stale in TOC_OUTPUT_DIR.glob("toc-*.json"):
        if stale.resolve() not in expected_toc:
            stale.unlink()

    # Generate Gallery Index JSON
    build_gallery()

    gh_endgroup()

    total = len(tasks_data)
    gh_group(f"Processing {total} Chapters")

    new_cache = {}
    await asyncio.gather(
        *(build_chapter(td, cache, new_cache, total) for td in tasks_data)
    )

    # Keep only the entries used by this run, so the cache never grows unbounded
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(new_cache, f, ensure_ascii=False)

    gh_endgroup()
    cache_hits = sum(1 for k in new_cache if k in cache)
    gh_log(
        f"Build Complete. Pandoc cache hits: {cache_hits}/{len(new_cache)} unique "
        f"bodies ({total} chapters)"
    )


if __name__ == "__main__":
    asyncio.run(main())
