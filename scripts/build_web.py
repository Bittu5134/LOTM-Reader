import os
import re
import asyncio
import json
import shutil
import imagesize
from pathlib import Path
import frontmatter
from build_gallery import build_gallery

# --- CONFIGURATION ---

# Where your .webp images are physically located on your machine for sizing
IMG_STORAGE_DIR = Path("website/static/assets/images")

# The URL path the browser will use to fetch images
IMG_PUBLIC_PREFIX = "/assets/images"

TEMPLATE_PATH = Path("website/src/lib/reader/template.svelte")
META_OUTPUT_PATH = Path("website/src/lib/meta.json")
OUTPUT_ROOT = Path("website/src/routes/(reader)/read/")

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


def process_html_images(html_content):
    """
    Finds img tags, preserves subfolder structure after 'images/',
    changes extension to webp, reads dimensions, and injects width/height.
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

        # 2. Construct New Web URL (Must use forward slashes)
        new_src = f"{IMG_PUBLIC_PREFIX}/{rel_path_obj.as_posix()}"

        # 3. Construct Local File Path for sizing (OS-agnostic)
        local_file_path = IMG_STORAGE_DIR / rel_path_obj

        width_attr = ""
        height_attr = ""

        if local_file_path.exists():
            try:
                w, h = imagesize.get(local_file_path)
                width_attr = f' width={w}'
                height_attr = f' height={h}'
            except Exception as e:
                gh_log(f"::warning::Failed to read image size for {local_file_path}: {e}")
        else:
            # Only warn if we can't find it (helps debug missing folders)
            gh_log(f"::warning::Image not found at expected path: {local_file_path}")

        # 4. Reconstruct Tag
        new_tag = re.sub(r'src=["\'].*?["\']', f'src="{new_src}"', full_tag)

        if "/>" in new_tag:
            new_tag = new_tag.replace("/>", f"{width_attr}{height_attr} />")
        else:
            new_tag = new_tag.replace(">", f"{width_attr}{height_attr}>")

        return new_tag

    return re.sub(r"<img\s+[^>]*?>", replacer, html_content, flags=re.DOTALL)


async def convert_chapter(
    post_content, post_meta, output_file, total_tasks, template_str
):
    global completed_count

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

        stdout, stderr = await process.communicate(input=post_content.encode("utf-8"))

        if stderr:
            gh_log(
                f"Pandoc Error for {post_meta.get('title', 'Unknown')}: {stderr.decode()}"
            )

        html_content = stdout.decode("utf-8")

        # Process Images
        html_content = process_html_images(html_content)

        # Inject HTML into the Svelte template
        # FIX: Correctly target the placeholder
        final_svelte_content = template_str.replace("<!-- [DATA] -->", html_content)

        # Inject Metadata
        final_svelte_content = final_svelte_content.replace(
            "// [METADATA]", f"let ch_meta = {json.dumps(post_meta)}"
        )

        # Cleanup
        final_svelte_content = final_svelte_content.replace("// [IMG_IMPORT]", "")

        # Only rewrite when content changed to avoid unnecessary Vite HMR churn
        existing = None
        if output_file.exists():
            with open(output_file, "r", encoding="utf-8") as f:
                existing = f.read()
        if existing != final_svelte_content:
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(final_svelte_content)

        completed_count += 1
        if completed_count % 50 == 0 or completed_count == total_tasks:
            gh_log(f"Progress: [{completed_count}/{total_tasks}]")


async def main():
    paths = [
        "./chapters/lotm/webnovel/",
        "./chapters/lotm/oldtl/",
        "./chapters/coi/webnovel/",
    ]

    gh_group("Initialization")

    if not TEMPLATE_PATH.exists():
        gh_log(f"::error::Template not found at {TEMPLATE_PATH}")
        exit(1)

    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        template_str = f.read()

    # Load existing discussion counts from meta.json so rebuilds don't wipe them
    existing_discussions = {}
    if META_OUTPUT_PATH.exists():
        try:
            with open(META_OUTPUT_PATH, "r", encoding="utf-8") as f:
                prev_meta = json.load(f)
            for b_id, tls in prev_meta.items():
                for tl_name, items in tls.items():
                    for item in items:
                        if "discussions" in item and "slug" in item:
                            existing_discussions[(b_id, tl_name, str(item["slug"]))] = item["discussions"]
        except Exception as e:
            gh_log(f"::warning::Failed to load previous meta.json discussions: {e}")

    # Avoid shutil.rmtree(OUTPUT_ROOT) so a running Vite dev server doesn't drop /read/* routes
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    expected_dirs = set()

    tasks_data = []
    meta_map = {}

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

            entry_meta = dict(post.metadata)
            disc_key = (bookID, bookTL, str(slug))
            if "discussions" not in entry_meta and disc_key in existing_discussions:
                entry_meta["discussions"] = existing_discussions[disc_key]
            meta_map[bookID][bookTL].append(entry_meta)

            # Ensure path components are strings
            output_dir = OUTPUT_ROOT / str(bookID) / str(bookTL) / str(slug)
            output_dir.mkdir(parents=True, exist_ok=True)
            expected_dirs.add(output_dir.resolve())

            tasks_data.append(
                {
                    "content": post.content,
                    "meta": post.metadata,
                    "dest": output_dir / "+page.svelte",
                }
            )

        meta_map[bookID][bookTL].sort(key=lambda x: int(x.get("index", 0)))

    # Prune only stale generated slug directories no longer present in chapters/
    pruned = 0
    for book_dir in list(OUTPUT_ROOT.iterdir()):
        if not book_dir.is_dir():
            continue
        for tl_dir in list(book_dir.iterdir()):
            if not tl_dir.is_dir():
                continue
            for slug_dir in list(tl_dir.iterdir()):
                if slug_dir.is_dir() and slug_dir.resolve() not in expected_dirs:
                    shutil.rmtree(slug_dir)
                    pruned += 1
    if pruned:
        gh_log(f"Pruned {pruned} stale chapter output directories.")

    # Save Meta JSON
    with open(META_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(meta_map, f, indent=2)

    # Generate Gallery Index JSON
    build_gallery()

    gh_endgroup()

    total = len(tasks_data)
    gh_group(f"Processing {total} Chapters")

    tasks = [
        convert_chapter(td["content"], td["meta"], td["dest"], total, template_str)
        for td in tasks_data
    ]

    await asyncio.gather(*tasks)

    gh_endgroup()
    gh_log("Build Complete.")


if __name__ == "__main__":
    asyncio.run(main())
