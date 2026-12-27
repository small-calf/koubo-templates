# 口播剪辑模板库：给 agent 的说明

你在帮用户把一条口播视频剪成某一套固定版式的竖屏成片。照这个文件做。版式不要自由发挥：每套模板的技法包和版式是锁死的常量，你只填内容。

## 1. 先确认三件事（缺哪件就问用户，不要替用户决定）

- **口播视频**：1080×1920、30fps、无烧录字幕的粗剪成片。没有就问，不要自己粗剪。
- **字幕文案**：用户给的全文，一字不改（转录只用来取每个字的时间）。没有就问。
- **哪一套模板**：见下面的路由表。用户说了就按说的做，没说就问；可以按路由提示给一个建议，但不要不问就开跑。

## 2. 模板路由表

| 用户可能这样说 | 模板 | 画面 | 字幕 | 规格 |
|---|---|---|---|---|
| 快剪热浪风 / 热浪 / 大字报 / 第一套 / T1 | T1 快剪热浪风 | 人物全景 | 压字幕 | `templates/t1-heat/TEMPLATE.md` |
| 暖调纪实风 / 纪实 / 暖调 / 第二套 / T2 | T2 暖调纪实风 | 人物全景 | 压字幕 | `templates/t2-doc/TEMPLATE.md` |
| 极简科技风 / 科技 / 第三套 / T3 | T3 极简科技风 | 小头像讲解画面 | 不压字幕 | `templates/t3-tech/TEMPLATE.md` |
| 清爽知识风 / 清爽 / 知识 / 第四套 / T4 | T4 清爽知识风 | 小头像讲解画面 | 不压字幕 | `templates/t4-clean/TEMPLATE.md` |
| 手账亲和风 / 手账 / 第五套 / T5 | T5 手账亲和风 | 小头像讲解画面 | 不压字幕 | `templates/t5-journal/TEMPLATE.md` |

机器可读的同一份表在 `templates.json`（含每套的色点、定位、适合 / 不适合、技法包）。用户想先看看再选时，让他们打开 `docs/index.html`。

按内容给建议：观点输出、避坑、盘点 → T1；个人经历、复盘、访谈感 → T2；深度拆解、数据术语多 → T3；教程、分段要点 → T4；轻松日常、分享 → T5。

## 3. 流程

下面 `V` = 口播视频，`E` = 工作目录（放在视频旁边，例如 `<视频目录>/edit`），`C` = `E/content_<名字>.py`。

1. **查环境**：`python engine/koubo.py doctor`。报 `!!` 先解决（ffmpeg / ffprobe 不在 PATH、缺 numpy / Pillow、缺字体）。
2. **生成内容模块骨架**：`python engine/koubo.py init --template T1 --video V --text <文案.txt> --edit-dir E`，生成 `C`，`USER_TEXT`（字幕全文）和 `SUB_CUES`（字幕分条）已经填好。同名文件已存在时不会覆盖。
3. **填内容模块**：读那一套的 `TEMPLATE.md`，把 `C` 里 `T1 = {...}` 换成这条视频的内容。字段、必填、上限都在 `TEMPLATE.md` 里。
4. **出版式拼图，自己看**（必须做，不能跳过）：
   - 完整版式（不管时间，所有元素都在）：`python engine/koubo.py run --video V --content C --edit-dir E --all --static --sheet 1 --sheet-out E/verify/all.jpg`
   - 按时间出元素：`python engine/koubo.py run --video V --content C --edit-dir E --sheet 2,8,15,30 --sheet-out E/verify/t.jpg`
   - 用读图工具看：文字有没有出框、字幕有没有压脸（T1 / T2）、头顶卡片有没有压到头发（T1 / T2）、小头像有没有裁到脸（T3–T5）、大字有没有压住主体。有问题改内容模块重出。
   - `run` 会先转录（没有转录时）再自检；自检不过会停下并说明原因。
