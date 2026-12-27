#!/usr/bin/env python3
"""从 ../templates.json 生成 docs/templates.js。

用法（在任意目录都可以，路径按脚本位置算）：
    python docs/build.py

页面用 <script> 读 templates.js，所以用 file:// 直接打开也能拿到数据。
只用 Python 标准库，兼容 Python 3.9+。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import NoReturn

SITE = Path(__file__).resolve().parent
SOURCE = SITE.parent / "templates.json"
TARGET = SITE / "templates.js"

ROOT_FIELDS = ("name", "repo", "updated", "canvas", "prompt", "templates")
TEMPLATE_FIELDS = (
    "id", "dir", "name", "aliases", "tagline", "style",
    "best_for", "not_for", "needs", "speed", "preview", "spec",
)


def fail(message: str) -> NoReturn:
    sys.stderr.write("build.py: " + message + "\n")
    raise SystemExit(1)


def load() -> dict:
    if not SOURCE.is_file():
        fail("找不到 " + str(SOURCE))
    with SOURCE.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        fail("templates.json 顶层必须是对象")

    missing = [key for key in ROOT_FIELDS if key not in data]
    if missing:
        fail("templates.json 缺少字段：" + ", ".join(missing))

    templates = data["templates"]
    if not isinstance(templates, list) or not templates:
        fail("templates.json 的 templates 必须是非空数组")
    for index, tpl in enumerate(templates, 1):
        if not isinstance(tpl, dict):
            fail("第 %d 套模板必须是对象" % index)
        missing = [key for key in TEMPLATE_FIELDS if key not in tpl]
        if missing:
            fail("第 %d 套模板缺少字段：%s" % (index, ", ".join(missing)))
        # gallery 可省；给了就是一组 {src, label}，页面在主图下面放缩略图
        gallery = tpl.get("gallery", [])
        if not isinstance(gallery, list):
            fail("第 %d 套模板的 gallery 必须是数组" % index)
        for shot in gallery:
            if not isinstance(shot, dict) or not isinstance(shot.get("src"), str) or not shot["src"].strip():
                fail("第 %d 套模板的 gallery 每一项都要有 src" % index)
            if "label" in shot and not isinstance(shot["label"], str):
                fail("第 %d 套模板的 gallery 的 label 必须是字符串" % index)
    return data


def main() -> int:
    data = load()
    body = json.dumps(data, ensure_ascii=False, indent=2)
    # U+2028 / U+2029 在 JSON 里合法，但在旧版 JS 里是行结束符
    body = body.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    with TARGET.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("window.KOUBO_TEMPLATES = " + body + ";\n")
    print("已生成 %s（%d 套模板）" % (TARGET, len(data["templates"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())