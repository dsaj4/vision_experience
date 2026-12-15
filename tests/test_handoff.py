"""Check the public handoff without network access or optional dependencies."""
import csv
import hashlib
import io
import json
import posixpath
import re
import subprocess
import sys
import unittest
from pathlib import Path
from zipfile import ZipFile

from handoff.read import load, select

ROOT = Path(__file__).resolve().parents[1]


class HandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()
        with (ROOT/"方法总索引.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.rows = list(csv.DictReader(f))

    def test_release_counts_and_scope(self):
        self.assertEqual(self.data["schema_version"], "1.0")
        self.assertEqual(set(self.data["tasks"]), {"W", "P", "S"})
        for task, count in [("W", 13), ("P", 13), ("S", 14)]:
            default = select(self.data, task)
            self.assertEqual(len(default), 11)
            self.assertTrue(all(m["scope"] == "full" for m in default))
            self.assertEqual(len(select(self.data, task, include_supplements=True)), count)
        self.assertEqual(len(self.rows), 40)
        self.assertEqual({r["方法编号"] for r in self.rows}, set(self.data["methods"]))

    def test_every_card_round_trips_to_source(self):
        for row in self.rows:
            x, key = row["任务"], row["方法编号"]
            with self.subTest(key=key):
                result = select(self.data, x, key, include_supplements=True)
                self.assertEqual(set(result), {"task", "method"})
                method, task = result["method"], result["task"]
                self.assertEqual(method["task_id"], task["id"])
                self.assertEqual(method["scope"], {"完整":"full", "局部":"supplement"}[row["范围"]])
                self.assertEqual(method["name"], row["方法名称"])
                self.assertEqual(method["source"]["id"], row["材料ID"])
                self.assertEqual(method["source"]["url"], row["原文"])
                self.assertTrue(all(method["source"].values()))
                raw = (ROOT/row["方法文件"]).read_text(encoding="utf-8-sig")
                for field in ("structure_md", "actions_md", "first_output", "limits"):
                    self.assertTrue(method[field].strip())
                    self.assertIn(method[field], raw)
                self.assertIn(method["source"]["title"], raw)
                task_md = (ROOT/row["任务文件"]).read_text(encoding="utf-8-sig").split("**当前选择**")[0]
                for field in ("situation", "context", "materials", "acceptance"):
                    self.assertIn(task[field], task_md)
                for text in ("**当前选择**", "局部另计", "主分/10", "score", "bonus"):
                    self.assertNotIn(text, json.dumps(result, ensure_ascii=False))

    def test_cross_task_and_bad_identifiers(self):
        for x, key in [("W", "P2"), ("S", "W2"), ("W", "W1"), ("X", "P2")]:
            with self.assertRaises(ValueError):
                select(self.data, x, key)

    def test_s7_stays_supplemental(self):
        with self.assertRaises(ValueError):
            select(self.data, "S", "S7")
        self.assertEqual(select(self.data, "S", "S7", include_supplements=True)["method"]["scope"],
                         "supplement")
        row = next(r for r in self.rows if r["方法编号"] == "S7")
        self.assertEqual((row["主分"], row["局部另计"]), ("5", "2"))

    def test_examples_have_one_task_and_one_method(self):
        for key in ("W2", "P2", "S2"):
            s = (ROOT/f"handoff/examples/{key}.md").read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"^# ([A-Z]+\d*) ·", s, flags=re.M), [key[0], key])
            self.assertEqual(s.count("**来源**"), 1)
            self.assertNotIn("**当前选择**", s)
            self.assertIn(self.data["methods"][key]["source"]["url"], s)

    def test_sources_match_methods_and_archive(self):
        with ZipFile(ROOT/"vision-experience-0.5.1.zip") as z:
            rows = list(csv.DictReader(io.StringIO(z.read("sources/原文索引.csv").decode("utf-8-sig"))))
            self.assertEqual(len(rows), len(self.data["methods"]))
            self.assertEqual({r["方法"] for r in rows}, set(self.data["methods"]))
            expected = set()
            for row in rows:
                origin = self.data["methods"][row["方法"]]["source"]
                for key, name in [("材料ID","id"), ("署名","credit"), ("原题","title"), ("原文链接","url")]:
                    self.assertEqual(row[key], origin[name], row["方法"])
                self.assertRegex(row["SHA256"], r"^[0-9a-f]{64}$")
                if not row["公开副本"]:
                    continue
                path = "sources/" + row["公开副本"]
                expected.add(path)
                original = z.read(path)
                self.assertTrue(row["许可出处"])
                self.assertEqual(hashlib.sha256(original).hexdigest(), row["公开副本SHA256"])
                if path.endswith(".pdf"):
                    self.assertTrue(original.startswith(b"%PDF-"))
                    self.assertEqual(row["SHA256"], row["公开副本SHA256"])
                    self.assertEqual(original, (ROOT/path).read_bytes())
            self.assertEqual({p for p in z.namelist() if p.startswith("sources/open/")}, expected)
            self.assertFalse(any("sources/local/" in p for p in z.namelist()))

    def test_cli_and_archive(self):
        raw = subprocess.check_output([sys.executable, str(ROOT/"handoff/read.py"), "s", "s2"],
                                      cwd=ROOT/"tests")
        self.assertEqual(json.loads(raw), select(self.data, "S", "S2"))
        with ZipFile(ROOT/"vision-experience-0.5.1.zip") as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(json.loads(z.read("handoff/dataset.json")), self.data)
            for p in z.namelist():
                self.assertNotIn("visiontree-pitch-source", p)
                self.assertFalse(p.startswith(("/", "../")))
                if not p.endswith(".md"):
                    continue
                for link in re.findall(r"\]\(([^)]+)\)", z.read(p).decode("utf-8-sig")):
                    if link.startswith(("https://", "http://", "#")):
                        continue
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(p), link.split("#")[0]))
                    self.assertIn(target, z.namelist(), (p, link))


if __name__ == "__main__":
    unittest.main()