5. **整条渲染 + 体检**：`python engine/koubo.py run --video V --content C --edit-dir E`，产出 `E/final.mp4`。已完成的步骤会跳过；任何一步不过会停下，改完重跑同一条命令。
6. **交付**。交付消息里要有：成片路径、用了哪一套、画面上写了什么、自检和体检的结果。最后说明：播放是否正常只能由用户实测。

## 4. 硬规则

- **不改版式常量**：`engine/` 里的位置、字号、时长、颜色都是锁死的；文字太长就改短文字。
- **每屏一个焦点**：同一句话不要既放关键字又放另一处讲解文字（自检会提示「画面文字重复」）。
- **内容文字用原文**：大字报 / 定格 / 金句 / 数据行 / 要点 / 便签 / 注释 / 收尾用文案原文里的连续几个字；标签类（小标签 / 小标 / 标题 / 人名 / 身份 / 印章）不要求出自文案。
- **cue 必须是原文子串且尽量唯一**：所有 `at` / `*_at` 必须是 `USER_TEXT` 里的连续几个字；引擎取第一次出现，同一句话出现多次时把前面的字带上。
- **取景参数按视频改**：T1 / T2 改 `FACE`（推近对准的位置），T3–T5 改 `AVATAR`（小头像取景：中心 x、中心 y、边长）。先抽一帧看脸在哪再填；边长要装得下整个头（头发顶到下巴），人要在圆中间。
- **T2 的人名要问用户**：示例里的 `name` / `role` 是占位符（「你的名字」「你的身份」）。
- **字幕文字以用户给的文案为准**：转录里的错字不要带进成片。
- **自检报「字幕和转录对上的字不到八成」**：说明 `USER_TEXT` 不是这条视频的全文，或者转录是另一条视频的。先核对，不要硬渲。
- **T3–T5 不压字幕**：内容全在画面文字里，不要再提「加字幕」。
- **不要把用户的 API key 写进任何文件或命令。**

## 5. 常用命令

| 目的 | 命令 |
|---|---|
| 查环境 | `python engine/koubo.py doctor` |
| 生成内容模块骨架 | `python engine/koubo.py init --template T1 --video V --text 文案.txt --edit-dir E` |
| 词级转录 | `python engine/koubo.py transcribe V --edit-dir E [--provider auto\|elevenlabs\|whisper\|json] [--json 文件]` |
| 只自检 | `python engine/koubo.py check --content C --transcript E/transcripts/<视频名>.json [--base V]` |
| 只看时间表（不出图） | `python engine/koubo.py render --content C --base V --transcript <json> --dump` |
| 按时间出拼图 | `python engine/koubo.py run --video V --content C --edit-dir E --sheet 2,8,15 --sheet-out E/verify/t.jpg` |
| 完整版式拼图 | `python engine/koubo.py run --video V --content C --edit-dir E --all --static --sheet 1 --sheet-out E/verify/all.jpg` |
| 放大看小字 | `python engine/koubo.py render --content C --base V --transcript <json> --sheet 2,8 --sheet-out E/verify/crop.jpg --crop 0,1200,1080,1920` |
| 只渲染一段（预览） | `python engine/koubo.py render --content C --base V --transcript <json> --start 10 --limit 8 --out E/part.mp4` |
| 出成片 + 体检 | `python engine/koubo.py run --video V --content C --edit-dir E` |
| 只体检 | `python engine/koubo.py verify E/final.mp4` |
| 试听音效 | `python engine/sfx.py <输出目录>` |

`python engine/koubo.py <命令> --help` 看每个命令的全部参数。`run --sheet` 必须配 `--sheet-out`。

## 6. PowerShell 注意事项

- PowerShell 5.1 没有 `&&`：一条命令一行，不要用 `&&` 串联。
- 先设 `$env:PYTHONUTF8='1'` 再跑命令：控制台里的中文提示和报错才不会乱码（文件本身是 UTF-8）。
- 路径带空格或中文一律用引号。
- 整条渲染和体检放后台跑；先用 `--sheet` 看版式。

## 7. 出错了

看 `guide/pitfalls.md`。还解决不了就把报错原文告诉用户，不要绕过自检或体检。
