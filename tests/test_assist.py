"""Offline contract tests. Live APIs and end users are never needed here."""
import csv
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

from handoff.release import ARCHIVE

from handoff.discover import discover, fetch
from handoff.read import load, select

ROOT = Path(__file__).resolve().parents[1]


class CollaborationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = load()
        with (ROOT/"方法总索引.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.rows = list(csv.DictReader(f))

    def test_methods_and_reviews(self):
        self.assertEqual(self.db["dataset_version"], "0.5")
        self.assertEqual(set(self.db["methods"]), set(self.db["reviews"]))
        for row in self.rows:
            key = row["方法编号"]
            with self.subTest(method=key):
                m = select(self.db, row["任务"], key, include_supplements=True)["method"]
                self.assertNotIn("reviews", m)
                c = m["collaboration"]
                raw = (ROOT/row["方法文件"]).read_text(encoding="utf-8")
                self.assertEqual(set(c), {"goal","input","action","decision","check"})
                self.assertEqual(c["goal"],row["这轮目标"])
                for value in c.values():
                    self.assertTrue(value.strip())
                    self.assertIn(value, raw)
                r = self.db["reviews"][key]
                self.assertEqual(len(r["dimensions"]),5)
                self.assertTrue(all(value in range(3) for value in r["dimensions"].values()))
                self.assertEqual(sum(r["dimensions"].values()), r["total"])
                self.assertEqual(int(row["协作分"]),r["total"])
                self.assertEqual(row["协作评审理由"],r["reason"])
                self.assertEqual(discover(self.db,key)["queries"],r["queries"])
        self.assertEqual(self.db["methods"]["L2"]["scope"],"supplement")
        self.assertEqual(self.db["reviews"]["L2"]["total"],10)
        self.assertGreater(self.db["reviews"]["P2"]["total"],self.db["reviews"]["P6"]["total"])

    def test_reader_and_bundle(self):
        with ZipFile(ROOT/ARCHIVE) as bundle:
            for p in ("继续协作.html","协作工具.html","handoff/conversations.json","handoff/excerpts.json",
                      "handoff/cases.json","handoff/assist.js","handoff/discover.py",
                      "handoff/demo.js","handoff/replays.json","handoff/demo-notes.json",
                      "docs/协作适用性.md","handoff/examples/W10.md","handoff/examples/L2.md"):
                self.assertEqual(bundle.read(p),(ROOT/p).read_bytes().replace(b"\r\n",b"\n"))
            html = bundle.read("协作工具.html").decode()
            self.assertNotIn("@@ENGINE@@", html)
            self.assertIn(bundle.read("handoff/assist.js").decode().strip(),html)
            for row in self.rows:
                self.assertIn(row["这轮目标"],html)

    def test_chat_sources_and_conversations(self):
        with ZipFile(ROOT/ARCHIVE) as bundle:
            html = bundle.read("继续协作.html").decode()
            self.assertNotIn("@@", html)
            self.assertIn(bundle.read("handoff/assist.js").decode().strip(), html)
            view = html.split("<script>")[0]
            for item in ('id="chat"', 'id="cases"', 'id="result"', 'id="original"', 'id="steps"'):
                self.assertIn(item, view)
            excerpts = json.loads(bundle.read("handoff/excerpts.json"))
            self.assertEqual(excerpts.keys(), self.db["methods"].keys())
            for key, excerpt in excerpts.items():
                with self.subTest(source=key):
                    self.assertIn(len(excerpt), (2, 3))
                    self.assertTrue(all(v.strip() for v in excerpt))
                    self.assertIn(json.dumps(excerpt[1], ensure_ascii=False), html)
            stories = json.loads(bundle.read("handoff/conversations.json"))
            cases = json.loads(bundle.read("handoff/cases.json"))
            self.assertEqual(stories.keys(), {c["expected"] for c in cases})
            self.assertEqual(sum(2+int("earlier" in c) for c in cases), 25)

    def test_plan_and_live_boundary(self):
        fake = {**self.db, "tasks":{"P":{"situation":"PRIVATE_SENTINEL"}}}
        with patch("handoff.discover.get",side_effect=OSError("network unavailable")) as api:
            self.assertEqual(discover(fake,"P2")["mode"],"plan")
            api.assert_not_called()
            output = discover(fake,"P2",True)
            self.assertEqual(len(output["results"]),3)
            self.assertTrue(all(g["status"]=="error" and not g["candidates"] for g in output["results"]))
            self.assertNotIn("PRIVATE_SENTINEL",str(api.call_args_list))
            self.assertNotIn("PRIVATE_SENTINEL",json.dumps(output))
            with self.assertRaises(ValueError):
                discover(self.db,"PRIVATE_SENTINEL",True)

    def test_fallback_is_explicit(self):
        case = self.db["reviews"]["S2"]["queries"][0]
        limits = HTTPError("https://api.openalex.org/works",429,"Limit",{},None)
        self.addCleanup(limits.close)
        good = {"title":["Assertion-Evidence Slides"],"DOI":"example"}
        unrelated = {"title":["Claims Investigation"],"DOI":"other"}
        reply = {"message":{"items":[good,unrelated,good]}}
        with patch("handoff.discover.get",side_effect=[limits,reply]):
            group=fetch(case)
            self.assertEqual((group["channel"],group["fallback_reason"]),("Crossref","429"))
            self.assertEqual(len(group["candidates"]),1)
            self.assertEqual(group["candidates"][0]["access"],"题录")

    def test_reads_comment_and_rejects_job_post(self):
        case = self.db["reviews"]["W10"]["queries"][2]
        job = dict(comment_text="a",objectID="42",story_title="Ask HN: Who wants to be hired?")
        comment = dict(comment_text="<p>Keep the primary link</p>",objectID="43",story_title="Editing")
        with patch("handoff.discover.get",return_value={"hits":[job,comment]}):
            group=fetch(case)
            self.assertEqual(len(group["candidates"]),1)
            self.assertEqual(group["candidates"][0]["preview"],"Keep the primary link")
            self.assertTrue(group["candidates"][0]["url"].endswith("id=43"))
        with patch("handoff.discover.get",return_value={"hits":[]}):
            self.assertEqual(fetch(case)["status"],"empty")

    @unittest.skipUnless(shutil.which("node"),"需要 Node.js 才能运行浏览器共用的匹配逻辑")
    def test_offline_js(self):
        subprocess.run(["node",str(ROOT/"tests/assist.cjs")],cwd=ROOT/"tests",check=True)
        sample={"task_id":"P","context":"草稿重复","material":"PRIVATE_SENTINEL","include_supplements":True}
        output = subprocess.check_output(["node",str(ROOT/"handoff/assist.js"),"--stdin"],
                                         input=json.dumps(sample).encode(),cwd=ROOT/"tests")
        self.assertEqual(json.loads(output)["method"]["id"],"L2")
        self.assertIn(b"PRIVATE_SENTINEL",output)


if __name__=="__main__":
    unittest.main()
