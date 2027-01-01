# Brand assets

Cover images generated only from works kept in the gallery:

| File | Use |
| --- | --- |
| `hero-banner-1600x420.png` | README / gallery hero banner |
| `og-image-1280x630.png` | Social / OG image (`og:image` in `gallery.html`) |
| `group-photo-1536x768.png` | Group photo (four works + the fingertip-spark group icon) |

**Inputs** (all inside this repo, no local paths):
`gallery/avatars/kiro/avatar.png` (3D 小幽灵), `gallery/avatars/claude/avatar.png` (Cool Clawd), `gallery/spotlights/deepseek-whale/frames/frame_000.png` (DeepSeek 鲸鱼), `gallery/group-icons/twin-orcas/group-icon.png` (双生虎鲸), `gallery/group-icons/spark-five/group-icon-transparent.png` (指尖火花透明版).

**Reproduce**: `python3 assets/brand/make.py` (Pillow; writes next to this script, `--out-dir` optional; macOS system fonts are used when available, otherwise Pillow's default font).

**Trademark note**: these cover images combine the DeepSeek whale (trademark demo), Claude Clawd (Anthropic character fan work) and the spark-five marks — the composites are demonstration-only and **not** CC-BY; `make.py` is MIT. The kiro ghost and twin-orcas components remain CC-BY-4.0 originals. See [`LICENSE-ARTWORKS.md`](../../LICENSE-ARTWORKS.md).
