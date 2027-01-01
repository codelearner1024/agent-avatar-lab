# 动手做一个

**先改参数。** 仓库里的 3D 头像都是一行命令生成的，需要 Python 3、numpy 和 Pillow：

```sh
python3 gallery/avatars/claude/render-cool-clawd.py me.png --theme peach   # 背景：sky / ice / peach / cream / dark
python3 gallery/avatars/claude/animate-cool-clawd.py me.gif                # 出动图
cd gallery/avatars/kiro && python3 make.py                                 # 3D 小幽灵，静态图和 GIF 一起出
```

**再自己画。** 只记一条：头像在侧栏只有 38 px，群图标只有 32 px，缩到这么小还认得出才算数。导出 512–2000 px、不超过 2 MB 的正方形 PNG；群图标另导一张正好 64×64 的。

**换到 Orca 里。** bot 头像用一行命令：

```sh
node tools/upload_orca_avatar.js me.png --bot-dir ~/.orca/bots/<bot> --dry-run   # 先检查
ELECTRON_RUN_AS_NODE=1 /Applications/Orca.app/Contents/MacOS/Orca \
  tools/upload_orca_avatar.js me.png --bot-dir ~/.orca/bots/<bot>                # 再上传，Orca 要开着
```

群图标只能在界面里换：点侧栏群组右边的「⋯」→ 编辑文件夹 → 图片，选那张 64×64 的。换上的图只存在这台电脑上。

**放进来。** 在 `gallery/<类别>/<名字>/` 里放作品和一张 128 px 预览图，写一个 `meta.json`（标题加一句话）和两三句的 `process.md`，然后跑 `python3 tools/check_avatars.py`，通过就能提 PR。
