"""The readable routes, original evidence and executable references stay connected."""
import copy
import json
import re
import unittest
from pathlib import Path
from zipfile import ZipFile

from handoff.release import ARCHIVE

from handoff.paper import compile_paper
from handoff.read import load

ROOT = Path(__file__).resolve().parents[1]


class PaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = load()
        cls.paper = cls.db["paper"]
        cls.routes = cls.paper["routes"]
        cls.refs = cls.paper["references"]

    def test_routes_have_editorial_basis_and_worked_cases(self):
        self.assertEqual(self.paper, compile_paper(self.db["methods"]))
        self.assertEqual({k: list(v["basis"]) for k, v in self.routes.items()}, {
            "argument": ["P2", "P7", "P12"], "notes": ["P4", "P11"],
            "figures": ["P1", "P10"], "feedback": ["P5"]})
        for key, route in self.routes.items():
            with self.subTest(route=key):
                self.assertIn("团队整理", route["credit"])
                self.assertIn("模拟材料", route["credit"])
                self.assertGreaterEqual(len(route["sections"]), 2)
                self.assertGreaterEqual(sum(p.startswith("> ") for s in route["sections"]
                                            for p in s["paragraphs"]), 2)
                for stage in route["stages"]:
                    self.assertIn(key, self.refs[stage]["route_ids"])

    def test_all_thirteen_sources_are_reusable_without_changing_scores(self):
        originals = {k for k, v in self.db["methods"].items() if v["task_id"] == "P"}
        self.assertEqual(originals, {r["method_id"] for r in self.refs.values()})
        self.assertEqual(len(originals), 13)
        for key in ("P6", "P8", "P9", "L1", "L2"):
            self.assertEqual(set(self.refs[key]["route_ids"]), self.routes.keys())
        for key, ref in self.refs.items():
            self.assertEqual(key, ref["id"])
            self.assertNotIn("total", ref)
            self.assertNotIn("first_output", ref)
            self.assertTrue(all(ref["collaboration"].values()))
            self.assertTrue(ref["columns"] and ref["if_missing"] and ref["notice"])
        cards = copy.deepcopy(self.db["methods"])
        cards["P2"]["scope"] = "supplement"
        with self.assertRaises(ValueError):
            compile_paper(cards)

    def test_delivery_includes_readable_sources_and_clean_views(self):
        with ZipFile(ROOT/ARCHIVE) as bundle:
            self.assertEqual(json.loads(bundle.read("handoff/dataset.json"))["paper"], self.paper)
            for name in [*(f"paper-writing/routes/{key}.md" for key in self.routes),
                         "paper-writing/协作参考.md", "docs/从原文到写作路线.md"]:
                self.assertEqual(bundle.read(name).decode().strip(), (ROOT/name).read_text("utf8").strip())
            for name in bundle.namelist():
                if not name.endswith(".html"):
                    continue
                body = bundle.read(name).decode().split("<script")[0]
                self.assertNotIn("画图时保留", body)
                self.assertNotIn("复制画图", body)
                self.assertNotIn("copyMap", body)
                self.assertFalse(re.search(r" → .+? → .+?（.*? · \x60", body))
                self.assertNotIn("@@", body)
