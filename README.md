# 口播剪辑模板库

把一条口播视频交给 AI agent，说一句"用哪套模板"，就得到一条套好模板的竖屏成片。

7 套模板，一套模板一种固定版式：人物放进固定位置，画面文字跟着口播一句一句出现。成片 1080×1920、30fps、H.264。

## 7 套模板

| 编号 | 模板 | 一句话 | 适合 | 抠图 | 50 秒口播耗时 |
|---|---|---|---|---|---|
| T1 | 卡片讲解流 | 人物缩在左下角，上方一张大卡片讲三行重点 | 清单、步骤、三个要点 | 要 | 约 20 分钟 |
| T2 | 重点轰炸流 | 中间一行全片最大的字幕，重点直接砸在脸上 | 观点输出、避坑、对比 | 要 | 约 20 分钟 |
| T3 | 剧场流 | 深色舞台加一束暖光，右侧面板跟着讲解逐行出现 | 深度讲解、拆解 | 要 | 约 20 分钟 |
| T4 | 分屏讲解流 | 上面是原片窗口，下面是纸面要点，一段讲一个 | 教程、讲解、有分段的内容 | 不要 | 约 2–3 分钟 |
| T5 | 极简字幕流 | 原片全屏不动，只加标题、重点词、高亮字幕和进度条 | 不想改画面、赶时间 | 不要 | 约 2–3 分钟 |
| T6 | 金句大字流 | 画面压暗，原话一个字一个字出现在下半屏 | 观点输出、金句、态度 | 不要 | 约 2–3 分钟 |
| T7 | 对话问答流 | 字幕变成聊天气泡：问题靠左，回答靠右 | 答疑、粉丝提问、辟谣 | 不要 | 约 2–3 分钟 |

每套的风格、适合 / 不适合的场景在 `templates.json`；版式和字段规格在 `templates/<模板>/TEMPLATE.md`。
在线页面：https://small-calf.github.io/koubo-templates/ ，页面源码在 `docs/`；页面上的示例图由 `tools/make_previews.py` 从样片导出。

## 怎么用

1. 准备一条口播视频（1080×1920、30fps、无烧录字幕的粗剪）和字幕文案。
2. 对你的 agent 说一句：

   > 用 https://github.com/small-calf/koubo-templates 里的「卡片讲解流」模板剪这条口播：视频在 D:\视频\口播.mp4，文案在 D:\视频\文案.txt。

   模板名写别名也行（"卡片流""第一套""T1"）。
3. agent 会克隆仓库、检查环境、词级转录、按模板提炼画面文字、自检、出版式拼图自查、渲染、成片体检，然后交付成片，并列出画面上写了什么和三个平台标题。

agent 侧完整的操作说明在 `AGENTS.md`。

## 环境要求

- Python 3.9+、ffmpeg（`ffmpeg` 和 `ffprobe` 都要在 PATH 里）
- `pip install -r requirements.txt`
- T1 / T2 / T3 另装 `onnxruntime`；第一次抠图会自动下载约 15 MB 的模型，纯 CPU 约 3 帧/秒
- 转录：有 `ELEVENLABS_API_KEY` 用云端 Scribe；否则装 `faster-whisper` 本地转；已有词级转录 JSON 可以直接导入

`python engine/koubo.py doctor` 会检查以上所有东西。

## 自己动手跑

```bash
python engine/koubo.py doctor                                   # 查环境
python engine/koubo.py init --template T5 --video 口播.mp4 --text 文案.txt --edit-dir edit
#   → 编辑 edit/content_口播.py，把画面文字换成这条视频的
python engine/koubo.py run --video 口播.mp4 --content edit/content_口播.py --edit-dir edit --all --static --sheet 1 --sheet-out edit/verify/all.jpg
python engine/koubo.py run --video 口播.mp4 --content edit/content_口播.py --edit-dir edit
#   → edit/final.mp4
```

`run` 把转录、抠图、底片、自检、渲染、体检串成一条命令，已完成的步骤会跳过。`koubo.py <命令> --help` 看每个命令的参数。

## 目录

```
AGENTS.md            给 agent 的入口：路由表、流程、硬规则
templates.json       7 套模板的注册表（页面和 agent 共用）
engine/              引擎：统一入口 koubo.py + 各步骤脚本 + 7 套模板的版式
templates/<模板>/     每套模板的规格 TEMPLATE.md 和内容模块示例
assets/              字体（SIL OFL）、音效（CC0），附来源
docs/                介绍页面（静态；GitHub Pages 发布这个目录）
tools/               维护者用：把样片导出成页面示例图
guide/pitfalls.md    踩过的坑
```

## 许可

见 `LICENSE` 和 `assets/` 里的来源说明。抠图模型（Robust Video Matting，GPL-3.0）不放进仓库，用到时现下载，只在本地推理。

## 持续更新

改动记录见 `CHANGELOG.md`。
