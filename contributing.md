# How to Contribute

Welcome to the **LOTM-Reader** project! 🧐

First off, **thank you** for considering contributing. This project relies on fans like you to fix typos, improve formatting, and ensure the reading experience is perfect for everyone.

**Don't worry if you are not a programmer or have never used GitHub before.** This guide is written specifically for you! You cannot "break" the website, so feel free to jump in.

---

## 📚 Table of Contents

1.  [The Easy Guide: How to Edit](#-the-easy-guide-how-to-edit)
2.  [Markdown Cheat Sheet (Formatting)](#-markdown-cheat-sheet)
3.  [How to Add Footnotes](#-how-to-add-footnotes)
4.  [Adding Images](#-adding-images)
5.  [What Should I Fix?](#-what-should-i-fix)

---

## 🚀 The Easy Guide: How to Edit

You can edit chapters directly in your web browser. You don't need to download anything! you can follow these steps or directly report any issues in our community [**discord server here.**](https://discord.gg/XmzJVsyuTQ)

### Step 1: Find the Chapter
1.  Navigate to the `chapters` folder in this repository.
2.  Click on the folder for the book (e.g., `lotm` or `coi`).
3.  Click on the translation source (e.g., `webnovel`).
4.  Find the `.md` file for the chapter you want to fix (e.g., `1.md` for Chapter 1).

### Step 2: Click the Pencil
1.  Look at the top-right corner of the file viewer.
2.  Click the **Pencil Icon** (✏️) that says "Edit this file".
    * *Note: If you don't have a GitHub account, it will ask you to sign up. It's free and takes 1 minute!*
3.  GitHub will create a "Fork" (your own personal copy) of the file. This is normal!

### Step 3: Make Your Changes
1.  You are now in the **Web Editor**. It looks like a normal text box.
2.  Fix the typos, add bolding, or correct the spacing.
3.  **Preview:** Click the "Preview" tab at the top of the editor to see how your changes look before saving.

### Step 4: Save (Commit) & Submit
1.  Scroll to the bottom of the page to the **"Commit changes"** box.
2.  **Commit message:** Write a short sentence about what you did.
    * *Example:* "Fixed typo in paragraph 3" or "Added missing scene break".
3.  Click the green **"Propose changes"** button.
4.  On the next page, click the green **"Create pull request"** button.
5.  Click **"Create pull request"** one more time to confirm.

🎉 **Done!** You have submitted your changes. A maintainer will review them and merge them into the site.

---

## 📝 Markdown Cheat Sheet

This project uses **Markdown** (specifically GFM/Pandoc). It is a very simple way to style text. Here are the basics you need to know:

### 1. Italics & Bold
* To make text *italic* (for internal thoughts or emphasis), put one asterisk around it:
    * Type: `*The Fool that doesn't belong to this era...*`
    * Result: *The Fool that doesn't belong to this era...*
* To make text **bold** (for sound effects or shouting), put two asterisks around it:
    * Type: `**Bang!**`
    * Result: **Bang!**

### 2. Scene Breaks
If the scene changes or time passes, insert a horizontal line.
* Type three dashes on a new line: `---`

### 3. Headers
For chapter titles or section dividers.
* Type: `# Chapter 1` (Main Title)
* Type: `### Part 1` (Smaller Subtitle)

> 🔗 **Want to learn more?** Check out the [GitHub Markdown Guide](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax) for a full tutorial.

---

## 🦶 How to Add Footnotes

Webnovels often have translation notes (T/N). Since we use Pandoc, adding footnotes is very easy!

### The Inline Method (Recommended)
You can write the note directly inside the sentence using a caret `^` and brackets `[]`.

**How to type it:**
```text
Klein looked at the potion formula^[A sequence 9 potion formula].
```

---

## 🖼️ Adding Images

Want to add or improve an illustration for a chapter or end-of-volume gallery?

1.  **Check for duplicates & spoilers first:** Make sure the image isn't already in `images/` and doesn't spoil future volumes.
2.  **Avoid watermarked or "DO NOT USE" images:** Skip commissions marked `SAMPLE`, `FOR DISPLAY ONLY`, or `DO NOT REPOST`. Minor artist tags are okay if the art is properly credited in `license.md` and `0000.md`.
3.  **Place the file in the right folder:**
    *   In-chapter scenes: `images/lotm/vol_X/` (or `images/coi/vol_X/`)
    *   End-of-volume galleries: `images/lotm/vol_X/Miscellaneous/`
4.  **Reference it in the chapter `.md` file:**
    ```markdown
    ![Short spoiler-free caption](../../../images/lotm/vol_1/example.webp)
    ```
5.  **Sync both editions (LOTM):** Apply the same chapter edit to both `chapters/lotm/webnovel/` and `chapters/lotm/oldtl/`.
6.  **Add artist credit:** Credit the artist in `license.md` and the book's `0000.md`.

### 🎨 Adding Art to the Explorer (`/gallery`)

The `/gallery` page also lists web-only art from `images/misc/` and `images/art/`. Every image in the repo, chapter illustrations included, has one record in `images/image_context.json`. Its hand-curated gallery data goes in that record's `"art"` object:

```json
{
  "path": "images/misc/Amon.webp",
  "...": "derived fields: size, chapter placements, visual description",
  "art": { "kind": "fan", "artist": "Example Artist", "credit_basis": "signature, bottom right", "tags": ["chibi"] }
}
```

Edit only `"art"`; the other fields are rebuilt by `python scripts/tools/build_image_context.py --sync`, which keeps every `"art"` and `"visual"` block. Run it after adding, moving or renaming images, so new files get a record. A moved image's `"art"` block has to move with it: the sync stops and lists the paths rather than drop one.

*   `kind`: `official` (publisher or author art), `fan` (community art), or `unsorted` (not yet checked; shown as "Unverified"). A caption that says "Official" or "Fan-made" settles an unverified image automatically.
*   `artist`: leave `""` if unknown. Never guess a credit.
*   `credit_basis`: optional note on where the credit came from (a watermark on the image, the artist's post, and so on), so others can check it.
*   `source`: link to the original post or page, when known.
*   `tags`: only from this list: `non_canon`, `promo`, `concept_art`, `cover`, `tribute`, `alternate`, `ship`, `chibi`, `comic`, `meme`, `sketch`, `monochrome`, `tarot` (art drawn as a tarot card). Any other tag fails the build. `non_canon` is only for art showing things that never happen in the story (gag comics, AUs, April Fools art); an alternate or redrawn version of a canon scene gets `alternate` instead. Words in the file name or caption (such as `chibi`, `poster`, `concept`, `alt`, `bw`) add tags too.
*   `title` and `category` (`scenes`, `characters`, `artworks`, `locations`, `artifacts`, `pathways`) replace the derived caption and type.
*   `characters`: who is in the picture, as slugs from `scripts/assets/characters.json` (e.g. `["audrey_hall"]`). Characters are also found from names in the file name, the caption and the record's `visual.characters`; add an alias to `characters.json` to catch a new spelling, or use `no_characters` to drop a wrong match.

To import a folder of art (for example, a download of a shared art folder), put it in `temp/drive_inbox/` and run a dry run first:

```bash
python scripts/tools/import_art.py temp/drive_inbox           # preview
python scripts/tools/import_art.py temp/drive_inbox --apply   # convert to WebP and add stubs
```

The tool writes WebP files to `images/art/<folder>/` and adds an `"art"` stub to `images/image_context.json` for new images only; run `build_image_context.py --sync` afterwards to fill in the rest of each record. Fill in `artist` and `source` for each stub, then run `python scripts/build_gallery.py`. Files under `images/art/` and `images/misc/` are web-only: the EPUB and image optimiser skip them.

---

## ✅ What Should I Fix?

Great first contributions include:

*   **Typos, punctuation, and missing italics** (especially internal thoughts using `*...*`).
*   **Scene break consistency** (`---` / `___`) and stray blank lines inside paragraphs.
*   **Misplaced images or generic/spoiler captions** (make sure the art sits right after the matching paragraph).
*   **Missing or incorrect footnotes** (`^[translation note]`).
*   **Broken links or formatting glitches** on either the website or downloaded EPUBs.

If you're unsure about a fix, open an issue with the chapter number and a short snippet (or screenshot) and we'll review it!