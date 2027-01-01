#!/usr/bin/env python3
"""Validate Agent Avatar Lab assets against Orca's avatar & GROUP icon rules.

Usage:
    python3 tools/check_avatars.py                # validate the repository gallery/
    python3 tools/check_avatars.py some.png dir/  # validate explicit files or folders
    python3 tools/check_avatars.py --json         # machine-readable report

What is checked
---------------
Deliverable PNGs (avatars and 512+ icon masters by default):
  * real PNG, square, side length 512-2000 px, file size <= 2 MiB
    (Orca's `bots.avatar.upload` RPC rules; the same master is used for group icons)
Preview PNGs (`preview-*.png` or `<name>-16/32/64/128/256.png`):
  * real PNG, square, side >= 16 px, file size <= 512 KiB
Banner / cover / sheet PNGs (`evolution*.png`, `cover-*.png`, `banner-*.png`, `*-sheet.png`):
  * real PNG, at least 300x100 px, file size <= 2 MiB (documentation images,
    never uploaded to Orca; square and 512 px rules do not apply)
Animation frames (`frames/`, `frames2/`):
  * real, decodable PNGs; size/shape restrictions do not apply (they are
    frame sequences for animated previews, not upload assets)
GIF previews (`*.gif`):
  * real, decodable GIF; every frame decodes (catches truncation);
    frame count, dimensions and duration are reported
Also rejected anywhere in the gallery: symlinks, meta.json paths that are
absolute or contain `..`, and local-only `sources/` directories.

When run against the repository (`gallery/`), it also checks that every
gallery item has the expected files (`meta.json`, `process.md`, a main image,
and a 64 px preview for group icons), that summaries/tags stay short, and
that relative links in the README, docs and process notes resolve.
It exits non-zero if any check fails.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from PIL import Image, UnidentifiedImageError

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GALLERY = REPO_ROOT / "gallery"

MIN_SIDE = 512
MAX_SIDE = 2000
MAX_BYTES = 2 * 1024 * 1024        # 2 MiB
PREVIEW_MAX_BYTES = 512 * 1024     # 512 KiB
MAX_SUMMARY_CHARS = 40
MAX_TAGS = 2

PREVIEW_RE = re.compile(r"(^preview-|-(?:16|32|64|128|256)\.png$)", re.IGNORECASE)
BANNER_RE = re.compile(r"^(?:evolution|cover-|banner-)|-sheet\.png$", re.IGNORECASE)
FRAME_DIRS = {"frames", "frames2"}
SKIP_DIRS = {".git", ".tmp", "__pycache__", "node_modules", "sources"}
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|(?:src|href)=\"([^\"]+)\"")


def classify(path: Path) -> str:
    """Return 'preview', 'banner', 'frame', 'deliverable' or 'skip' for a PNG path."""
    if "sources" in path.parts:
        return "skip"
    if any(part in FRAME_DIRS for part in path.parts):
        return "frame"
    if BANNER_RE.search(path.name):
        return "banner"
    if PREVIEW_RE.search(path.name):
        return "preview"
    return "deliverable"


def alpha_stats(im: Image.Image) -> dict:
    """Compute alpha statistics for a PIL image (transparent / partial / opaque)."""
    if "A" not in im.getbands() and "transparency" not in im.info:
        return {"has_alpha": False, "mode": im.mode}
    rgba = im.convert("RGBA")
    alpha = rgba.getchannel("A")
    hist = alpha.histogram()
    total = sum(hist) or 1
    bbox = alpha.getbbox()
    return {
        "has_alpha": True,
        "mode": im.mode,
        "transparent_pct": round(100.0 * hist[0] / total, 1),
        "partial_pct": round(100.0 * sum(hist[1:255]) / total, 1),
        "opaque_pct": round(100.0 * hist[255] / total, 1),
        "alpha_min": alpha.getextrema()[0],
        "alpha_max": alpha.getextrema()[1],
        "bbox": list(bbox) if bbox else None,
    }


def check_png(path: Path, is_link: bool = False) -> dict:
    """Validate a single PNG file. Returns a report record."""
    rel = path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path
    kind = classify(path)
    rec = {
        "path": str(rel),
        "kind": kind,
        "status": "OK",
        "errors": [],
        "size_bytes": path.stat().st_size,
    }
    if is_link:
        rec["status"] = "FAIL"
        rec["errors"].append("symlinks are not allowed in the gallery")
        return rec
    if kind == "skip":
        rec["status"] = "SKIP"
        rec["note"] = "local-only sources/ directory (not allowed in the repo)"
        return rec

    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            rec["format"] = im.format
            rec["width"], rec["height"] = im.size
            rec["mode"] = im.mode
            if kind != "frame":
                rec["alpha"] = alpha_stats(im)
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        rec["status"] = "FAIL"
        rec["errors"].append(f"cannot decode PNG: {exc}")
        return rec

    if rec.get("format") != "PNG":
        rec["errors"].append(f"format is {rec.get('format')}, expected PNG")

    w, h = rec["width"], rec["height"]
    if kind == "frame":
        if rec["errors"]:
            rec["status"] = "FAIL"
        return rec
    if kind == "deliverable":
        if w != h:
            rec["errors"].append(f"not square ({w}x{h})")
        if not (MIN_SIDE <= min(w, h) <= MAX_SIDE):
            rec["errors"].append(f"side {min(w, h)}px outside {MIN_SIDE}-{MAX_SIDE}px")
        if rec["size_bytes"] > MAX_BYTES:
            rec["errors"].append(
                f"{rec['size_bytes'] / 1024 / 1024:.2f} MiB exceeds 2 MiB limit")
    elif kind == "preview":
        if w != h:
            rec["errors"].append(f"not square ({w}x{h})")
        if min(w, h) < 16:
            rec["errors"].append(f"preview side {min(w, h)}px is below 16px")
        if rec["size_bytes"] > PREVIEW_MAX_BYTES:
            rec["errors"].append(
                f"preview {rec['size_bytes'] / 1024:.0f} KiB exceeds 512 KiB limit")
    else:  # banner / cover used in documentation, not uploaded to Orca
        if w < 300 or h < 100:
            rec["errors"].append(f"banner {w}x{h} is smaller than 300x100")
        if rec["size_bytes"] > MAX_BYTES:
            rec["errors"].append(
                f"{rec['size_bytes'] / 1024 / 1024:.2f} MiB exceeds 2 MiB limit")

    if rec["errors"]:
        rec["status"] = "FAIL"
    return rec


def check_gif(path: Path, is_link: bool = False) -> dict:
    """Validate a GIF preview: decodable, all frames readable, not truncated."""
    rel = path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path
    rec = {
        "path": str(rel),
        "kind": "gif",
        "status": "OK",
        "errors": [],
        "size_bytes": path.stat().st_size,
    }
    if is_link:
        rec["status"] = "FAIL"
        rec["errors"].append("symlinks are not allowed in the gallery")
        return rec
    try:
        with Image.open(path) as im:
            if im.format != "GIF":
                rec["errors"].append(f"format is {im.format}, expected GIF")
            else:
                rec["width"], rec["height"] = im.size
                n = getattr(im, "n_frames", 1)
                durations = []
                for i in range(n):  # decode every frame; raises on truncation
                    im.seek(i)
                    im.load()
                    durations.append(im.info.get("duration", 0))
                rec["frames"] = n
                rec["duration_ms"] = durations[0] if durations else 0
                rec["loop"] = im.info.get("loop")
    except (UnidentifiedImageError, OSError, SyntaxError, EOFError) as exc:
        rec["status"] = "FAIL"
        rec["errors"].append(f"cannot decode GIF: {exc}")
        return rec
    if rec["errors"]:
        rec["status"] = "FAIL"
    return rec


def iter_files(targets: list[Path], suffix: str) -> list[tuple[Path, bool]]:
    """Return (path, is_symlink) pairs for files matching suffix."""
    out: list[tuple[Path, bool]] = []
    for target in targets:
        if target.is_symlink():
            out.append((target, True))
        elif target.is_file():
            if target.suffix.lower() == suffix:
                out.append((target.resolve(), False))
        elif target.is_dir():
            for path in sorted(target.rglob(f"*{suffix}")):
                hidden = any(part in SKIP_DIRS for part in path.relative_to(target).parts[:-1])
                if hidden and "sources" not in path.parts:
                    continue  # hide VCS/cache dirs; still report sources/ as skipped
                if path.is_symlink():
                    out.append((path, True))
                elif path.is_file():
                    out.append((path.resolve(), False))
        else:
            print(f"warning: path not found: {target}", file=sys.stderr)
    return out


def meta_target(item: Path, rel: str, label: str, errors: list[str]) -> Path | None:
    """Resolve a meta.json path, rejecting absolute paths, '..' escapes and symlinks."""
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        errors.append(f"{label}: path escapes item folder: {rel}")
        return None
    target = item / rel
    if target.is_symlink():
        errors.append(f"{label}: symlink not allowed: {rel}")
        return None
    return target


def check_gallery_structure(gallery: Path) -> list[str]:
    """Check that each gallery item has meta.json, process.md and expected images."""
    errors: list[str] = []
    for stray in sorted(gallery.rglob("sources")):
        if stray.is_dir():
            errors.append(f"{stray.relative_to(REPO_ROOT)}: local-only sources/ directories must not be committed")
    for kind, required_master in (("avatars", "avatar.png"), ("group-icons", None), ("spotlights", None)):
        root = gallery / kind
        if not root.is_dir():
            errors.append(f"missing directory: {root.relative_to(REPO_ROOT)}")
            continue
        for item in sorted(p for p in root.iterdir() if p.is_dir()):
            label = f"{kind}/{item.name}"
            meta_path = item / "meta.json"
            if not (item / "process.md").is_file():
                errors.append(f"{label}: missing process.md")
            if not meta_path.is_file():
                errors.append(f"{label}: missing meta.json")
                continue
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"{label}: invalid meta.json: {exc}")
                continue
            for key in ("id", "kind", "title", "subtitle", "summary", "main", "thumb", "status"):
                if not meta.get(key):
                    errors.append(f"{label}: meta.json missing '{key}'")
            if meta.get("kind") != kind:
                errors.append(f"{label}: meta.json kind is {meta.get('kind')!r}, expected {kind!r}")
            summary = meta.get("summary", "")
            if len(summary) > MAX_SUMMARY_CHARS:
                errors.append(f"{label}: summary is {len(summary)} chars, keep it <= {MAX_SUMMARY_CHARS}")
            if len(meta.get("tags", [])) > MAX_TAGS:
                errors.append(f"{label}: {len(meta['tags'])} tags, keep at most {MAX_TAGS}")
            for key in ("main", "thumb"):
                value = meta.get(key)
                if not isinstance(value, str):
                    continue
                target = meta_target(item, value, label, errors)
                if target is not None and not target.is_file():
                    errors.append(f"{label}: meta.json {key} file missing: {value}")
            for variant in meta.get("variants", []):
                target = meta_target(item, variant["path"], label, errors)
                if target is not None and not target.is_file():
                    errors.append(f"{label}: variant image missing: {variant['path']}")
            for frame in meta.get("frames", []):
                fpath = frame["path"] if isinstance(frame, dict) else frame
                target = meta_target(item, fpath, label, errors)
                if target is not None and not target.is_file():
                    errors.append(f"{label}: frames preview missing: {fpath}")
            for art in meta.get("artifacts", []):
                apath = art["path"] if isinstance(art, dict) else art
                target = meta_target(item, apath, label, errors)
                if target is not None and not target.exists():
                    errors.append(f"{label}: artifact missing: {apath}")
            if kind == "avatars":
                if not (item / required_master).is_file():
                    errors.append(f"{label}: missing {required_master}")
            elif kind == "group-icons":
                pngs = sorted(item.glob("*.png"))
                masters = [p for p in pngs if classify(p) == "deliverable"]
                previews = [p for p in pngs if p.name.endswith("-64.png")]
                if not masters:
                    errors.append(f"{label}: no 512px master PNG found")
                if not previews:
                    errors.append(f"{label}: missing 64px PNG (group icon upload size)")
            else:  # spotlights
                if not list(item.glob("*.gif")):
                    errors.append(f"{label}: spotlight needs at least one .gif preview")
    return errors


def check_doc_links(root: Path) -> list[str]:
    """Check that relative links/images in README, docs, process notes and gallery.html resolve."""
    errors: list[str] = []
    docs = [root / "README.md", root / "CONTRIBUTING.md", root / "LICENSE-ARTWORKS.md",
            root / "gallery.html"]
    for base, pattern in (("docs", "*.md"), ("gallery", "*/*/*.md"), ("assets", "*/*.md")):
        base_path = root / base
        if base_path.is_dir():
            docs += sorted(base_path.glob(pattern))
    for doc in docs:
        if not doc.is_file():
            continue
        for m in LINK_RE.finditer(doc.read_text(encoding="utf-8")):
            url = (m.group(1) or m.group(2) or "").strip()
            if not url or url.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            path = url.split("#", 1)[0].split("?", 1)[0]
            if not path or Path(path).is_absolute():
                continue
            if not (doc.parent / path).exists():
                errors.append(f"{doc.relative_to(root)}: broken link: {url}")
    return errors


def fmt_alpha(rec: dict) -> str:
    a = rec.get("alpha") or {}
    if not rec.get("width"):
        return "-"
    if not a.get("has_alpha"):
        return "opaque (no alpha channel)"
    bbox = a.get("bbox")
    bbox_s = f"{bbox[0]},{bbox[1]}-{bbox[2]},{bbox[3]}" if bbox else "empty"
    return (f"clear {a['transparent_pct']}% / soft {a['partial_pct']}% / "
            f"opaque {a['opaque_pct']}% / bbox {bbox_s}")


def print_report(records: list[dict], structure_errors: list[str]) -> None:
    print("Agent Avatar Lab — avatar & group icon validation")
    print("=" * 72)
    for rec in records:
        if rec["status"] == "SKIP" or rec["kind"] in ("frame", "gif"):
            continue
        dims = f"{rec.get('width')}x{rec.get('height')}" if rec.get("width") else "-"
        size = rec["size_bytes"]
        size_s = f"{size / 1024:.1f} KiB" if size < 1024 * 1024 else f"{size / 1024 / 1024:.2f} MiB"
        print(f"[{rec['status']:4s}] {rec['kind']:11s} {rec['path']}")
        print(f"       {dims:>10s}  {size_s:>10s}  {fmt_alpha(rec)}")
        for err in rec["errors"]:
            print(f"       ! {err}")
    gifs = [r for r in records if r["kind"] == "gif"]
    if gifs:
        print("\nGIF previews:")
        for rec in gifs:
            dims = f"{rec.get('width')}x{rec.get('height')}" if rec.get("width") else "-"
            info = (f"{rec.get('frames', '?')} frames x {rec.get('duration_ms', '?')}ms, "
                    f"{rec['size_bytes'] / 1024:.0f} KiB") if rec["status"] != "FAIL" else "unreadable"
            print(f"  [{rec['status']:4s}] {rec['path']}  {dims}  {info}")
            for err in rec["errors"]:
                print(f"         ! {err}")
    skipped = [r for r in records if r["status"] == "SKIP"]
    if skipped:
        print(f"\nSkipped {len(skipped)} local sources/ file(s) (not allowed in the repo): "
              + ", ".join(r["path"] for r in skipped))
    if structure_errors:
        print("\nGallery structure & docs:")
        for err in structure_errors:
            print(f"  [FAIL] {err}")

    deliverables = [r for r in records if r["kind"] == "deliverable" and r["status"] != "SKIP"]
    previews = [r for r in records if r["kind"] == "preview" and r["status"] != "SKIP"]
    banners = [r for r in records if r["kind"] == "banner" and r["status"] != "SKIP"]
    frames = [r for r in records if r["kind"] == "frame" and r["status"] != "SKIP"]
    failed = [r for r in records if r["status"] == "FAIL"]
    total_bytes = sum(r["size_bytes"] for r in records if r["status"] != "SKIP")
    print("\nSummary")
    print("-" * 72)
    print(f"  deliverables checked : {len(deliverables)}")
    print(f"  previews checked     : {len(previews)}")
    print(f"  banners checked      : {len(banners)}")
    print(f"  animation frames     : {len(frames)} (decoded, not upload assets)")
    print(f"  gif previews         : {len(gifs)} (all frames decoded)")
    print(f"  skipped              : {len(skipped)}")
    print(f"  failures             : {len(failed)} (file checks) + {len(structure_errors)} (structure/docs)")
    print(f"  total size           : {total_bytes / 1024 / 1024:.2f} MiB (PNG + GIF)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", help="files or directories (default: gallery/)")
    ap.add_argument("--json", action="store_true", help="print JSON instead of the table")
    ap.add_argument("--no-structure", action="store_true",
                    help="skip gallery structure checks even when scanning gallery/")
    args = ap.parse_args()

    targets = [Path(p).resolve() for p in args.paths] if args.paths else [DEFAULT_GALLERY]
    records = [check_png(p, link) for p, link in iter_files(targets, ".png")]
    records += [check_gif(p, link) for p, link in iter_files(targets, ".gif")]

    structure_errors: list[str] = []
    scanning_gallery = not args.paths and not args.no_structure
    if scanning_gallery:
        structure_errors = check_gallery_structure(DEFAULT_GALLERY)
        structure_errors += check_doc_links(REPO_ROOT)

    failures = [r for r in records if r["status"] == "FAIL"]
    if args.json:
        payload = {
            "records": records,
            "structure_errors": structure_errors,
            "ok": not failures and not structure_errors,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print_report(records, structure_errors)
        if failures or structure_errors:
            print("\nRESULT: FAILED")
        else:
            print("\nRESULT: PASS")
    return 1 if failures or structure_errors else 0


if __name__ == "__main__":
    sys.exit(main())
