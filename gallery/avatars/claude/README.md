# Cool Clawd

> Clawd 是 Claude Code 的吉祥物，形象归 Anthropic 所有。这里是粉丝创作。

![Cool Clawd 动图](cool-clawd-anim-512.gif)

把 Claude Code 启动画面里的像素小怪 Clawd 做成戴 Deal With It 墨镜的 3D 手办。动图里它会推起墨镜眨个眼，再"啪"地戴回去。渲染只用 numpy，不需要 Blender。

![从像素版到 3D 版](evolution.png)

```bash
python3 gallery/avatars/claude/render-cool-clawd.py out.png            # 当前头像：天蓝背景，1024 px
python3 gallery/avatars/claude/animate-cool-clawd.py out.gif           # 动图：512 px，48 帧，约 3 秒一循环
python3 gallery/avatars/claude/render-cool-clawd.py out.png --theme dark --dist 48   # 暗色主题
```

依赖：Python 3、numpy、Pillow。上传到 Orca 用 `upload-avatar.js`（通用版见 `tools/upload_orca_avatar.js`）；可选侧栏对比脚本 `sidebar-composite.py`。
