import datetime
import os
import re
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

import frontmatter

paths = [
    "./chapters/lotm/webnovel/",
    "./chapters/lotm/oldtl/",
    "./chapters/coi/webnovel/",
]
os.makedirs("./epub", exist_ok=True)
today = datetime.date.today().strftime("%B %d, %Y")


def run_pandoc_job(job):
    """Run one Pandoc conversion subprocess and return timing + size info."""
    t0 = time.time()
    build_type, epub_version, img_folder, epub_path, cmd = job
    subprocess.run(cmd, check=True, capture_output=True)
    dt = time.time() - t0
    size_mb = os.path.getsize(epub_path) / (1024 * 1024)
    return (build_type, epub_version, img_folder, epub_path, size_mb, dt)


def load_chapter(path_and_file):
    path, file = path_and_file
    post = frontmatter.load(path + file)
    return {**post.metadata, "content": post.content}


def main():
    wall_start = time.time()
    jobs = []

    for path in paths:
        print(f"{'='*80}\n---------- Preparing: {path} ----------")
        files = [f for f in os.listdir(path) if f.endswith(".md") and f != "0000.md"]
        chapters = defaultdict(list)

        with ThreadPoolExecutor(max_workers=min(16, (os.cpu_count() or 4) * 2)) as ex:
            for meta in ex.map(load_chapter, [(path, f) for f in files]):
                chapters[meta["section"]].append(meta)

        print(f"-----> Indexed {len(files)} files across {len(chapters)} sections.")
        masterMD = frontmatter.load(path + "0000.md")
        masterMD.content = masterMD.content.replace("{{DATE}}", today)

        bookTitle = masterMD["title"][0]["text"]
        bookID = masterMD["metaBook"]
        bookTL = masterMD["metaTl"]

        for section in chapters:
            chapters[section].sort(key=lambda x: int(x["index"]))
            content = ""
            for chapter in chapters[section]:
                chapter_content = chapter["content"].strip()
                discussion_id = chapter["discussion"]
                content += f"""{chapter_content}

___
- [Read Comments](https://github.com/Bittu5134/LOTM-Reader/discussions/{discussion_id})
- [Discord](https://discord.gg/XmzJVsyuTQ)

"""
            masterMD.content = masterMD.content.replace(f"<!-- [{section}] -->", content)

        for build_type in ["Default", "Legacy"]:
            if build_type == "Default":
                img_folder = "./images_default"
                img_format = ".webp"
                epub_version = "epub3"
            else:
                img_folder = "./images_legacy"
                img_format = ".jpg"
                epub_version = "epub2"

            current_content = masterMD.content
            current_content = current_content.replace("{{TYPE}}", build_type)
            current_content = current_content.replace("../../../images", img_folder)
            # Targeted regexes so prose text containing ".png"/".jpg"/".webp" is never altered
            current_content = re.sub(
                r"(\!\[[^\]]*\]\([^)]*)\.(jpe?g|png|webp)(\))",
                rf"\1{img_format}\3",
                current_content,
            )
            current_content = re.sub(
                r'(<img[^>]+src="[^"]*)\.(jpe?g|png|webp)(")',
                rf"\1{img_format}\3",
                current_content,
            )

            epub_filename = f"{bookTitle} - {bookTL} [{build_type}].epub"
            md_filename = f"{bookID}_{bookTL}_{build_type}.md"
            epub_path = os.path.join("./epub", epub_filename)
            md_path = os.path.join("./epub", md_filename)

            # Strip EPUB3-only collection metadata when building EPUB2 Legacy so EPUBCheck passes
            temp_metadata = dict(masterMD.metadata)
            if build_type == "Legacy":
                for epub3_key in ("belongs-to-collection", "collection-type", "group-position"):
                    temp_metadata.pop(epub3_key, None)
            temp_post = frontmatter.Post(current_content, **temp_metadata)
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(frontmatter.dumps(temp_post))

            cmd = [
                "pandoc",
                md_path,
                "-o",
                epub_path,
                f"--to={epub_version}",
                "--css",
                "./scripts/epub.css",
                "--toc",
                "--toc-depth=3",
                "--split-level=2",
                f"--epub-cover-image={img_folder}/{bookID}/cover{img_format}",
                "--epub-title-page=false",
            ]
            jobs.append((build_type, epub_version, img_folder, epub_path, cmd))

    prep_time = time.time() - wall_start
    # Cap at 2 workers so Pandoc's Haskell GC doesn't thrash CPU/memory (6 workers was slower!)
    workers = max(1, min(2, len(jobs), (os.cpu_count() or 2) // 2))
    print(f"\n{'='*80}\nPrepared {len(jobs)} EPUB jobs in {prep_time:.2f}s. Running {workers} parallel Pandoc builds...\n")

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(run_pandoc_job, job): job for job in jobs}
        for future in as_completed(futures):
            try:
                build_type, epub_version, _img_folder, epub_path, size_mb, dt = future.result()
                print(f"Done! {epub_path} ({epub_version}, {size_mb:.2f} MB in {dt:.1f}s)", flush=True)
            except subprocess.CalledProcessError as e:
                err = e.stderr.decode(errors="replace").strip() if e.stderr else str(e)
                print(f"ERROR building EPUB: {err}", flush=True)
                raise

    print(f"\nAll {len(jobs)} EPUBs built in {time.time() - wall_start:.1f}s total wall time.")


if __name__ == "__main__":
    main()
