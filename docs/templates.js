window.KOUBO_TEMPLATES = {
  "name": "口播剪辑模板库",
  "repo": "https://github.com/small-calf/koubo-templates",
  "updated": "2026-12-27",
  "canvas": "1080×1920 · 30fps · H.264",
  "prompt": "用 {repo} 里的「{name}」模板剪这条口播：视频在 {video}，文案在 {text}。",
  "templates": [
    {
      "id": "T1",
      "dir": "t1-card",
      "name": "卡片讲解流",
      "aliases": [
        "卡片讲解",
        "卡片流",
        "第一套",
        "第 1 套",
        "T1"
      ],
      "tagline": "人物缩在左下角，上方一张大卡片讲三行重点",
      "style": "人物半身缩在左下角（白描边），背景是原片去掉人物后的虚化暖调房间。上方一张大圆角卡片，正文最多三行，一行一个重点，讲到哪行出哪行；字幕夹在卡片和人物之间。",
      "best_for": [
        "清单、步骤、三个要点这类并列干货",
        "需要边听边记的教程和知识点",
        "口播里本来就有「第一、第二、第三」结构"
      ],
      "not_for": [
        "要点超过三条的内容",
        "靠情绪和故事撑起来的内容",
        "人物表情和动作是重点的内容"
      ],
      "needs": [
        "抠图",
        "底片"
      ],
      "speed": "50 秒口播约 20 分钟（抠图约 3 帧/秒，渲染约 2 帧/秒，纯 CPU）",
      "preview": "previews/t1-1.jpg",
      "gallery": [
        {
          "src": "previews/t1-1.jpg",
          "label": "真人画面"
        },
        {
          "src": "previews/t1-2.jpg",
          "label": "纯素材画面"
        },
        {
          "src": "previews/t1-3.jpg",
          "label": "开场：只有人和字幕"
        },
        {
          "src": "previews/t1-4.jpg",
          "label": "讲到哪行出哪行"
        }
      ],
      "spec": "templates/t1-card/TEMPLATE.md"
    },
    {
      "id": "T2",
      "dir": "t2-bomb",
      "name": "重点轰炸流",
      "aliases": [
        "重点轰炸",
        "轰炸流",
        "第二套",
        "第 2 套",
        "T2"
      ],
      "tagline": "中间一行全片最大的字幕，重点直接砸在脸上",
      "style": "人物在上半部分，背景压暗偏墨绿。中间一行全片最大的字幕，头顶两侧各两个关键字胶囊，下方留白区放讲解动画。节奏快，信息密度高。",
      "best_for": [
        "观点输出、避坑、纠错（「别再这样做了」）",
        "有明确结论和对比的内容",
        "想让人一眼抓住重点的短口播"
      ],
      "not_for": [
        "需要长句解释、细节很多的教程",
        "语气平、节奏慢的分享"
      ],
      "needs": [
        "抠图",
        "底片"
      ],
      "speed": "50 秒口播约 20 分钟（抠图约 3 帧/秒，渲染约 2 帧/秒，纯 CPU）",
      "preview": "previews/t2-1.jpg",
      "gallery": [
        {
          "src": "previews/t2-1.jpg",
          "label": "真人画面"
        },
        {
          "src": "previews/t2-2.jpg",
          "label": "纯素材画面"
        },
        {
          "src": "previews/t2-3.jpg",
          "label": "关键字 + 大字幕"
        },
        {
          "src": "previews/t2-4.jpg",
          "label": "讲解动画"
        }
      ],
      "spec": "templates/t2-bomb/TEMPLATE.md"
    },
    {
      "id": "T3",
      "dir": "t3-stage",
      "name": "剧场流",
      "aliases": [
        "剧场",
        "舞台流",
        "第三套",
        "第 3 套",
        "T3"
      ],
      "tagline": "深色舞台加一束暖光，右侧面板跟着讲解逐行出现",
      "style": "深色舞台，身后一束暖光，人物只占画面三分之一。右侧一块深色面板，内容跟着讲解一行一行出现；字幕压在最底下。安静、克制。",
      "best_for": [
        "深度讲解、拆解、逻辑推演",
        "一个人把一件事讲透的长口播",
        "想把语气放慢的内容"
      ],
      "not_for": [
        "轻松日常、vlog 感的口播",
        "需要热闹气氛的内容"
      ],
      "needs": [
        "抠图"
      ],
      "speed": "50 秒口播约 20 分钟（抠图约 3 帧/秒，渲染约 2 帧/秒，纯 CPU）",
      "preview": "previews/t3-1.jpg",
      "gallery": [
        {
          "src": "previews/t3-1.jpg",
          "label": "真人画面"
        },
        {
          "src": "previews/t3-2.jpg",
          "label": "纯素材画面"
        },
        {
          "src": "previews/t3-3.jpg",
          "label": "面板逐行出现"
        },
        {
          "src": "previews/t3-4.jpg",
          "label": "开场"
        }
      ],
      "spec": "templates/t3-stage/TEMPLATE.md"
    },
    {
      "id": "T4",
      "dir": "t4-split",
      "name": "分屏讲解流",
      "aliases": [
        "分屏",
        "分屏讲解",
        "上下分屏",
        "第四套",
        "第 4 套",
        "T4"
      ],
      "tagline": "上面是原片窗口，下面是纸面要点，一段讲一个",
      "style": "纸白底，上方一个圆角窗口放原片（按脸的位置裁出上半身），字幕压在窗口底部。下方纸面一段一个要点：小标签、大标题、最多三行短句，说到哪行出哪行，讲完一段换下一段。",
      "best_for": [
        "有明确分段的口播（第一、第二、第三）",
        "教程、讲解、课程片段",
        "想让重点留在画面上、方便暂停截图的内容"
      ],
      "not_for": [
        "人物全身动作重要的内容（只露出上半身）",
        "没有分段、整条一口气讲完的内容",
        "想保留原片完整构图的内容"
      ],
      "needs": "",
      "speed": "50 秒口播约 2–3 分钟（不抠图）",
      "preview": "previews/t4-1.jpg",
      "gallery": [
        {
          "src": "previews/t4-1.jpg",
          "label": "真人画面"
        },
        {
          "src": "previews/t4-2.jpg",
          "label": "纯素材画面"
        },
        {
          "src": "previews/t4-3.jpg",
          "label": "换一段"
        },
        {
          "src": "previews/t4-4.jpg",
          "label": "开场：只有标题"
        }
      ],
      "spec": "templates/t4-split/TEMPLATE.md"
    },
    {
      "id": "T5",
      "dir": "t5-clean",
      "name": "极简字幕流",
      "aliases": [
        "极简",
        "纯净流",
        "字幕流",
        "第五套",
        "第 5 套",
        "T5"
      ],
      "tagline": "原片全屏不动，只加标题、重点词、高亮字幕和进度条",
      "style": "原片画面全屏保留，只加四样东西：左上标题、一次一个的重点词、说到关键词会变色的字幕、底部一条细进度条。不抠图、不做底片、不配音效。",
      "best_for": [
        "不想改动画面，只想让字幕更清楚",
        "机器弱、赶时间、或装不了抠图依赖",
        "人物和场景本身就好看的口播"
      ],
      "not_for": [
        "需要图示、对比表这类讲解动画的内容",
        "背景杂乱、想用模板遮一遮的视频"
      ],
      "needs": "",
      "speed": "50 秒口播约 2–3 分钟（不抠图）",
      "preview": "previews/t5-1.jpg",
      "gallery": [
        {
          "src": "previews/t5-1.jpg",
          "label": "真人画面"
        },
        {
          "src": "previews/t5-2.jpg",
          "label": "纯素材画面"
        },
        {
          "src": "previews/t5-3.jpg",
          "label": "重点词"
        },
        {
          "src": "previews/t5-4.jpg",
          "label": "字幕高亮"
        }
      ],
      "spec": "templates/t5-clean/TEMPLATE.md"
    },
    {
      "id": "T6",
      "dir": "t6-quote",
      "name": "金句大字流",
      "aliases": [
        "金句",
        "大字流",
        "金句大字",
        "第六套",
        "第 6 套",
        "T6"
      ],
      "tagline": "画面压暗，原话一个字一个字出现在下半屏",
      "style": "原片轻微虚化并压暗，一句一页：大字左对齐排在脸的下半屏，说到哪个字哪个字出现，高亮的几个字是黄色。左边一条橙色竖线，右上角是页码。字幕就是大字本身，不再另压一行。",
      "best_for": [
        "观点输出、金句、情绪和态度类的口播",
        "想让某一句话被记住的内容",
        "语速慢、句子短的口播"
      ],
      "not_for": [
        "信息密、需要边听边记的教程",
        "长句很多、每句都超过十六个字的内容"
      ],
      "needs": "",
      "speed": "50 秒口播约 2–3 分钟（不抠图）",
      "preview": "previews/t6-1.jpg",
      "gallery": [
        {
          "src": "previews/t6-1.jpg",
          "label": "真人画面"
        },
        {
          "src": "previews/t6-2.jpg",
          "label": "纯素材画面"
        },
        {
          "src": "previews/t6-3.jpg",
          "label": "逐字出现"
        },
        {
          "src": "previews/t6-4.jpg",
          "label": "开场第一页"
        }
      ],
      "spec": "templates/t6-quote/TEMPLATE.md"
    },
    {
      "id": "T7",
      "dir": "t7-chat",
      "name": "对话问答流",
      "aliases": [
        "对话",
        "问答",
        "聊天气泡",
        "第七套",
        "第 7 套",
        "T7"
      ],
      "tagline": "字幕变成聊天气泡：问题靠左，回答靠右",
      "style": "原片全屏，每条字幕是一个气泡：问题靠左（白底墨字，带一个「问」的小圆标），回答靠右（橙底白字）。新气泡从下面冒出来，旧气泡往上顶，超过三条就淡掉；问到下一个问题时清空重来。字幕就是气泡本身。",
      "best_for": [
        "答疑、粉丝提问、辟谣",
        "「很多人问我……」这类口播",
        "有问有答、节奏轻快的内容"
      ],
      "not_for": [
        "没有问答结构、整条平铺直叙的内容",
        "需要图示或对比表的内容"
      ],
      "needs": "",
      "speed": "50 秒口播约 2–3 分钟（不抠图）",
      "preview": "previews/t7-1.jpg",
      "gallery": [
        {
          "src": "previews/t7-1.jpg",
          "label": "真人画面"
        },
        {
          "src": "previews/t7-2.jpg",
          "label": "纯素材画面"
        },
        {
          "src": "previews/t7-3.jpg",
          "label": "问在左、答在右"
        },
        {
          "src": "previews/t7-4.jpg",
          "label": "换一个问题清空重来"
        }
      ],
      "spec": "templates/t7-chat/TEMPLATE.md"
    }
  ]
};
