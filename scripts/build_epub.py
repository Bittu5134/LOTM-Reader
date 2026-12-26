import datetime
import os
import re
import subprocess
from collections import defaultdict

import frontmatter

paths = [
    "./chapters/lotm/webnovel/",
    "./chapters/lotm/oldtl/",
    "./chapters/coi/webnovel/",
]
os.makedirs("./epub", exist_ok=True)
today = datetime.date.today().strftime("%B %d, %Y")


def strip_body_images(content):
    """Remove all markdown and HTML images from chapter text for Text-Only editions."""
    # Remove markdown images ![alt](url)
    content = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", content)
    # Remove HTML <img ...> tags
    content = re.sub(r"<img\b[^>]*>", "", content, flags=re.IGNORECASE)
    # Remove gallery and pathways-guide sections that become empty in Text-Only builds
    content = re.sub(
        r"^## (?:Image Gallery|Pathways Guide)[^\n]*\n(?:.*?(?=^## |^# |^___\s*$|\Z))",
        "",
        content,
        flags=re.MULTILINE | re.DOTALL,
    )
    # Remove empty Synopsis image heading if blank
    content = re.sub(
        r"^# Synopsis[^\n]*\n\s*(?=^# |\Z)",
        "",
        content,
        flags=re.MULTILINE,
    )
    content = re.sub(r"\n{3,}", "\n\n", content)
    return content


for path in paths:
    print(f"{'='*100}\n\n{'-'*10} Starting build for: {path} {'-'*10}")
    files = [f for f in os.listdir(path) if f.endswith(".md") and f != "0000.md"]
    chapters = defaultdict(list)

    for file in files:
        post = frontmatter.load(path + file)
        metadata = post.metadata
        content = post.content
        chapters[metadata["section"]].append({**metadata, "content": content})

    print(f"{'-'*5}> Indexed {len(files)} files across {len(chapters)} sections.")
    masterMD = frontmatter.load(path + "0000.md")
    masterMD.content = masterMD.content.replace("{{DATE}}", today)

    print(f"{'-'*5}> Replacing Sections")
    for section in chapters:
        chapters[section].sort(key=lambda x: int(x["index"]))
        print(f"Processing section: {section} ({len(chapters[section])} chapters)")
        content = ""
        for chapter in chapters[section]:
            chapter_content = chapter["content"].strip()
            discussion_id = chapter["discussion"]
            content += f"""{chapter_content}

___
- [Read Comments](https://github.com/Bittu5134/LOTM-Reader/discussions/{discussion_id})
- [Discord](https://discord.gg/XmzJVsyuTQ)

"""

        bookTitle = masterMD["title"][0]["text"]
        bookID = masterMD["metaBook"]
        bookTL = masterMD["metaTl"]
        masterMD.content = masterMD.content.replace(f"<!-- [{section}] -->", content)

    print(f"{'-'*5}> Producing Epubs")

    for build_type in ["Default", "Legacy", "Text-Only"]:
        if build_type == "Default":
            img_folder = "./images_default"
            img_format = ".webp"
            epub_version = "epub3"
        elif build_type == "Legacy":
            img_folder = "./images_legacy"
            img_format = ".jpg"
            epub_version = "epub2"
        else:  # Text-Only (EPUB3, cover only, no body/gallery images)
            img_folder = "./images_default"
            img_format = ".webp"
            epub_version = "epub3"

        current_content = masterMD.content
        current_content = current_content.replace("{{TYPE}}", build_type)

        if build_type == "Text-Only":
            current_content = strip_body_images(current_content)
        else:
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

        print(f"\nConverting to {build_type} ({epub_version}) using {img_folder}...")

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

        subprocess.run(cmd, check=True)
        size_mb = os.path.getsize(epub_path) / (1024 * 1024)
        print(f"Done! {build_type} EPUB available at: {epub_path} ({size_mb:.2f} MB)")

    print("")
