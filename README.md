# 口播剪辑模板库

把一条口播视频交给 AI agent，说一句「用哪套模板」，就得到一条套好固定版式的竖屏成片。

5 套风格差异很大的模板，一套模板一种锁死的版式：技法包（转场节奏 / 动效文字 / 声音）是常量，agent 只填内容。成片 1080×1920、30fps、H.264，响度 -14 LUFS。

## 5 套模板

| 编号 | 名称 | 一句话 | 画面类型 | 适合 |
|---|---|---|---|---|
| T1 | 快剪热浪风 | 大字报卡点，社交快剪 | 人物全景（压字幕） | 观点输出、避坑、盘点类短口播 |
| T2 | 暖调纪实风 | 胶片暖色，留白呼吸 | 人物全景（压字幕） | 个人经历、复盘、访谈感的长口播 |
| T3 | 极简科技风 | 冷静专业，低动效深色底 | 小头像讲解画面（不压字幕） | 深度讲解、拆解、逻辑推演 |
| T4 | 清爽知识风 | 明亮商务，动效干净 | 小头像讲解画面（不压字幕） | 教程、课程片段、分段要点 |
| T5 | 手账亲和风 | 手写贴纸感，轻松可爱 | 小头像讲解画面（不压字幕） | 轻松日常、分享、vlog 感的口播 |

每套的风格、适合 / 不适合的场景在 `templates.json`；版式和字段规格在 `templates/<模板>/TEMPLATE.md`。
在线页面：https://small-calf.github.io/koubo-templates/ ，页面源码在 `docs/`。

## 快速开始

1. 准备一条口播视频（1080×1920、30fps、无烧录字幕的粗剪）和字幕文案。
2. 对你的 agent 说一句：

   > 用 https://github.com/small-calf/koubo-templates 里的「快剪热浪风」模板剪这条口播：视频在 D:\视频\口播.mp4，文案在 D:\视频\文案.txt。

   模板名写编号也行（"T1"）。
3. agent 会克隆仓库、查环境、词级转录、按模板填内容模块、自检、出版式拼图自查、渲染、成片体检，然后交付成片。

agent 侧完整的操作说明在 `AGENTS.md`。

## 自己动手跑

```powershell
$env:PYTHONUTF8='1'
python engine/koubo.py doctor                                   # 查环境
python engine/koubo.py init --template T1 --video 口播.mp4 --text 文案.txt --edit-dir edit
#   → 编辑 edit/content_口播.py，把画面文字换成这条视频的
python engine/koubo.py run --video 口播.mp4 --content edit/content_口播.py --edit-dir edit --all --static --sheet 1 --sheet-out edit/verify/all.jpg
python engine/koubo.py run --video 口播.mp4 --content edit/content_口播.py --edit-dir edit
#   → edit/final.mp4
```

`run` 把转录、自检、渲染、体检串成一条命令，已完成的步骤会跳过；加 `--sheet` 只出版式拼图。`python engine/koubo.py <命令> --help` 看每个命令的参数。

## 依赖

- Python 3.9+、ffmpeg（`ffmpeg` 和 `ffprobe` 都要在 PATH 里）
- `pip install -r requirements.txt`：numpy、Pillow
- 不需要抠图模型，也不需要 GPU
- 字体随仓库分发（`assets/fonts/`，SIL OFL）；音效由 numpy 现场合成，仓库里没有音频文件
- 转录（取每个字的时间）三种来源，自动选：有环境变量 `ELEVENLABS_API_KEY` 用云端 Scribe（需要 `requests`）；否则装 `faster-whisper` 本地转；已有词级转录 JSON 可以用 `--provider json --json <文件>` 导入

`python engine/koubo.py doctor` 会检查以上所有东西。

## 目录

```
AGENTS.md            给 agent 的入口：流程、路由表、硬规则
templates.json       5 套模板的注册表（页面和 agent 共用）
engine/              引擎：统一入口 koubo.py + 渲染 / 音频 / 自检 / 体检 + 5 套模板的版式
templates/<模板>/     每套模板的规格 TEMPLATE.md 和内容模块示例 content_example.py
assets/fonts/        字体（SIL OFL），附来源
docs/                介绍页面（静态；GitHub Pages 发布这个目录）
tools/               维护者用：从成片抽帧做页面预览图
guide/pitfalls.md    踩过的坑
```

## 许可

MIT（见 `LICENSE`）。字体是 SIL OFL 1.1，来源见 `assets/fonts/` 里的说明和各自的许可文件。

## 持续更新

改动记录见 `CHANGELOG.md`。
