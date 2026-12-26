import json
import os
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
from PIL import Image

# ============================================================
# CONFIGURATION
# ============================================================
# Master website images (kept high-quality; never modified in-place)
SOURCE_DIR = "./images"
# Output for Default EPUB3 (color WebP)
WEBP_DIR = "./images_default"
# Output for Legacy EPUB2 (e-ink grayscale progressive JPEG)
JPEG_DIR = "./images_legacy"
# Optional per-image quality overrides from offline SSIMULACRA2 tuning
OVERRIDES_PATH = os.path.join(os.path.dirname(__file__), "epub_image_overrides.json")

# Priority 1: Always preserve covers, synopsis cards, and small comic text
LOCKED = {
    "images/coi/cover.webp",
    "images/lotm/book/0001.webp",
    "images/lotm/book/0002.webp",
    "images/lotm/book/0099.webp",
    "images/lotm/cover.webp",
    "images/lotm/vol_2/0243_desi_pie.webp",
    "images/lotm/vol_6/1179_fors_and_xio_comic.webp",
}

# 5-Rule parameters for Default EPUB3 WebP (always -define webp:method=6 -strip)
# Evaluated in strict priority order:
#   locked -> book_card -> portrait -> panorama -> engraving -> scene
DEFAULT_RULES = {
    "locked":    {"max_dim": 1600, "quality": 85, "sharp_yuv": False},
    "book_card": {"max_dim": 1600, "quality": 80, "sharp_yuv": True},
    "portrait":  {"max_dim": 1440, "quality": 75, "sharp_yuv": False},
    "panorama":  {"max_dim": 1600, "quality": 78, "sharp_yuv": False},
    "engraving": {"max_dim": 1600, "quality": 75, "sharp_yuv": False},
    "scene":     {"max_dim": 1440, "quality": 78, "sharp_yuv": False},
}

# Rule-aware parameters for Legacy EPUB2 grayscale progressive JPEG (lean 6" e-ink)
# Keeps gothic text cards, engravings, comics, and panoramas legible while minimizing size
LEGACY_RULES = {
    "locked":    {"max_dim": 1024, "quality": 75, "gamma": "1.1"},
    "book_card": {"max_dim": 1024, "quality": 72, "gamma": "1.05"},
    "engraving": {"max_dim": 1024, "quality": 72, "gamma": None},   # Keep crisp ink contrast
    "panorama":  {"max_dim": 1080, "quality": 62, "gamma": "1.1"},  # Prevent tiny squashed strips
    "portrait":  {"max_dim": 700,  "quality": 62, "gamma": "1.1"},
    "scene":     {"max_dim": 700,  "quality": 62, "gamma": "1.1"},
}


