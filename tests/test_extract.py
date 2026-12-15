"""The draft checker and the released cards use the same Markdown contract."""
import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from handoff.extract import check_draft, parse_body
from handoff.read import load

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "校读笔记　第一节。把段落逐段编号，然后圈出每段的主语。如果主语改变了，回看上一段。"
DRAFT = """# 先看段落主语

> 已有一节草稿，读者不知道后半段在写谁。

**来源**　测试编辑 · [校读笔记](https://example.org/example)

## 结构

**段落对读。** 对照相邻两段的主语，看看读者能不能跟上。

- 段落 → 逐段标出 → 主语（第一节 · `圈出每段的主语`）
- 主语 → 改变时回看 → 段落（第一节 · `回看上一段`）

## 做法

- 先给每一段编号，圈出主语。（第一节）

## 用于任务 P

**先试试**　指出第一次换主语的位置。

**注意**　只能检查可见的段落。

## 接着当前对话做

**这轮目标**　查一处指代

**接手材料**　相邻两段

**AI 先做**　标出主语，改一处指代不清的词。

**你来定**　是否保留原简称。

**怎样验收**　改稿不改变所指的对象。

**交回格式**　段号｜原句｜改句

**材料不足**　只有一段时只标主语。
"""


class ExtractionTests(unittest.TestCase):
    def test_textual_evidence_needs_no_diagram(self):
        raw = DRAFT.replace("段落 → 逐段标出 → 主语", "先标出每段的主语").replace("主语 → 改变时回看 → 段落", "主语改变后回头读")
        summary = check_draft(raw, SOURCE)["summary"]
        self.assertEqual(summary["relations"], [])
        self.assertEqual(summary["evidence"][1]["find"], "回看上一段")
        with self.assertRaises(ValueError):
            check_draft(raw, "圈出每段的主语")

    def test_draft_without_registration_or_score(self):
        draft = check_draft(DRAFT, SOURCE)
        self.assertEqual(draft["source"], {"credit": "测试编辑", "title": "校读笔记",
                                          "url": "https://example.org/example"})
        self.assertEqual((draft["name"], draft["task_id"]), ("先看段落主语", "P"))
        self.assertEqual(draft["summary"]["columns"], ["段号", "原句", "改句"])
        a, b = draft["summary"]["relations"]
        self.assertEqual((a["from"], a["to"]), (b["to"], b["from"]))
        self.assertEqual(draft["collaboration"]["decision"], "是否保留原简称。")
        self.assertNotIn("scope", draft)

    def test_reject_untraceable_and_generic_drafts(self):
        bad = [
            ("错引", DRAFT.replace("回看上一段", "重写下一章")),
            ("缺少做法位置", DRAFT.replace("（第一节）", "")),
            ("第二篇材料", DRAFT + "\n**来源**　其他 · [另一篇](https://example.org/two)"),
            ("缺少关系动词", DRAFT.replace("逐段标出", "相关")),
            ("同一对象", DRAFT.replace("逐段标出 → 主语", "逐段标出 → 段落")),
            ("缺失交付项", DRAFT.replace("段号｜原句", "段号｜")),
            ("重复字段", DRAFT + "\n**材料不足**　再问一遍"),
            ("未给处理办法", DRAFT.split("**材料不足**")[0]),
            ("不充分", "暂缓入卡　仅有书目"),
        ]
        for title, raw in bad:
            with self.subTest(title=title), self.assertRaises(ValueError):
                check_draft(raw, SOURCE)

    def test_cli_is_portable_and_does_not_write(self):
        with tempfile.TemporaryDirectory() as folder:
            name = Path(folder)
            (name/"卡.md").write_bytes(DRAFT.encode("utf-8-sig"))
            (name/"文章.txt").write_bytes(SOURCE.encode())
            cmd = [sys.executable, str(ROOT/"handoff/extract.py"), "卡.md", "文章.txt", "--json"]
            self.assertEqual(json.loads(subprocess.check_output(cmd, cwd=name)), check_draft(DRAFT, SOURCE))
            (name/"文章.txt").write_bytes("只有目录".encode())
            self.assertNotEqual(subprocess.run(cmd, cwd=name, capture_output=True).returncode, 0)
            self.assertEqual({p.name for p in name.iterdir()}, {"卡.md", "文章.txt"})

    def test_released_markdown_and_summary_agree(self):
        data = load()
        with (ROOT/"方法总索引.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                method = data["methods"][row["方法编号"]]
                raw = (ROOT/row["方法文件"]).read_text(encoding="utf-8-sig")
                with self.subTest(method=method["id"]):
                    summary = parse_body(raw, method["task_id"])["summary"]
                    self.assertEqual(summary, method["summary"])
                    self.assertEqual(row["交回格式"], "｜".join(summary["columns"]))
                    self.assertEqual(row["材料不足"], summary["if_missing"])
                    self.assertEqual(row["方法原理"], summary["principle"])
                    for edge in summary["relations"]:
                        self.assertTrue(all(edge.values()))
                        self.assertIn(edge["find"], method["structure_md"])

    def test_structure_keeps_support_alternatives_and_feedback(self):
        methods = load()["methods"]
        def edges(key):
            return methods[key]["summary"]["relations"]
        self.assertIn(("视觉证据", "支撑", "句子式标题"),
                      [(r["from"], r["label"], r["to"]) for r in edges("S2")])
        self.assertNotIn("一一对应", methods["S2"]["structure_md"])
        self.assertNotIn("一张图支持一个判断", methods["P2"]["structure_md"])
        self.assertEqual({r["to"] for r in edges("L2") if r["from"] == "原段落"}, {"段意", "论证作用"})
        self.assertEqual({r["to"] for r in edges("W6")}, {"天气结果", "错误提示"})
        self.assertIn(("集中起草", "材料准备"), [(r["from"], r["to"]) for r in edges("P6")])

    def test_shipped_markdown_sources_need_no_local_download(self):
        data = load()
        with ZipFile(ROOT/"vision-experience-0.5.1.zip") as z:
            for key, directory in [("S5", "presentation"), ("S6", "presentation"), ("P9", "paper-writing")]:
                with self.subTest(method=key):
                    draft = z.read(f"{directory}/dataset/methods/{key}.md").decode()
                    source = z.read(f"sources/open/{key}.md").decode()
                    card = check_draft(draft, source)
                    self.assertEqual(card["summary"], data["methods"][key]["summary"])
                    self.assertEqual(card["source"]["url"], data["methods"][key]["source"]["url"])

    def test_review_page_and_draft_tool_in_release(self):
        with ZipFile(ROOT/"vision-experience-0.5.1.zip") as z:
            page = z.read("方法提炼.html").decode()
            for path in ("docs/方法提炼指南.md", "docs/单篇提炼指令.md", "handoff/extract.py",
                         "sources/audit.py", "sources/人工定位.csv", "方法提炼.html"):
                self.assertIn(path, z.namelist())
            self.assertNotIn("@@", page)
            for key in load()["methods"].values():
                self.assertIn(key["summary"]["if_missing"], page)
            for row in json.loads(z.read("handoff/cases.json")):
                self.assertNotEqual(row["material"], row["variant"]["material"])
                self.assertIn(row["variant"]["label"], page)
                self.assertNotEqual(row["example"], row["variant"]["example"])
            self.assertNotIn("VisionHub-Studio-1.2-source(1).zip", z.namelist())


if __name__ == "__main__":
    unittest.main()
