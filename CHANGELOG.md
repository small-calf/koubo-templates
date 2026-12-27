# 改动记录

## 0.1.0 — 2026-12-27

- 初版：T1 卡片讲解流、T2 重点轰炸流、T3 剧场流、T4 分屏讲解流、T5 极简字幕流
- 统一入口 `engine/koubo.py`：`doctor` / `model` / `init` / `transcribe` / `matte` / `plates` / `check` / `render` / `verify` / `run`
- `init` 生成内容模块骨架并自动切字幕分条；`run` 把转录、抠图、底片、自检、渲染、体检串成一条命令
- 转录支持三种来源：ElevenLabs Scribe（云端）、faster-whisper（本地）、导入已有词级 JSON
- 字体随仓库分发，跨平台；抠图模型改为首次使用时下载官方模型并校验
- 介绍页面 `docs/`（GitHub Pages 发布这个目录）