def load_overrides():
    if os.path.exists(OVERRIDES_PATH):
        with open(OVERRIDES_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return {k.replace("\\", "/"): int(v) for k, v in raw.items()}
    return {}


OVERRIDES = load_overrides()


def gh_log(msg, log_type="info"):
    """Format logs for GitHub Actions UI - safe for Windows UTF-8."""
    if log_type == "group":
        print(f"::group::{msg}", flush=True)
    elif log_type == "endgroup":
        print("::endgroup::", flush=True)
    elif log_type == "error":
        print(f"::error::{msg}", flush=True)
    else:
        print(msg, flush=True)


def classify_image(input_path, norm_key):
    """
    Classify an image using strict priority order:
      1. locked
      2. book_card  ("/book/" in path)
      3. portrait   ("/characters/" in path)
      4. panorama   (max(w/h, h/w) >= 1.85)
      5. engraving  (mean RGB spread < 6.0)
      6. scene      (fallback)
    Returns (rule, has_alpha, mean_sat, width, height).
    """
    with Image.open(input_path) as im:
        w, h = im.size
        has_alpha = "A" in im.mode
        # Downsample lightly for fast, deterministic saturation check
        rgb = im.convert("RGB")
        if max(w, h) > 256:
            rgb.thumbnail((256, 256), Image.Resampling.BILINEAR)
        arr = np.asarray(rgb, dtype=np.float32)
        sat = float((arr.max(axis=2) - arr.min(axis=2)).mean())

    ar = max(w / max(h, 1), h / max(w, 1))
    if norm_key in LOCKED:
        rule = "locked"
    elif "/book/" in norm_key:
        rule = "book_card"
    elif "/characters/" in norm_key:
        rule = "portrait"
    elif ar >= 1.85:
        rule = "panorama"
    elif sat < 6.0:
        rule = "engraving"
    else:
        rule = "scene"

    return rule, has_alpha, sat, w, h


# ============================================================
# WORKER FUNCTION
# ============================================================
def process_image_suite(paths):
    """Processes a master WebP into Default (5-rule WebP) and Legacy (e-ink JPEG)."""
    input_path, relative_path = paths
    filename = os.path.basename(input_path)
    norm_rel = relative_path.replace("\\", "/")
    norm_key = f"images/{norm_rel}"

    webp_path = os.path.join(WEBP_DIR, relative_path)
    jpeg_path = os.path.join(JPEG_DIR, os.path.splitext(relative_path)[0] + ".jpg")

    os.makedirs(os.path.dirname(webp_path), exist_ok=True)
    os.makedirs(os.path.dirname(jpeg_path), exist_ok=True)

    try:
        src_bytes = os.path.getsize(input_path)
        rule, has_alpha, sat, w, h = classify_image(input_path, norm_key)

        # 1. Default EPUB3 WebP (5-rule, never crops/trims/unsharp/pass=10)
        d_cfg = DEFAULT_RULES[rule]
        d_max = d_cfg["max_dim"]
        d_q = OVERRIDES.get(norm_key, d_cfg["quality"])
        d_syuv = d_cfg["sharp_yuv"] or (rule == "locked" and "/book/" in norm_key)

        cmd_webp = [
            "magick",
            input_path,
            "-resize", f"{d_max}x{d_max}>",
            "-quality", str(d_q),
            "-define", "webp:method=6",
        ]
        if d_syuv:
            cmd_webp += ["-define", "webp:use-sharp-yuv=true"]
        cmd_webp += ["-strip", webp_path]
        subprocess.run(cmd_webp, check=True, capture_output=True)

        # 2. Legacy EPUB2 Grayscale Progressive JPEG (rule-aware for e-ink)
        l_cfg = LEGACY_RULES[rule]
        l_max = l_cfg["max_dim"]
        l_q = l_cfg["quality"]
        cmd_jpeg = ["magick", input_path]
        if has_alpha:
            # Flatten transparent cutouts onto white so JPEG never renders black backgrounds
            cmd_jpeg += ["-background", "white", "-alpha", "remove", "-alpha", "off"]
        cmd_jpeg += ["-resize", f"{l_max}x{l_max}>", "-colorspace", "gray"]
        if l_cfg["gamma"]:
            cmd_jpeg += ["-gamma", l_cfg["gamma"]]
        cmd_jpeg += [
            "-interlace", "plane",
            "-quality", str(l_q),
            "-strip",
            jpeg_path,
        ]
        subprocess.run(cmd_jpeg, check=True, capture_output=True)

        return {
            "status": "success",
            "file": norm_key,
            "rule": rule,
            "src_bytes": src_bytes,
            "webp_bytes": os.path.getsize(webp_path),
            "jpeg_bytes": os.path.getsize(jpeg_path),
            "webp_q": d_q,
            "webp_dim": d_max,
            "override": norm_key in OVERRIDES,
            "has_alpha": has_alpha,
        }

    except subprocess.CalledProcessError as e:
        err_msg = e.stderr.decode(errors="replace").strip() if e.stderr else str(e)
        return {"status": "error", "file": filename, "msg": err_msg}
    except Exception as e:
        return {"status": "critical", "file": filename, "msg": str(e)}


# ============================================================
# MAIN PIPELINE
# ============================================================
def run_pipeline():
    start_time = time.time()
    gh_log("🚀 Starting EPUB Image Suite Generation (5-Rule Default + Legacy)", "group")

    valid_exts = ".webp"
    tasks = []

    if not os.path.exists(SOURCE_DIR):
        gh_log(f"Source directory {SOURCE_DIR} not found.", "error")
        return

    for root, _, files in os.walk(SOURCE_DIR):
        for file in sorted(files):
            if file.lower().endswith(valid_exts):
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, SOURCE_DIR)
                tasks.append((full_path, rel_path))

    if not tasks:
        gh_log("No WebP images found in source.", "info")
        gh_log("", "endgroup")
        return

    print(
        f"Found {len(tasks)} master images | Loaded {len(OVERRIDES)} SS2 overrides | "
        f"Processing with {os.cpu_count()} cores..."
    )
    gh_log("", "endgroup")

    gh_log(f"Generating Suite for {len(tasks)} Images...", "group")
    success_count = 0
    error_count = 0
    stats = defaultdict(lambda: {"n": 0, "src": 0, "webp": 0, "jpeg": 0, "ovr": 0, "alpha": 0})
    totals = {"src": 0, "webp": 0, "jpeg": 0}

    with ProcessPoolExecutor() as executor:
        future_to_image = {executor.submit(process_image_suite, t): t for t in tasks}

        for i, future in enumerate(as_completed(future_to_image)):
            result = future.result()
            if result["status"] == "success":
                success_count += 1
                s = stats[result["rule"]]
                s["n"] += 1
                s["src"] += result["src_bytes"]
                s["webp"] += result["webp_bytes"]
                s["jpeg"] += result["jpeg_bytes"]
                s["ovr"] += int(result["override"])
                s["alpha"] += int(result["has_alpha"])
                totals["src"] += result["src_bytes"]
                totals["webp"] += result["webp_bytes"]
                totals["jpeg"] += result["jpeg_bytes"]
                if (i + 1) % 50 == 0 or (i + 1) == len(tasks):
                    print(
                        f"[{i+1}/{len(tasks)}] ✅ Processed (last: {result['rule']} "
                        f"q{result['webp_q']} -> {result['file']})",
                        flush=True,
                    )
            else:
                error_count += 1
                gh_log(f"❌ Failed: {result['file']} -> {result['msg']}", "error")

    gh_log("", "endgroup")

    duration = time.time() - start_time
    gh_log("📊 Suite Generation Summary", "group")
    mb = 1024 * 1024
    print(
        f"Total Time: {duration:.2f}s | Success: {success_count} | Failed: {error_count}"
    )
    if totals["src"] > 0:
        dw = (totals["webp"] / totals["src"] - 1) * 100
        dl = (totals["jpeg"] / totals["src"] - 1) * 100
        print(
            f"Master:  {totals['src']/mb:6.2f} MB | "
            f"Default WebP: {totals['webp']/mb:6.2f} MB ({dw:+.1f}%) | "
            f"Legacy JPEG: {totals['jpeg']/mb:6.2f} MB ({dl:+.1f}%)"
        )
        print(f"\n{'Rule':10s} {'Cnt':>4s} {'Ovr':>4s} {'RGBA':>4s} {'Master MB':>10s} {'Default MB':>11s} {'Legacy MB':>10s}")
        for rule in ("locked", "book_card", "portrait", "panorama", "engraving", "scene"):
            s = stats[rule]
            if not s["n"]:
                continue
            print(
                f"{rule:10s} {s['n']:4d} {s['ovr']:4d} {s['alpha']:4d} "
                f"{s['src']/mb:10.2f} {s['webp']/mb:11.2f} {s['jpeg']/mb:10.2f}"
            )
    gh_log("", "endgroup")

    if error_count:
        raise SystemExit(1)


if __name__ == "__main__":
    run_pipeline()
