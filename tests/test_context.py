"""Public regression inputs enter the product only as real user text."""
import json
from pathlib import Path
import unittest

from visiontree.context import anchored, normalize, sanitize
from visiontree.library import candidate
from visiontree.method import requested_diagram
from visiontree.pipeline import discover

CASES = {x["id"]: x["context"] for x in json.loads(
    (Path(__file__).resolve().parents[1] / "dev/cases.json").read_text("utf-8"))}


def local(*texts, supplements=False):
    data = discover({"history": list(texts[:-1]), "context": texts[-1],
                     "include_supplements": supplements}, offline=True)
    return (data["method"] or {}).get("primary")


class ContextTest(unittest.TestCase):
    def test_exploration_excludes_result_routes(self):
        for key in ("paper-start", "paper-phrase", "paper-negative", "paper-review", "paper-notes", "paper-order"):
            with self.subTest(key=key):
                self.assertIsNone(local(CASES[key]))
        self.assertIsNone(candidate({"goal": "论文选题", "phase": "scope"},
                                    [sanitize(CASES["paper-negative"])])[0])

    def test_anchored_facts(self):
        msg = sanitize("目前没有数据和图表，只有零散笔记。")
        task = normalize({"goal": "撰写报告", "next": "研究", "phase": "explore",
                          "available": ["数据库权限", "只有零散笔记"], "missing": ["没有数据和图表"],
                          "queries": [{"angle": "method", "q": "compare research approaches"}]}, [msg])
        self.assertEqual(task["available"], ["只有零散笔记"])
        self.assertEqual(task["missing"], ["没有数据和图表"])
        self.assertNotIn("数据库权限", str(task))

    def test_consent_and_revocation(self):
        scope, consent = CASES["website-scope"], CASES["website-consent"]
        self.assertEqual(local(scope), "W2")
        self.assertEqual(local(consent), "W3")
        self.assertEqual(local(scope, consent), "W3")
        self.assertEqual(local(consent, scope), "W2")
        self.assertEqual(local(scope, "已经选定 v0。", "素材允许上传。", "也有公开发布权限。"), "W3")
        for correction in ("素材不能上传", "公开发布权限被撤销了", "不再用 v0", "只能给内部看"):
            with self.subTest(correction=correction):
                self.assertNotEqual(local(consent, correction), "W3")
        for words in ("如果我能用 v0，素材允许上传，也有公开发布权限呢？",
                      "这是客户原文：" + consent, "有人举例说“" + consent + "”", "我能用v0，能公开发布"):
            self.assertNotEqual(local(scope, words), "W3")

    def test_stale_tool_and_intentions_are_not_inventory(self):
        messages = [sanitize(CASES["website-scope"]), sanitize(CASES["website-consent"])]
        task = normalize({"goal": "建站", "next": "预览", "tool": "v0",
                          "available": ["三天内要上线", "能用 v0"], "missing": ["平台还没选"]}, messages)
        self.assertEqual(task["available"], ["能用 v0"])
        self.assertFalse(task["missing"])
        task = normalize({"goal": "建站", "next": "继续", "tool": "v0"}, messages + ["现在不用 v0。"])
        self.assertFalse(task["tool"])

    def test_anchor_normalizes_punctuation_but_rejects_new_claims(self):
        messages = [sanitize("甲方回复快，乙方信息完整。")]
        self.assertEqual(anchored("甲方回复快，乙方信息完整", messages), "甲方回复快,乙方信息完整")
        self.assertFalse(anchored("乙方回复快，甲方信息完整", messages))
        self.assertFalse(anchored("［已省略］", ["［已省略］"]))

    def test_human_review_gates(self):
        self.assertEqual(local(CASES["slides-conflict"]), "S2")
        self.assertIsNone(local(CASES["slides-partial"]))
        self.assertIsNone(local(CASES["slides-partial"], supplements=True))
        result = discover({"context": CASES["slides-partial"], "include_supplements": True}, offline=True)
        self.assertEqual(result["supplement"]["id"], "S7")
        self.assertIsNone(result["method"])

    def test_blank_unknown_and_disabled_library(self):
        result = discover({"context": CASES["missing-goal"]}, offline=True)
        self.assertEqual(result["status"], "needs_context")
        self.assertEqual(result["notice"].count("？"), 1)
        self.assertEqual(result["trace"]["searches"], [])
        for key in ("new-domain", "website-scope"):
            result = discover({"context": CASES[key]}, offline=True, library=False)
            self.assertEqual(result["status"], "model_unavailable")
            self.assertFalse(result["trace"]["library"]["enabled"])
            self.assertFalse(result["sources"])

    def test_incidental_web_reference_is_not_a_site_project(self):
        self.assertIsNone(local("我从网站下载了公开照片，想按人物与主题整理相册。"))
        self.assertIsNone(local("用单位官网的数据，给公开资料做一套分类索引。"))
        self.assertNotEqual(local(CASES["website-consent"], "不要再上传素材。"), "W3")
        self.assertEqual(local("需要搭个网站，先定建设范围。"), "W2")
        self.assertNotEqual(local(CASES["website-consent"], "之前的权限全被收回。"), "W3")

    def test_diagram_is_opt_in(self):
        for text in ("已经画好了流程图", "我有图表", "只核对图1", "不要关系图", "要继续做第二张截图"):
            self.assertFalse(requested_diagram(text), text)
        self.assertTrue(requested_diagram("请画流程图"))
        self.assertIn("diagram", discover({"context": CASES["website-scope"] + "再画个方法关系图"}, offline=True))
        self.assertNotIn("diagram", discover({"context": CASES["website-scope"]}, offline=True))
