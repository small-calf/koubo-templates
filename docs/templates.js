window.KOUBO_TEMPLATES = {
  "name": "口播剪辑模板库",
  "repo": "https://github.com/small-calf/koubo-templates",
  "updated": "2026-12-27",
  "canvas": "1080×1920 · 30fps · H.264 · -14 LUFS",
  "prompt": "用 {repo} 里的「{name}」模板剪这条口播：视频在 {video}，文案在 {text}。",
  "templates": [
    {
      "id": "T1",
      "dir": "t1-heat",
      "name": "快剪热浪风",
      "tagline": "大字报卡点，社交快剪",
      "color": "#F0997B",
      "frame": "人物全景",
      "map": [
        0.54,
        0.9
      ],
      "summary": "原片铺满画面，跳切配推近和白闪；开场大字报砸下来，字幕逐词弹出，说到关键词画面定格，压一个描边大字。",
      "for": [
        "观点输出、避坑、盘点类短口播",
        "有明确关键词、想逐个砸重点的内容",
        "节奏快、信息密度高的社交平台内容"
      ],
      "not_for": [
        "需要安静听完的长篇讲解",
        "语气慢、靠情绪和故事撑起来的内容",
        "要定格强调的重点超过 4 个的内容"
      ],
      "pack": {
        "rhythm": [
          "跳切",
          "punch in 放大",
          "白闪",
          "关键词定格（停一拍）"
        ],
        "motion": [
          "逐词弹出字幕",
          "白字黑边",
          "关键词变黄加下划线",
          "定格描边大字",
          "左上标签 + 底部进度条"
        ],
        "sound": [
          "whoosh",
          "pop",
          "impact",
          "BGM ducking"
        ]
      },
      "speed": "49 秒口播约 3 分钟（纯 CPU）",
      "previews": [
        "previews/t1-1.jpg",
        "previews/t1-2.jpg",
        "previews/t1-3.jpg",
        "previews/t1-4.jpg"
      ],
      "spec": "templates/t1-heat/TEMPLATE.md"
    },
    {
      "id": "T2",
      "dir": "t2-doc",
      "name": "暖调纪实风",
      "tagline": "胶片暖色，留白呼吸",
      "color": "#97C459",
      "frame": "人物全景",
      "map": [
        0.84,
        0.8
      ],
      "summary": "原片铺满画面，上下宽银幕黑边，整条慢推；不跳切，章节小字和人名条轻轻出现，结尾浮出一句宋体金句。",
      "for": [
        "个人经历、复盘、访谈感的长口播",
        "有章节（第一、第二、第三）、只想换小字的内容",
        "结尾有一句想让人记住的话"
      ],
      "not_for": [
        "靠快节奏和卡点抓人的内容",
        "需要图示、对比表这类讲解动画的内容",
        "没有章节、也没有一句想单独留住的结尾的内容"
      ],
      "pack": {
        "rhythm": [
          "不跳切（保留停顿）",
          "留白呼吸（章节之间只换小字）",
          "整条慢推 5%",
          "片尾淡出"
        ],
        "motion": [
          "宽银幕黑边",
          "章节小字",
          "人名条",
          "细字幕",
          "结尾宋体金句"
        ],
        "sound": [
          "环境音铺底",
          "静默留白（不配音效）"
        ]
      },
      "speed": "49 秒口播约 3 分钟（纯 CPU）",
      "previews": [
        "previews/t2-1.jpg",
        "previews/t2-2.jpg",
        "previews/t2-3.jpg",
        "previews/t2-4.jpg"
      ],
      "spec": "templates/t2-doc/TEMPLATE.md"
    },
    {
      "id": "T3",
      "dir": "t3-tech",
      "name": "极简科技风",
      "tagline": "冷静专业，低动效深色底",
      "color": "#85B7EB",
      "frame": "小头像讲解画面",
      "map": [
        0.16,
        0.77
      ],
      "summary": "深色渐变底加淡网格，左上小标和大标题；数据行讲到哪行出哪行、当前行高亮；左下小头像配声波，底部一条细进度线。",
      "for": [
        "深度讲解、拆解、逻辑推演",
        "有编号的要点（最多 4 行）加一句收尾结论的内容",
        "数据、参数、术语多的专业内容"
      ],
      "not_for": [
        "轻松日常、vlog 感的口播",
        "要点超过 4 条的内容",
        "靠表情和动作撑起来的内容（人物只在小头像里）"
      ],
      "pack": {
        "rhythm": [
          "硬切（收尾时数据行直接退场）",
          "淡入（0.4 秒）",
          "低动效（没有弹跳、没有缩放）"
        ],
        "motion": [
          "标题 + 序号数据行",
          "当前行高亮（其余变暗）",
          "头像 + 声波",
          "细进度线"
        ],
        "sound": [
          "tick",
          "click"
        ]
      },
      "speed": "49 秒口播约 3 分钟（纯 CPU）",
      "previews": [
        "previews/t3-1.jpg",
        "previews/t3-2.jpg",
        "previews/t3-3.jpg",
        "previews/t3-4.jpg"
      ],
      "spec": "templates/t3-tech/TEMPLATE.md"
    },
    {
      "id": "T4",
      "dir": "t4-clean",
      "name": "清爽知识风",
      "tagline": "明亮商务，动效干净",
      "color": "#5DCAA5",
      "frame": "小头像讲解画面",
      "map": [
        0.38,
        0.44
      ],
      "summary": "亮底青绿强调；每条要点先来一张圆形划像的章节卡，再缩回成序号圆点；要点列表擦除出现、讲完打勾，右上是分段进度。",
      "for": [
        "教程、课程片段、知识点讲解",
        "有明确分段的并列要点（最多 4 条）",
        "想让重点留在画面上、方便暂停截图的内容"
      ],
      "not_for": [
        "人物全身动作或表情是重点的内容（只露小头像）",
        "要点超过 4 条的内容",
        "需要长句解释、细节很多的内容"
      ],
      "pack": {
        "rhythm": [
          "圆形划像（每条要点一张章节卡，再缩回成序号圆点）",
          "淡入",
          "结论条滑入"
        ],
        "motion": [
          "要点列表擦除揭示",
          "打勾（讲完一条勾一条）",
          "分段进度",
          "序号圆点"
        ],
        "sound": [
          "chime",
          "tick",
          "click"
        ]
      },
      "speed": "49 秒口播约 3 分钟（纯 CPU）",
      "previews": [
        "previews/t4-1.jpg",
        "previews/t4-2.jpg",
        "previews/t4-3.jpg",
        "previews/t4-4.jpg"
      ],
      "spec": "templates/t4-clean/TEMPLATE.md"
    },
    {
      "id": "T5",
      "dir": "t5-journal",
      "name": "手账亲和风",
      "tagline": "手写贴纸感，轻松可爱",
      "color": "#EF9F27",
      "frame": "小头像讲解画面",
      "map": [
        0.86,
        0.3
      ],
      "summary": "米色点阵纸，站酷快乐体标题加波浪线，龙藏体便签贴着纸胶带一张张弹出来，印章盖下；换主题时整页往左推走。",
      "for": [
        "轻松日常、分享、种草、vlog 感的口播",
        "有主题分段（一页一个主题）的内容",
        "每页 3 张以内便签就能说完的内容"
      ],
      "not_for": [
        "严肃、正式、偏商务的内容",
        "需要精确数据、图表的内容",
        "每页要点超过 3 条的内容"
      ],
      "pack": {
        "rhythm": [
          "整页滑动（上一页往左推走）",
          "便签弹出",
          "印章盖下"
        ],
        "motion": [
          "站酷快乐体标题 + 波浪线",
          "龙藏体便签 + 纸胶带",
          "贴纸",
          "印章"
        ],
        "sound": [
          "pop",
          "纸张翻动",
          "盖章音"
        ]
      },
      "speed": "49 秒口播约 3 分钟（纯 CPU）",
      "previews": [
        "previews/t5-1.jpg",
        "previews/t5-2.jpg",
        "previews/t5-3.jpg",
        "previews/t5-4.jpg"
      ],
      "spec": "templates/t5-journal/TEMPLATE.md"
    }
  ]
};
