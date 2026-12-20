"""Write locales/zh-CN/GLOSSARY.md, a readable table of glossary.json.

    python tools/glossary_doc.py
"""
import json
from pathlib import Path

LOCALE = Path(__file__).resolve().parents[1] / "locales" / "zh-CN"
TITLES = {
    "person": "人物与民族", "place": "地点", "creature": "怪物与种族", "item": "物品与装备", "skill": "技能",
    "combo": "连招", "effect": "状态与效果", "system": "系统用语", "lore": "背景概念",
}


def cell(s: str) -> str:
    return s.replace("|", "\\|")


entries = json.loads((LOCALE / "glossary.json").read_text(encoding="utf-8"))["entries"]
assert {e["category"] for e in entries} <= TITLES.keys()
out = ["# 名词表", "", f"共 {len(entries)} 条，由 `tools/glossary_doc.py` 从 [glossary.json](glossary.json) 生成。改译名请改 JSON，再重新生成本页。"]
for key, title in TITLES.items():
    rows = sorted((e for e in entries if e["category"] == key), key=lambda e: e["source"].lower())
    out += ["", f"## {title}（{len(rows)}）", "", "| 原文 | 译名 | 也可写作 | 备注 |", "|---|---|---|---|"]
    out += [f"| {cell(e['source'])} | {cell(e['preferred'])} | {cell('、'.join(e.get('allow', [])))} | {cell(e.get('note', ''))} |" for e in rows]
(LOCALE / "GLOSSARY.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
