# 口播剪辑模板库：给 agent 的说明

你在帮用户把一条口播视频剪成某一套模板的成片。照这个文件做；版式不要自由发挥——每套模板的版式是锁死的，画面文字跟着口播一句一句出现。

## 1. 先确认三件事（缺哪件就问用户，不要替用户决定）

- **口播视频**：1080×1920、30fps、无烧录字幕的粗剪成片。没有就问，不要自己粗剪。
- **字幕文案**：用户给的全文，一字不改（转录只用来取每个字的时间）。没有就问。
- **哪一套模板**：见下面的路由表。用户说了就按说的做，没说就问，不要替用户挑。

## 2. 模板路由表

| 用户可能这样说 | 模板 | 规格 | 抠图 |
|---|---|---|---|
| 卡片讲解流 / 卡片流 / 第一套 / T1 | T1 卡片讲解流 | `templates/t1-card/TEMPLATE.md` | 要 |
| 重点轰炸流 / 轰炸流 / 第二套 / T2 | T2 重点轰炸流 | `templates/t2-bomb/TEMPLATE.md` | 要 |
| 剧场流 / 舞台流 / 第三套 / T3 | T3 剧场流 | `templates/t3-stage/TEMPLATE.md` | 要 |
| 分屏讲解流 / 分屏 / 上下分屏 / 第四套 / T4 | T4 分屏讲解流 | `templates/t4-split/TEMPLATE.md` | 不要 |
| 极简字幕流 / 极简 / 字幕流 / 第五套 / T5 | T5 极简字幕流 | `templates/t5-clean/TEMPLATE.md` | 不要 |
| 金句大字流 / 金句 / 大字流 / 第六套 / T6 | T6 金句大字流 | `templates/t6-quote/TEMPLATE.md` | 不要 |
| 对话问答流 / 对话 / 问答 / 第七套 / T7 | T7 对话问答流 | `templates/t7-chat/TEMPLATE.md` | 不要 |

机器可读的同一份表在 `templates.json`（含每套的风格、适合 / 不适合的场景）。用户想先看看再选时，让他们打开 `docs/index.html`。

## 3. 环境

```bash
pip install -r requirements.txt          # numpy / Pillow / scipy
pip install onnxruntime                  # 只有 T1–T3 要
python engine/koubo.py doctor            # 全绿再往下
```

- 还需要 Python 3.9+ 和 ffmpeg（`ffmpeg`、`ffprobe` 都在 PATH 里）。
- 字体、音效仓库自带。抠图模型不放进仓库，T1–T3 第一次跑会自动下载（约 15 MB）。
- 转录（取每个字的时间）有三种来源，自动选：有环境变量 `ELEVENLABS_API_KEY` 就用云端 Scribe；否则用本地 faster-whisper（`pip install faster-whisper`，首次运行下载模型）；用户已经有词级转录 JSON 就 `--provider json --json <文件>`。
- 命令都是单行。Windows PowerShell 5.1 没有 `&&`，一条命令一行；路径带空格或中文用引号。

## 4. 流程

下面 `V` = 口播视频，`E` = 工作目录（放在视频旁边，例如 `<视频目录>/edit`），`C` = `E/content_<名字>.py`。

1. **生成内容模块骨架**
   `python engine/koubo.py init --template T5 --video V --text <文案.txt> --edit-dir E`
   生成 `C`，`USER_TEXT`（字幕全文）和 `SUB_CUES`（字幕分条）已经填好。

2. **填画面文字**。读那一套的 `TEMPLATE.md`，把 `C` 里 `T5 = {...}` 换成这条视频的内容：
   - 画面文字从文案里提炼，尽量用原文里的词；同一句话不要既放关键字又放讲解动画（观众会看两遍）。
   - 所有 cue 短语（`at` / `*_at`）必须是 `USER_TEXT` 里的连续几个字，可以带标点。
   - 文字太长就改短文字，不要改脚本里的版式常量。

3. **自检**
   `python engine/koubo.py check --content C --transcript E/transcripts/<视频名>.json`
   报 `!!` 是问题，改内容模块；报 `·` 是提示，自己判断。转录还没有就先跑 `python engine/koubo.py transcribe V --edit-dir E`（或者直接跑第 4 步，它会先转录）。

4. **出版式拼图，自己看**（必须做，不能跳过）
   - 完整版式（不管时间，所有元素都在）：
     `python engine/koubo.py run --video V --content C --edit-dir E --all --static --sheet 1 --sheet-out E/verify/all.jpg`
   - 按时间出元素：
     `python engine/koubo.py run --video V --content C --edit-dir E --sheet 2,8,15,30 --sheet-out E/verify/t.jpg`
   - 用读图工具看：人物有没有被文字压住、字幕有没有压脸、卡片 / 面板 / 便签有没有出框、关键字有没有出画。有问题改内容模块重出。
   - T1–T3 第一次跑这一步会先抠图（纯 CPU 约 3 帧/秒，50 秒口播约 8 分钟），放后台跑，等它结束。

5. **整条渲染 + 体检**
   `python engine/koubo.py run --video V --content C --edit-dir E`
   产出 `E/final.mp4`。已完成的步骤会跳过；任何一步不过会停下并说明原因，改完重跑同一条命令。

6. **交付**。交付消息里要有：成片路径、用了哪一套、画面上写了什么、自检和体检的结果、三个平台标题（抖音 / 小红书 / 视频号，从文案里提炼，不写进视频）。最后说明：播放是否正常只能由用户实测。

## 5. 硬规则

- 一套模板一条片。人物大小位置、卡片尺寸、字号、配色都是锁死的常量，不许改。
- 字幕文字以用户给的文案为准；转录里的错字不要带进成片。
- 自检报"字幕和转录对上的字不到八成"：说明 `USER_TEXT` 不是这条视频的全文，或者转录是另一条视频的。先核对，不要硬渲（时间会全错）。
- 原片取景和默认不一样（人物太小、头被切、肩膀没到画框边缘）时，调内容模块里的 `ROW0 / ROW1`。
- T4 的窗口按脸的位置裁上半身：抽一帧看脸，把脸中心的 y 填进 `focus_y`（不填默认 560）。
- 不要把用户的 API key 写进任何文件或命令。

## 6. 出错了

看 `guide/pitfalls.md`。还解决不了就把报错原文告诉用户，不要绕过自检或体检。

## 7. 维护者：加一套新模板

1. 写 `engine/tpl_tN.py`（继承 `tpl_base.TemplateBase`，或像 `tpl_t5.py` 那样独立实现 `render` / `schedule` / `sub_img`）。
2. 在 `engine/content.py` 的 `TEMPLATES` / `NAMES` 里注册，在 `engine/check.py` 的 `onscreen_texts` 里加一个分支。
3. `templates/tN-xxx/` 放 `TEMPLATE.md` 和 `content_example.py`。
4. `templates.json` 加一条（`gallery` 放页面示例图）；本文件的路由表和 README 加一行；`python docs/build.py` 重新生成页面数据。
5. 页面示例图用 `python tools/make_previews.py --spec <spec.json>` 从样片导出（格式见脚本开头的说明）。
