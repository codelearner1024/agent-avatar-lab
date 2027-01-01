#!/usr/bin/env python3
"""Generate gallery.html from gallery/*/meta.json.

Every gallery item lives in `gallery/<kind>/<folder>/` with:
  * `meta.json`  — title, subtitle, summary, status, author, main/thumb,
                   optional variants / frames / artifacts / transparent flag
  * process.md + images/scripts

Usage:
    python3 tools/make_gallery.py            # rewrite gallery.html
    python3 tools/make_gallery.py --check    # exit 1 if gallery.html is stale

gallery.html (v0.3) is a standalone zero-dependency light page with a
system-aware light/dark theme toggle, inline GIF playback, and a 32/64/128/512
actual-size preview viewer (click a card). All asset paths are relative.
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GALLERY = REPO_ROOT / "gallery"
OUT_HTML = REPO_ROOT / "gallery.html"
BRAND_HERO = "assets/brand/hero-banner-1600x420.png"
BRAND_OG = "assets/brand/og-image-1280x630.png"

KINDS = [
    ("avatars", "Bot 头像", "Bot avatars", "Bot 头像", "先认脸，再看小动作。"),
    ("group-icons", "群图标", "Group icons", "群图标", "一群搭档，怎么挤进一张合影？"),
    ("spotlights", "动图 Spotlight", "Animated spotlights", "Spotlight", "拆开一秒钟，看看里面藏了几幅画。"),
]
STATUS_LABELS = {
    "current": ("当前使用", "status"),
    "original": ("原创作品", "status"),
    "chosen": ("最终采用", "status"),
    "spotlight": ("动图 Spotlight", "status"),
    "precursor": ("演化前身", "status alt"),
    "exploration": ("概念探索", "status alt"),
    "alternative": ("备选", "status alt"),
    "candidate": ("候选", "status alt"),
    "rollback": ("回滚版本", "status alt"),
}
REQUIRED_KEYS = ("id", "kind", "title", "subtitle", "summary", "main", "thumb", "status")

DARK_VARS = """
    color-scheme: dark;
    --bg: #0d1016;
    --bg-glow: #151c28;
    --header: rgba(13, 16, 22, .84);
    --card: #151a24;
    --card-hover: #181e2a;
    --line: rgba(255, 255, 255, .09);
    --line-strong: rgba(255, 255, 255, .18);
    --text: #eef2f8;
    --muted: #a7b1c1;
    --accent: #a78bfa;
    --accent-ink: #c4b5fd;
    --link: #b3a0f5;
    --stage: #0b0f17;
    --check: rgba(255, 255, 255, .04);
    --chip: #1d2431;
    --chip-line: rgba(255, 255, 255, .12);
    --chip-active-bg: #e8eef7;
    --chip-active-text: #0d1016;
    --pill-bg: rgba(167, 139, 250, .14);
    --pill-text: #b3a0f5;
    --shadow: 0 18px 44px rgba(0, 0, 0, .42);
    --shadow-soft: 0 8px 22px rgba(0, 0, 0, .28);
    --backdrop: rgba(2, 4, 8, .68);
"""

CSS = (
    r"""
:root {
  color-scheme: light;
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Songti SC", "STSong", "Noto Serif CJK SC", serif;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  --bg: #f6f2ea;
  --bg-glow: #fffaf1;
  --header: rgba(246, 242, 234, .86);
  --card: #fffdf8;
  --card-hover: #ffffff;
  --line: #e4dbcc;
  --line-strong: #cfc2ad;
  --text: #1d2329;
  --muted: #57524a;
  --accent: #6d3fd1;
  --accent-ink: #5a30b4;
  --link: #6436c9;
  --stage: #f0ebe1;
  --check: rgba(60, 45, 20, .045);
  --chip: #f4efe6;
  --chip-line: #ddd2c0;
  --chip-active-bg: #1f2a28;
  --chip-active-text: #f6faf7;
  --pill-bg: #f1eafc;
  --pill-text: #5a30b4;
  --shadow: 0 18px 42px rgba(70, 52, 24, .09);
  --shadow-soft: 0 8px 20px rgba(70, 52, 24, .06);
  --backdrop: rgba(28, 22, 12, .48);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {"""
    + DARK_VARS
    + r"""
  }
}
:root[data-theme="dark"] {"""
    + DARK_VARS
    + r"""
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: radial-gradient(1200px 520px at 50% -12%, var(--bg-glow), transparent 70%), var(--bg);
  color: var(--text);
  font-family: var(--sans);
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
  transition: background .25s ease, color .25s ease;
}
body.viewer-open { overflow: hidden; }
a { color: var(--link); text-decoration: none; }
a:hover { text-decoration: underline; }
button { font: inherit; color: inherit; }
.wrap { max-width: 1120px; margin: 0 auto; padding: 0 24px; }
.site-header {
  position: sticky; top: 0; z-index: 20;
  background: var(--header);
  backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--line);
}
.header-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; height: 58px; }
.brand {
  font-family: var(--serif); font-size: 16px; letter-spacing: .06em;
  color: var(--text); font-weight: 600; text-transform: uppercase;
}
.brand:hover { text-decoration: none; }
.header-tools { display: flex; align-items: center; gap: 10px; }
.edition { color: var(--muted); font-size: 12px; letter-spacing: .04em; }
.theme-toggle {
  border: 1px solid var(--line-strong); background: var(--card); color: var(--text);
  border-radius: 999px; padding: 6px 12px; font-size: 12px; cursor: pointer;
  transition: border-color .2s, background .2s;
}
.theme-toggle:hover { border-color: var(--accent); }
.hero { padding: 40px 0 26px; border-bottom: 1px solid var(--line); }
.hero-banner {
  margin: 0 0 16px; border: 1px solid var(--line); border-radius: 18px;
  overflow: hidden; box-shadow: var(--shadow-soft); background: var(--card);
}
.hero-banner img { display: block; width: 100%; height: auto; }
.hero-caption { margin: 0 0 16px; color: var(--muted); font-size: 13.5px; }
.section-nav { display: flex; flex-wrap: wrap; gap: 8px; }
.section-nav a {
  display: inline-flex; align-items: center; gap: 7px; padding: 6px 12px;
  border: 1px solid var(--line-strong); border-radius: 999px;
  font-size: 12.5px; color: var(--text); background: transparent;
}
.section-nav a:hover { text-decoration: none; border-color: var(--accent); color: var(--accent-ink); }
.section-nav .count { color: var(--muted); font-size: 11px; }
.collection { padding: 34px 0 8px; }
.collection + .collection { border-top: 1px solid var(--line); margin-top: 26px; }
.collection-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 12px; margin-bottom: 18px; }
.collection-head h2 {
  margin: 0; font-family: var(--serif); font-weight: 500;
  font-size: clamp(22px, 2.6vw, 28px); letter-spacing: -.01em;
}
.collection-en { color: var(--muted); font-size: 11px; letter-spacing: .12em; text-transform: uppercase; }
.collection-note { color: var(--muted); font-size: 12.5px; }
.collection-count { margin-left: auto; color: var(--muted); font-size: 12px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; }
.grid.single { grid-template-columns: 1fr; }
.grid.two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.card {
  background: var(--card); border: 1px solid var(--line); border-radius: 18px;
  overflow: hidden; display: flex; flex-direction: column;
  box-shadow: var(--shadow-soft);
  transition: transform .22s ease, box-shadow .22s ease, border-color .22s ease, background .22s ease;
}
.card:hover { transform: translateY(-2px); box-shadow: var(--shadow); border-color: var(--line-strong); background: var(--card-hover); }
.card.wide { display: grid; grid-template-columns: minmax(240px, 320px) 1fr; }
.media-col { padding: 16px 16px 0; min-width: 0; }
.card.wide .media-col { padding: 20px 0 20px 20px; }
.specimen {
  position: relative; height: 196px; border-radius: 14px; border: 1px solid var(--line);
  background: var(--stage);
  display: flex; align-items: center; justify-content: center;
  overflow: hidden; cursor: zoom-in;
}
.specimen.transparent {
  background: repeating-conic-gradient(var(--check) 0% 25%, transparent 0% 50%) 50% / 22px 22px, var(--stage);
}
.card.wide .specimen { height: 248px; }
.specimen:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.specimen img { max-width: 76%; max-height: 76%; object-fit: contain; display: block; border-radius: 22%; }
.preview-tabs { display: flex; gap: 6px; margin-top: 10px; }
.preview-tab {
  border: 1px solid var(--chip-line); background: var(--chip); color: var(--text);
  border-radius: 8px; padding: 3px 12px; font-size: 11.5px; line-height: 1.4;
  cursor: pointer; transition: background .15s, color .15s, border-color .15s;
}
.preview-tab:hover { border-color: var(--accent); }
.preview-tab.active { background: var(--chip-active-bg); color: var(--chip-active-text); border-color: var(--chip-active-bg); }
.zoom-hint {
  position: absolute; right: 10px; bottom: 10px; font-size: 10.5px; letter-spacing: .04em;
  color: var(--muted); background: var(--card); border: 1px solid var(--line);
  border-radius: 999px; padding: 2px 8px; opacity: .85;
}
.body { padding: 14px 16px 18px; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.card.wide .body { padding: 20px 22px 20px 20px; }
.meta-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.author { color: var(--muted); font-size: 12px; }
.status {
  font-size: 11px; font-weight: 600; border-radius: 999px; padding: 2px 9px;
  background: var(--pill-bg); color: var(--pill-text); border: 1px solid transparent;
}
.status.alt { background: var(--chip); color: var(--muted); border-color: var(--line); }
.card h3 { margin: 0; font-family: var(--serif); font-weight: 500; font-size: 21px; line-height: 1.25; }
.summary { margin: 0; color: var(--muted); font-size: 13.5px; }
.tags { display: flex; flex-wrap: wrap; gap: 6px; }
.tag { font-size: 10.5px; color: var(--pill-text); background: var(--pill-bg); border: 1px solid transparent; border-radius: 6px; padding: 2px 7px; }
.files { margin-top: 4px; border-top: 1px solid var(--line); padding-top: 10px; font-size: 12px; }
.files summary { cursor: pointer; color: var(--muted); font-size: 12px; outline: none; }
.files summary:hover { color: var(--accent-ink); }
.files ul { list-style: none; margin: 8px 0 0; padding: 0; display: flex; flex-direction: column; gap: 5px; }
.files li { display: flex; flex-wrap: wrap; gap: 2px 8px; align-items: baseline; }
.files .role { color: var(--muted); font-size: 11px; }
.files .dl { font-size: 10px; color: var(--muted); border: 1px solid var(--line); border-radius: 5px; padding: 0 4px; margin-left: 4px; }
footer { margin-top: 56px; border-top: 1px solid var(--line); color: var(--muted); font-size: 12px; padding: 22px 0 34px; text-align: center; }
footer p { margin: 4px auto; max-width: 760px; }
.viewer { position: fixed; inset: 0; z-index: 60; display: flex; align-items: center; justify-content: center; padding: 20px; }
.viewer[hidden] { display: none; }
.viewer-backdrop { position: absolute; inset: 0; background: var(--backdrop); backdrop-filter: blur(5px); -webkit-backdrop-filter: blur(5px); }
.viewer-panel {
  position: relative; z-index: 1; width: min(680px, 94vw); max-height: 92vh;
  background: var(--card); border: 1px solid var(--line-strong); border-radius: 20px;
  box-shadow: var(--shadow); padding: 18px 20px 20px; display: flex; flex-direction: column; gap: 14px;
}
.viewer-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.viewer-head .eyebrow { margin: 0 0 4px; font-size: 11px; letter-spacing: .18em; text-transform: uppercase; color: var(--accent); font-weight: 600; }
.viewer-head h3 { margin: 0; font-family: var(--serif); font-weight: 500; font-size: 22px; }
.viewer-close {
  border: 1px solid var(--line-strong); background: var(--chip); color: var(--text);
  width: 32px; height: 32px; border-radius: 50%; cursor: pointer; font-size: 14px; line-height: 1; flex: none;
}
.viewer-close:hover { border-color: var(--accent); }
.viewer-stage {
  min-height: 140px; max-height: 62vh; overflow: auto;
  border: 1px solid var(--line); border-radius: 14px;
  background: repeating-conic-gradient(var(--check) 0% 25%, transparent 0% 50%) 50% / 22px 22px, var(--stage);
  display: flex; align-items: center; justify-content: center; padding: 18px;
}
.viewer-stage img { flex: none; display: block; object-fit: contain; }
.viewer-foot { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.size-row { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.size-label { font-size: 11px; color: var(--muted); letter-spacing: .04em; margin-right: 2px; }
.size-btn {
  border: 1px solid var(--chip-line); background: var(--chip); color: var(--text);
  border-radius: 8px; padding: 3px 9px; font-size: 11.5px; line-height: 1.4;
  cursor: pointer; font-variant-numeric: tabular-nums;
  transition: background .15s, color .15s, border-color .15s;
}
.size-btn:hover { border-color: var(--accent); }
.size-btn.active { background: var(--chip-active-bg); color: var(--chip-active-text); border-color: var(--chip-active-bg); }
.viewer-note { margin: 0; color: var(--muted); font-size: 12px; }
@media (max-width: 760px) {
  .wrap { padding: 0 16px; }
  .brand { font-size: 13px; }
  .edition { display: none; }
  .hero { padding-top: 28px; }
  .card.wide { display: flex; }
  .card.wide .media-col { padding: 16px 16px 0; }
  .card.wide .specimen { height: 196px; }
  .card.wide .body { padding: 14px 16px 18px; }
  .grid, .grid.two { grid-template-columns: 1fr; }
  .collection-count { margin-left: 0; width: 100%; }
}
"""
)

THEME_HEAD_JS = r"""
<script>
(function () {
  try {
    var t = localStorage.getItem('avatar-lab-theme');
    if (t === 'dark' || t === 'light') document.documentElement.setAttribute('data-theme', t);
  } catch (e) {}
})();
</script>
"""

BODY_JS = r"""
<script>
(function () {
  var root = document.documentElement;
  var btn = document.getElementById('theme-toggle');
  var mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var labels = { auto: '◐ 跟随系统', light: '☀ 浅色', dark: '☾ 深色' };
  var order = ['auto', 'light', 'dark'];
  var params = new URLSearchParams(location.search);
  var forced = params.get('theme');
  function stored() {
    try { return localStorage.getItem('avatar-lab-theme') || 'auto'; } catch (e) { return 'auto'; }
  }
  function effective(mode) { return mode === 'auto' ? (mq && mq.matches ? 'dark' : 'light') : mode; }
  function apply(mode) {
    if (mode === 'light' || mode === 'dark') root.setAttribute('data-theme', mode);
    else root.removeAttribute('data-theme');
    if (btn) btn.textContent = labels[mode] + (mode === 'auto' ? ' · ' + (effective(mode) === 'dark' ? '深色' : '浅色') : '');
  }
  var current = stored();
  if (forced === 'light' || forced === 'dark') current = forced;
  apply(current);
  if (btn) {
    btn.addEventListener('click', function () {
      var base = (current === 'auto' || current === 'light' || current === 'dark') ? current : stored();
      var next = order[(order.indexOf(base) + 1) % order.length];
      current = next;
      try { localStorage.setItem('avatar-lab-theme', next); } catch (e) {}
      apply(next);
    });
  }
  if (mq) {
    var onChange = function () {
      if (stored() === 'auto' && !(forced === 'light' || forced === 'dark')) apply('auto');
    };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
    else if (mq.addListener) mq.addListener(onChange);
  }

  var viewer = document.getElementById('viewer');
  var vImg = document.getElementById('viewer-img');
  var vTitle = document.getElementById('viewer-title');
  var vNote = document.getElementById('viewer-note');
  var vStage = document.getElementById('viewer-stage');
  var notes = {
    32: '32px · 约等于侧栏小头像 / 聊天列表头像',
    64: '64px · 群图标上传尺寸 / 大号头像',
    128: '128px · 卡片缩略图 / 列表预览',
    512: '512px · 原始母版展示尺寸'
  };
  function setSize(size) {
    vImg.style.width = size + 'px';
    vImg.style.height = size + 'px';
    vImg.setAttribute('width', size);
    vImg.setAttribute('height', size);
    if (vNote) vNote.textContent = notes[size] || (size + 'px');
    document.querySelectorAll('#viewer-sizes [data-vsize]').forEach(function (b) {
      b.classList.toggle('active', Number(b.getAttribute('data-vsize')) === size);
    });
  }
  function openViewer(src, title, size) {
    if (!viewer || !src) return;
    vTitle.textContent = title || '';
    vImg.src = src;
    vImg.alt = title || '';
    setSize(size || 128);
    viewer.hidden = false;
    document.body.classList.add('viewer-open');
    if (vStage) { vStage.scrollTop = 0; vStage.scrollLeft = 0; }
    var closeBtn = viewer.querySelector('.viewer-close');
    if (closeBtn && closeBtn.focus) closeBtn.focus();
  }
  function closeViewer() {
    if (!viewer || viewer.hidden) return;
    viewer.hidden = true;
    document.body.classList.remove('viewer-open');
    vImg.removeAttribute('src');
  }
  document.querySelectorAll('.preview-tab').forEach(function (b) {
    b.addEventListener('click', function (ev) {
      ev.stopPropagation();
      var card = b.closest('.card');
      if (!card) return;
      var src = b.getAttribute('data-preview');
      card.setAttribute('data-src', src);
      var img = card.querySelector('.specimen img');
      if (img) img.src = src;
      card.querySelectorAll('.preview-tab').forEach(function (x) {
        x.classList.toggle('active', x === b);
      });
    });
  });
  document.querySelectorAll('.specimen').forEach(function (el) {
    el.addEventListener('click', function () {
      var card = el.closest('.card');
      if (card) openViewer(card.getAttribute('data-src'), card.getAttribute('data-title'), 128);
    });
    el.addEventListener('keydown', function (ev) {
      if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); el.click(); }
    });
  });
  document.querySelectorAll('#viewer-sizes [data-vsize]').forEach(function (b) {
    b.addEventListener('click', function () { setSize(Number(b.getAttribute('data-vsize'))); });
  });
  if (viewer) {
    viewer.querySelectorAll('[data-close]').forEach(function (el) { el.addEventListener('click', closeViewer); });
    document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape') closeViewer(); });
  }
})();
</script>
"""


def check_rel(folder: Path, rel_path: str, meta_path: Path) -> Path:
    """Resolve a meta.json path inside its item folder; reject escapes and links."""
    p = Path(rel_path)
    if p.is_absolute() or ".." in p.parts:
        raise SystemExit(f"{meta_path.relative_to(REPO_ROOT)}: path escapes item folder: {rel_path}")
    target = folder / rel_path
    if target.is_symlink():
        raise SystemExit(f"{meta_path.relative_to(REPO_ROOT)}: symlinks are not allowed: {rel_path}")
    return target


def load_items() -> list[dict]:
    items: list[dict] = []
    for kind, *_ in KINDS:
        root = GALLERY / kind
        if not root.is_dir():
            continue
        for meta_path in sorted(root.glob("*/meta.json")):
            folder = meta_path.parent
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            missing = [k for k in REQUIRED_KEYS if not meta.get(k)]
            if missing:
                raise SystemExit(f"{meta_path.relative_to(REPO_ROOT)}: missing {', '.join(missing)}")
            if meta["kind"] != kind:
                raise SystemExit(
                    f"{meta_path.relative_to(REPO_ROOT)}: kind is {meta['kind']!r}, expected {kind!r}")
            if meta["id"] != folder.name:
                raise SystemExit(
                    f"{meta_path.relative_to(REPO_ROOT)}: id {meta['id']!r} must match folder {folder.name!r}")
            for key in ("main", "thumb"):
                if not check_rel(folder, meta[key], meta_path).is_file():
                    raise SystemExit(
                        f"{meta_path.relative_to(REPO_ROOT)}: {key} image not found: {meta[key]}")
            previews = []
            for preview in meta.get("previews", []):
                if not check_rel(folder, preview["path"], meta_path).is_file():
                    raise SystemExit(
                        f"{meta_path.relative_to(REPO_ROOT)}: preview not found: {preview['path']}")
                previews.append(preview)
            variants = []
            for variant in meta.get("variants", []):
                if not check_rel(folder, variant["path"], meta_path).is_file():
                    raise SystemExit(
                        f"{meta_path.relative_to(REPO_ROOT)}: variant not found: {variant['path']}")
                variants.append(variant)
            frames = []
            for frame in meta.get("frames", []):
                if isinstance(frame, str):
                    frame = {"path": frame, "label": frame}
                if not check_rel(folder, frame["path"], meta_path).is_file():
                    raise SystemExit(
                        f"{meta_path.relative_to(REPO_ROOT)}: frames preview not found: {frame['path']}")
                frames.append(frame)
            artifacts = []
            for art in meta.get("artifacts", []):
                if isinstance(art, str):
                    art = {"path": art}
                target = check_rel(folder, art["path"], meta_path)
                if not target.exists():
                    raise SystemExit(
                        f"{meta_path.relative_to(REPO_ROOT)}: artifact not found: {art['path']}")
                art = {**art, "_is_file": target.is_file()}
                artifacts.append(art)
            item = dict(meta)
            item["folder"] = folder.name
            item["kind_dir"] = kind
            item["previews"] = previews
            item["variants"] = variants
            item["frames"] = frames
            item["artifacts"] = artifacts
            item["order"] = meta.get("order", 999)
            items.append(item)
    items.sort(key=lambda it: ([k for k, *_ in KINDS].index(it["kind_dir"]), it["order"], it["id"]))
    return items


def rel(kind_dir: str, folder: str, path: str) -> str:
    """Path from repo root."""
    return f"gallery/{kind_dir}/{folder}/{path}"


def status_of(item: dict) -> tuple[str, str]:
    return STATUS_LABELS.get(item["status"], (item["status"], "status alt"))


def e(text) -> str:
    return html.escape(str(text), quote=True)


def build_html(items: list[dict]) -> str:
    present = [k for k, *_ in KINDS if any(i["kind_dir"] == k for i in items)]
    nav = "".join(
        f'<a href="#{kind}">{label} <span class="count">{sum(1 for i in items if i["kind_dir"] == kind)}</span></a>'
        for kind, label, *_ in KINDS
        if kind in present)

    sections = []
    for kind, label, en_label, _, note in KINDS:
        group = [i for i in items if i["kind_dir"] == kind]
        if not group:
            continue
        cards = []
        for item in group:
            status_label, status_cls = status_of(item)
            main = rel(kind, item["folder"], item["main"])
            transparent = " transparent" if item.get("transparent") else ""
            tags = "".join(f'<span class="tag">{e(t)}</span>' for t in item.get("tags", [])[:2])
            files = []
            for art in item["artifacts"]:
                apath = rel(kind, item["folder"], art["path"])
                role = f'<span class="role">{e(art["role"])}</span>' if art.get("role") else ""
                dl = ' download' if art.get("_is_file") else ""
                hint = '<span class="dl">↓</span>' if art.get("_is_file") else ""
                files.append(f'<li><a href="{e(apath)}"{dl}>{e(art["path"])}</a>{hint}{role}</li>')
            files_html = (
                f'<details class="files"><summary>文件与下载 · {len(files)} 项</summary>'
                f'<ul>{"".join(files)}</ul></details>') if files else ""
            wide = " wide" if kind == "spotlights" else ""
            tabs_html = ""
            if len(item["previews"]) > 1:
                tabs = []
                for i, pv in enumerate(item["previews"]):
                    ppath = rel(kind, item["folder"], pv["path"])
                    active = " active" if i == 0 else ""
                    tabs.append(
                        f'<button type="button" class="preview-tab{active}" data-preview="{e(ppath)}">{e(pv.get("label", pv["path"]))}</button>')
                tabs_html = f'<div class="preview-tabs" role="group" aria-label="切换版本">{"".join(tabs)}</div>'
            cards.append(f"""
      <article class="card{wide}" id="{e(kind)}-{e(item['folder'])}" data-title="{e(item['title'])}" data-src="{e(main)}">
        <div class="media-col">
          <div class="specimen{transparent}" role="button" tabindex="0" aria-label="查看 {e(item['title'])} 原尺寸预览">
            <img src="{e(main)}" alt="{e(item['title'])}" loading="lazy">
            <span class="zoom-hint">点击看原尺寸</span>
          </div>
          {tabs_html}
        </div>
        <div class="body">
          <div class="meta-row"><span class="{status_cls}">{e(status_label)}</span><span class="author">{e(item.get('author', ''))}</span></div>
          <h3>{e(item['title'])}</h3>
          <p class="summary">{e(item['summary'])}</p>
          <div class="tags">{tags}</div>
          {files_html}
        </div>
      </article>""")
        grid_cls = "grid single" if kind == "spotlights" else ("grid two" if len(group) == 2 else "grid")
        sections.append(f"""
    <section class="collection" id="{kind}">
      <div class="collection-head">
        <h2>{label}</h2>
        <span class="collection-en">{en_label}</span>
        <span class="collection-note">{note}</span>
        <span class="collection-count">{len(group)} 件</span>
      </div>
      <div class="{grid_cls}">{''.join(cards)}
      </div>
    </section>""")

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agent Avatar Lab — 给你的 AI 一张脸</title>
<meta property="og:title" content="Agent Avatar Lab — 给你的 AI 一张脸，最好还会动">
<meta property="og:description" content="原创与改造的 AI Agent 头像、群图标和动图 Spotlight。">
<meta property="og:image" content="{BRAND_OG}">
<meta name="twitter:card" content="summary_large_image">
{THEME_HEAD_JS}
<style>{CSS}</style>
</head>
<body>
<header class="site-header">
  <div class="wrap header-row">
    <a class="brand" href="#top">Agent Avatar Lab</a>
    <div class="header-tools">
      <span class="edition">v0.3</span>
      <button id="theme-toggle" class="theme-toggle" type="button" aria-label="切换浅色/深色主题">◐ 跟随系统</button>
    </div>
  </div>
</header>
<main id="top" class="wrap">
  <section class="hero">
    <figure class="hero-banner"><img src="{BRAND_HERO}" alt="Agent Avatar Lab — Give your agents a face." loading="eager"></figure>
    <p class="hero-caption">{len(items)} 件馆藏 · GIF 直接播放 · 点开卡片看 32 – 512 px 的实际效果</p>
    <nav class="section-nav" aria-label="分区导航">{nav}</nav>
  </section>{''.join(sections)}
</main>
<footer class="wrap">
  <p>原创作品 CC BY 4.0 · 代码 MIT · 第三方标志与角色归原主，仅作演示（<a href="LICENSE-ARTWORKS.md">授权说明</a>）。</p>
  <p>Agent Avatar Lab · 由 <code>tools/make_gallery.py</code> 从 <code>gallery/*/meta.json</code> 生成。</p>
</footer>
<div id="viewer" class="viewer" hidden>
  <div class="viewer-backdrop" data-close></div>
  <div class="viewer-panel" role="dialog" aria-modal="true" aria-labelledby="viewer-title">
    <div class="viewer-head">
      <div>
        <p class="eyebrow">ACTUAL SIZE PREVIEW</p>
        <h3 id="viewer-title">原尺寸预览</h3>
      </div>
      <button type="button" class="viewer-close" data-close aria-label="关闭">✕</button>
    </div>
    <div class="viewer-stage" id="viewer-stage">
      <img id="viewer-img" alt="">
    </div>
    <div class="viewer-foot">
      <div class="size-row" id="viewer-sizes" role="group" aria-label="切换原尺寸">
        <span class="size-label">尺寸</span>
        <button type="button" class="size-btn" data-vsize="32">32</button>
        <button type="button" class="size-btn" data-vsize="64">64</button>
        <button type="button" class="size-btn" data-vsize="128">128</button>
        <button type="button" class="size-btn" data-vsize="512">512</button>
      </div>
      <p class="viewer-note" id="viewer-note"></p>
    </div>
  </div>
</div>
{BODY_JS}
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="verify gallery.html is up to date")
    ap.add_argument("--out-html", default=str(OUT_HTML))
    args = ap.parse_args()

    items = load_items()
    for asset in (BRAND_HERO, BRAND_OG):
        if not (REPO_ROOT / asset).is_file():
            raise SystemExit(f"missing brand asset: {asset}")
    html_text = build_html(items)

    html_out = Path(args.out_html)
    if args.check:
        if not html_out.is_file() or html_out.read_text(encoding="utf-8") != html_text:
            print("stale generated file: " +
                  (str(html_out.relative_to(REPO_ROOT)) if html_out.is_relative_to(REPO_ROOT) else str(html_out)))
            print("run: python3 tools/make_gallery.py")
            return 1
        print(f"gallery is up to date ({len(items)} items)")
        return 0

    html_out.parent.mkdir(parents=True, exist_ok=True)
    html_out.write_text(html_text, encoding="utf-8")
    for kind, label, *_ in KINDS:
        print(f"{label}: {sum(1 for i in items if i['kind_dir'] == kind)} items")
    print(f"wrote {html_out.name} ({len(html_text.encode('utf-8')) / 1024:.1f} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
